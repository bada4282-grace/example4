/* ──────────────────────────────────────────────────────────
   config.example.js — 로컬 설정 파일 예제
   ──────────────────────────────────────────────────────────
   사용법:
     1. 이 파일을 복사해 config.js 라는 이름으로 저장하세요.
     2. 아래 값을 실제 API 키로 교체하세요.
     3. config.js 는 .gitignore 에 등록되어 있어 Git에 올라가지 않습니다.

   Flask 모드(python app.py)에서는 .env 파일을 우선 사용하므로
   config.js 가 없어도 됩니다.
   ────────────────────────────────────────────────────────── */
window.APP_CONFIG = {
  OPENAI_API_KEY:       'your_openai_api_key_here',
  EXCHANGE_RATE_API_KEY: 'your_exchangerate_api_key_here',
  DEFAULT_EXCHANGE_RATE: 1350,
};
