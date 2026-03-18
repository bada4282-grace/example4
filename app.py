"""
══════════════════════════════════════════════════════════
  전시회 참가 결과 보고서 자동 작성 시스템
  실행: python app.py
  접속: http://localhost:5000
══════════════════════════════════════════════════════════
"""

# ╔══════════════════════════════════════════════════════════╗
# ║   ✏️  보고서 기본 정보 — 직접 수정 후 실행하세요           ║
# ╚══════════════════════════════════════════════════════════╝

# ── 회사 / 문서 정보 ──────────────────────────────────────
COMPANY_NAME   = "㈜ 무역상사"            # 회사명
DEPT_NAME      = "해외영업팀"             # 부서명
DOC_NUMBER     = "EX-2026-001"           # 문서 번호
SECURITY_LEVEL = "대외비"                # 보안 등급 (대외비 / 비밀 / 일반)

# ── 분석 대상 CSV 파일 (같은 폴더에 위치) ─────────────────
CSV_FILE = "예제5.CSV"

# ── 결재선 (비워두면 공란으로 출력) ──────────────────────
AUTHOR     = ""   # 작성자
REVIEWER   = ""   # 검토자
APPROVER_1 = ""   # 결재
APPROVER_2 = ""   # 최종 결재 (대표이사 등)

# ── 특이사항 추가 메모 ────────────────────────────────────
# 비워두면 CSV 데이터 기반으로 자동 생성됩니다.
# 내용을 입력하면 자동 생성 내용 앞에 추가됩니다.
EXTRA_NOTES = ""

# ── 전시회 필터 (특정 전시회만 포함) ─────────────────────
# 비워두면 전체 전시회 포함
# 예: FILTER_EXHIBITIONS = ["광저우 무역박람회 2025", "CES 2026"]
FILTER_EXHIBITIONS = []

# ── 서버 설정 ────────────────────────────────────────────
PORT              = 5000     # 서버 포트
AUTO_OPEN_BROWSER = True     # 서버 시작 시 브라우저 자동 열기

# ╚══════════════════════════════════════════════════════════╝
#   위의 설정 값만 수정하면 됩니다.
# ╔══════════════════════════════════════════════════════════╝


import os
import json
import threading
import webbrowser
from pathlib import Path
from datetime import datetime

import pandas as pd
import requests
from flask import Flask, jsonify, request, Response
from flask_cors import CORS
from dotenv import load_dotenv
from openai import OpenAI

# .env 파일 로드
load_dotenv()

# API 키 환경 변수에서 로드
OPENAI_KEY   = os.getenv("OPENAI_API_KEY", "")
EXCHANGE_KEY = os.getenv("EXCHANGE_RATE_API_KEY", "")
DEFAULT_RATE = int(os.getenv("DEFAULT_EXCHANGE_RATE", 1350))

# Flask 앱 초기화 — HTML 파일을 정적 파일로 서빙
app = Flask(__name__, static_folder=".", static_url_path="")
CORS(app)

# OpenAI 클라이언트 (키가 없으면 None)
openai_client = OpenAI(api_key=OPENAI_KEY) if OPENAI_KEY else None

# 전시회 개최지 매핑 테이블
EXPO_CITIES = {
    "광저우 무역박람회 2025": "중국 · 광저우",
    "하노버 메세 2025":       "독일 · 하노버",
    "파리 밀리폴 2025":       "프랑스 · 파리",
    "KITA 무역전시회 2025":   "한국 · 서울",
    "뮌헨 바우마 2025":       "독일 · 뮌헨",
    "두바이 엑스포 2025":     "UAE · 두바이",
    "CES 2026":               "미국 · 라스베이거스",
    "싱가포르 산업전 2025":   "싱가포르",
    "도쿄 빅사이트 2025":     "일본 · 도쿄",
    "서울 국제전자전 2025":   "한국 · 서울",
}


# ──────────────────────────────────────────────────────────
# CSV 로드 — 인코딩 자동 감지 (utf-8-sig / cp949 / euc-kr)
# ──────────────────────────────────────────────────────────
def load_csv(path: str) -> pd.DataFrame:
    for enc in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
        try:
            # 첫 줄이 제목 줄인 경우 skiprows=1
            df = pd.read_csv(path, encoding=enc, skiprows=1)
            if "전시회명" in df.columns:
                return df
            # skiprows 없이 재시도
            df2 = pd.read_csv(path, encoding=enc)
            if "전시회명" in df2.columns:
                return df2
        except Exception:
            continue
    raise ValueError(f"CSV 파일을 읽을 수 없습니다: {path}")


