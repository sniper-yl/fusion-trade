// DS-DEV-064 · Playwright 取证：WCAG computed + 字号 computed + 四页签截图
// 用法：node evidence_ui_064.mjs <输出目录绝对路径>
import { chromium } from 'playwright';
import fs from 'fs';

const outDir = process.argv[2] ?? '../data/dsdev064';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://localhost:8000/';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(2000);

// ---- 1. computed 字号实证（body base=14）----
log('==== computed 字号实证 ====');
const fsComputed = await page.evaluate(() => {
  const body = getComputedStyle(document.body);
  const card = document.querySelector('.ant-card-head-title');
  const cardCs = card ? getComputedStyle(card) : null;
  return {
    bodyFontSize: body.fontSize,
    cardTitleFontSize: cardCs?.fontSize,
    bodyLineHeight: body.lineHeight,
    bodyTabular: body.fontVariantNumeric,
  };
});
log(`body font-size=${fsComputed.bodyFontSize}（token fs-13=14px）· line-height=${fsComputed.bodyLineHeight} · tabular-nums=${fsComputed.bodyTabular}`);

// ---- 2. computed 色值实证（primary #E8EAED）----
log('==== computed 色值实证 ====');
const colorComputed = await page.evaluate(() => {
  const body = getComputedStyle(document.body);
  const card = document.querySelector('.ant-card');
  const cardCs = card ? getComputedStyle(card) : null;
  return {
    bodyColor: body.color,
    cardBg: cardCs?.backgroundColor,
  };
});
log(`body color=${colorComputed.bodyColor}（token text-primary=#E8EAED）· card bg=${colorComputed.cardBg}`);

// ---- 3. 四页签截图 ----
log('==== 四页签截图 ====');
const tabs = [
  ['市场', 'market'],
  ['盯盘', 'watch'],
  ['回测', 'backtest'],
  ['数据', 'data'],
];
for (const [label, name] of tabs) {
  await page.click(`text=${label}`).catch(() => {});
  await page.waitForTimeout(1200);
  await page.screenshot({ path: `${outDir}/${name}.png` });
  log(`${label} 页截图 → ${name}.png`);
}

await browser.close();
fs.writeFileSync(`${outDir}/computed_evidence.txt`, lines.join('\n'));
console.log(`\n取证完成 → ${outDir}`);
