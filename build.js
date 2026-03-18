/**
 * build.js — Netlify 배포 시 config.js 자동 생성
 *
 * Netlify 대시보드 > Site settings > Environment variables 에서
 * 아래 변수를 설정하면 배포 시 자동으로 config.js 가 만들어집니다:
 *   OPENAI_API_KEY
 *   EXCHANGE_RATE_API_KEY
 *   DEFAULT_EXCHANGE_RATE  (선택, 기본값 1350)
 */

const fs   = require('fs');
const path = require('path');

const openAiKey    = process.env.OPENAI_API_KEY        || '';
const exchangeKey  = process.env.EXCHANGE_RATE_API_KEY || '';
const fallbackRate = process.env.DEFAULT_EXCHANGE_RATE  || 1350;

if (!openAiKey && !exchangeKey) {
  console.warn('[build.js] ⚠ 환경변수(OPENAI_API_KEY, EXCHANGE_RATE_API_KEY)가 설정되지 않았습니다.');
  console.warn('           Netlify > Site settings > Environment variables 에서 설정해 주세요.');
}

const content = `/* 자동 생성 파일 — 직접 수정하지 마세요 (build.js 가 생성합니다) */
window.APP_CONFIG = {
  OPENAI_API_KEY:        '${openAiKey}',
  EXCHANGE_RATE_API_KEY: '${exchangeKey}',
  DEFAULT_EXCHANGE_RATE:  ${fallbackRate},
};
`;

fs.writeFileSync(path.join(__dirname, 'config.js'), content, 'utf8');
console.log('[build.js] ✔ config.js 생성 완료');