# ──────────────────────────────────────────────────────────
# 데이터 분석 — DataFrame → 보고서 딕셔너리 반환
# ──────────────────────────────────────────────────────────
def analyze(df: pd.DataFrame, rate: int, filter_expos: list = None) -> dict:
    df = df.copy()
    df["예상수주(USD)"] = pd.to_numeric(df["예상수주(USD)"], errors="coerce").fillna(0).astype(int)
    df["계약확률(%)"]   = pd.to_numeric(df["계약확률(%)"],   errors="coerce").fillna(0).astype(int)

    # 전시회 필터 적용
    if filter_expos:
        df = df[df["전시회명"].isin(filter_expos)]

    if df.empty:
        raise ValueError("필터 조건에 해당하는 데이터가 없습니다.")

    total     = len(df)
    total_usd = int(df["예상수주(USD)"].sum())
    avg_prob  = int(df["계약확률(%)"].mean())

    # 계약 체결 건
    contracts_df  = df[df["진행상태"] == "계약 체결"]
    contract_cnt  = len(contracts_df)
    contract_usd  = int(contracts_df["예상수주(USD)"].sum())

    # 날짜 범위
    dates = df["상담일"].dropna().tolist()
    dates.sort()
    date_min = dates[0]  if dates else ""
    date_max = dates[-1] if dates else ""

    # 전시회별 집계
    by_expo = []
    for expo, grp in df.groupby("전시회명"):
        expo_dates = grp["상담일"].dropna().tolist()
        expo_dates.sort()
        by_expo.append({
            "name":      expo,
            "city":      EXPO_CITIES.get(expo, ""),
            "count":     len(grp),
            "totalUSD":  int(grp["예상수주(USD)"].sum()),
            "contracts": int((grp["진행상태"] == "계약 체결").sum()),
            "avgProb":   int(grp["계약확률(%)"].mean()),
            "dateMin":   expo_dates[0]  if expo_dates else "",
            "dateMax":   expo_dates[-1] if expo_dates else "",
        })
    by_expo.sort(key=lambda x: x["totalUSD"], reverse=True)

    # 진행 상태별 집계
    by_status = []
    for status, grp in df.groupby("진행상태"):
        by_status.append({
            "status":   status,
            "count":    len(grp),
            "totalUSD": int(grp["예상수주(USD)"].sum()),
        })
    by_status.sort(key=lambda x: x["count"], reverse=True)

    # 품목별 집계 (수주액 상위 10개)
    by_item = []
    for item, grp in df.groupby("관심품목"):
        by_item.append({
            "item":     item,
            "count":    len(grp),
            "totalUSD": int(grp["예상수주(USD)"].sum()),
        })
    by_item.sort(key=lambda x: x["totalUSD"], reverse=True)

    # 수주액 상위 15 바이어
    top_cols = ["회사명", "국가", "관심품목", "예상수주(USD)", "계약확률(%)", "진행상태", "담당영업"]
    top_buyers = df.nlargest(15, "예상수주(USD)")[top_cols].to_dict("records")

    # 계약 확률 80%+ 미체결 건
    high_prob = df[
        (df["계약확률(%)"] >= 80) & (df["진행상태"] != "계약 체결")
    ].nlargest(5, "예상수주(USD)")[top_cols].to_dict("records")

    # 긴급 추진 / 보류+미응답 카운트
    urgent_cnt = int((df["진행상태"] == "긴급 추진").sum())
    hold_cnt   = int(
        ((df["진행상태"] == "보류") | (df["진행상태"] == "미응답")).sum()
    )

    return {
        "total":         total,
        "totalUSD":      total_usd,
        "avgProb":       avg_prob,
        "dateMin":       date_min,
        "dateMax":       date_max,
        "contractCount": contract_cnt,
        "contractUSD":   contract_usd,
        "urgentCount":   urgent_cnt,
        "holdCount":     hold_cnt,
        "highProbCount": len(high_prob),
        "byExpo":        by_expo,
        "byStatus":      by_status,
        "byItem":        by_item[:10],
        "topBuyers":     top_buyers,
        "highProb":      high_prob,
        "exchangeRate":  rate,
        "generatedAt":   datetime.now().strftime("%Y-%m-%d %H:%M"),
    }


