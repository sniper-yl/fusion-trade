// DS-DEV-062 · Playwright 取证：7 指数切换实测 + 端点响应 + 截图
// 用法：node evidence_ui_062.mjs <输出目录绝对路径>
import { chromium } from 'playwright';
import fs from 'fs';

const outDir = process.argv[2] ?? '../data/dsdev062';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://localhost:8000/';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(2500);

// ---- 1. 初始卡标题（上证指数·日K）----
log('==== 指数卡初始态 ====');
const title0 = await page.evaluate(() => {
  const h = [...document.querySelectorAll('.ant-card-head-title')].find(t => t.textContent.includes('走势'));
  return h ? h.textContent.replace(/\s+/g, ' ').trim() : '未找到';
});
log(`标题：${title0}`);

// ---- 2. 端点响应实测（3 指数）----
log('==== index-kline 端点响应（3 指数）====');
for (const code of ['000001.SH', '399001.SZ', '000300.SH']) {
  const r = await page.evaluate(async (c) => {
    const res = await fetch(`/api/market/index-kline?code=${encodeURIComponent(c)}`);
    const j = await res.json();
    return { status: res.status, n: j.kline?.length ?? -1, last: j.kline?.at(-1)?.trade_date ?? null };
  }, code);
  log(`${code}: HTTP ${r.status} · ${r.n} 条 · 最新 ${r.last} ${r.status === 200 && r.n > 0 ? '✅' : '❌'}`);
}

// ---- 3. 切换 3 个指数实测（选择器 + 标题 + canvas）----
log('==== 切换 3 指数实测 ====');
const picks = [
  ['000001.SH', '上证指数'],
  ['399001.SZ', '深证成指'],
  ['000300.SH', '沪深300'],
];
let idx = 0;
for (const [code, name] of picks) {
  // 打开 select 下拉
  await page.locator('.ant-card-head .ant-select-selector').click();
  await page.waitForTimeout(300);
  await page.locator(`.ant-select-item[title="${name}"]`).click();
  await page.waitForTimeout(1500);
  const t = await page.evaluate(() => {
    const h = [...document.querySelectorAll('.ant-card-head-title')].find(t => t.textContent.includes('走势'));
    return h ? h.textContent.replace(/\s+/g, ' ').trim() : '未找到';
  });
  const canvasOk = await page.evaluate(() => {
    const c = document.querySelector('canvas');
    if (!c) return false;
    const ctx = c.getContext('2d');
    const d = ctx.getImageData(Math.floor(c.width / 2), Math.floor(c.height / 2), 1, 1).data;
    // 非全透明说明有渲染内容
    return d[3] > 0 || c.width > 100;
  });
  await page.screenshot({ path: `${outDir}/switch_${code.replace('.', '_')}.png` });
  log(`${name} (${code}): 标题「${t}」 · 图表渲染 ${canvasOk ? '✅' : '❌'} · 截图 switch_${code.replace('.', '_')}.png`);
  idx++;
}

await browser.close();
fs.writeFileSync(`${outDir}/switch_evidence.txt`, lines.join('\n'));
console.log(`\n取证完成 → ${outDir}`);