# ──────────────────────────────────────────────────────────
# 환율 조회 — ExchangeRate-API v6
# ──────────────────────────────────────────────────────────
def get_exchange_rate() -> int:
    try:
        res  = requests.get(
            f"https://v6.exchangerate-api.com/v6/{EXCHANGE_KEY}/latest/USD",
            timeout=5,
        )
        data = res.json()
        if data.get("result") == "success":
            return int(data["conversion_rates"]["KRW"])
    except Exception as e:
        print(f"[환율 API] 조회 실패, 기본값 사용: {e}")
    return DEFAULT_RATE


# ══════════════════════════════════════════════════════════
# Flask 라우트
# ══════════════════════════════════════════════════════════

@app.route("/")
def index():
    """메인 HTML 파일 서빙 — index.html 우선, 없으면 기존 파일명 fallback"""
    for name in ("index.html", "전시회_결과보고서.html"):
        html_path = Path(__file__).parent / name
        if html_path.exists():
            return Response(
                html_path.read_text(encoding="utf-8"),
                content_type="text/html; charset=utf-8",
            )
    return "<h1 style='color:red;'>⚠ index.html 파일을 찾을 수 없습니다.</h1>", 404


@app.route("/api/config")
def api_config():
    """서버에서 설정한 기본 보고서 정보 반환 (모드 감지용)"""
    return jsonify({
        "mode":          "flask",
        "companyName":   COMPANY_NAME,
        "deptName":      DEPT_NAME,
        "docNumber":     DOC_NUMBER,
        "securityLevel": SECURITY_LEVEL,
        "csvFile":       CSV_FILE,
        "author":        AUTHOR,
        "reviewer":      REVIEWER,
        "approver1":     APPROVER_1,
        "approver2":     APPROVER_2,
        "extraNotes":    EXTRA_NOTES,
        "filterExpos":   FILTER_EXHIBITIONS,
    })


@app.route("/api/report-data")
def api_report_data():
    """CSV 분석 결과 JSON 반환"""
    csv_name     = request.args.get("file", CSV_FILE)
    filter_expos = request.args.getlist("expo")  # 복수 가능

    # 경로 트래버설 방지 — 파일명만 사용
    safe_path = Path(__file__).parent / Path(csv_name).name

    try:
        df      = load_csv(str(safe_path))
        rate    = get_exchange_rate()
        data    = analyze(df, rate, filter_expos if filter_expos else FILTER_EXHIBITIONS)
        data["csvFile"] = csv_name
        return jsonify({"success": True, "data": data})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400


@app.route("/api/exchange-rate")
def api_exchange_rate():
    """실시간 환율 반환 (오늘 기준 USD → KRW)"""
    rate = get_exchange_rate()
    return jsonify({
        "rate":     rate,
        "base":     "USD",
        "currency": "KRW",
        "date":     datetime.now().strftime("%Y-%m-%d"),
    })


@app.route("/api/ai-summary", methods=["POST"])
def api_ai_summary():
    """OpenAI GPT-4o-mini를 통한 종합 의견 생성"""
    if not openai_client:
        return jsonify({"success": False, "error": "OpenAI API 키가 설정되지 않았습니다."}), 400

    body   = request.get_json(silent=True) or {}
    prompt = body.get("prompt", "")
    if not prompt:
        return jsonify({"success": False, "error": "prompt가 비어 있습니다."}), 400

    try:
        resp = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=600,
            temperature=0.65,
        )
        text = resp.choices[0].message.content
        return jsonify({"success": True, "text": text})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ──────────────────────────────────────────────────────────
# 서버 시작
# ──────────────────────────────────────────────────────────
if __name__ == "__main__":
    # Windows cp949 터미널에서 특수문자 인코딩 오류 방지
    import sys, io
    if sys.stdout.encoding and sys.stdout.encoding.lower() in ("cp949", "euc-kr"):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

    print("\n" + "=" * 55)
    print("  [전시회 결과 보고서 시스템 시작]")
    print(f"  접속 주소 : http://localhost:{PORT}")
    print(f"  CSV 파일  : {CSV_FILE}")
    print(f"  회사명    : {COMPANY_NAME}")
    print("  종료      : Ctrl+C")
    print("=" * 55 + "\n")

    if AUTO_OPEN_BROWSER:
        def _open():
            import time
            time.sleep(1.2)
            webbrowser.open(f"http://localhost:{PORT}")
        threading.Thread(target=_open, daemon=True).start()

    app.run(host="0.0.0.0", port=PORT, debug=False)
