// DS-DEV-057 · Playwright 双页取证：market/backtest 数字 computed style + 绘图区高度 + 轴标签色
// 用法：node evidence_ui.mjs <before|after> <输出目录绝对路径>
import { chromium } from 'playwright';
import fs from 'fs';

const phase = process.argv[2] ?? 'before';
const outDir = process.argv[3] ?? '../data/dsdev057';
const BASE = 'http://localhost:8000/';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(1200);

// ---- market 页（默认 tab）----
log(`==== ${phase} · market 页 ====`);
const idxVal = page.locator('[data-testid="market-index-value"]').first();
let idxStyle = null;
if (await idxVal.count() > 0) {
  idxStyle = await idxVal.evaluate(el => {
    const cs = getComputedStyle(el);
    return { fontSize: cs.fontSize, fontWeight: cs.fontWeight, fontFamily: cs.fontFamily, color: cs.color };
  });
  log(`指数卡数字 computed: ${JSON.stringify(idxStyle)}`);
} else {
  log('指数卡数字 [data-testid=market-index-value] 未找到（before 基线无 testid 属预期）');
}

// 兜底：任何 fontSize:18px 的卡内数字（before 无 testid 时用旧选择器）
if (!idxStyle) {
  idxStyle = await page.evaluate(() => {
    for (const el of document.querySelectorAll('.ant-card div')) {
      const cs = getComputedStyle(el);
      if (cs.fontSize === '18px' && parseFloat(cs.fontWeight) >= 600) {
        return { fontSize: cs.fontSize, fontWeight: cs.fontWeight, fontFamily: cs.fontFamily, color: cs.color };
      }
    }
    return null;
  });
  log(`指数卡数字（18px/600 兜底选择器）: ${JSON.stringify(idxStyle)}`);
}

// TradingChart 容器 + canvas 实测
const chartBox = await page.evaluate(() => {
  const divs = [...document.querySelectorAll('div[style]')];
  const el = divs.find(d => d.querySelector('canvas') && /^(4\d\d|3\d\d|2\d\d)px$/.test(d.style.height));
  if (!el) return null;
  const canvas = el.querySelector('canvas');
  return {
    containerHeight: el.getBoundingClientRect().height,
    styleHeight: el.style.height,
    canvasHeight: canvas ? canvas.getBoundingClientRect().height : null,
  };
});
log(`图表容器实测: ${JSON.stringify(chartBox)}`);

// muted 文字色（页面任一 muted 消费点：指数卡 as_of / 表头）
const mutedSample = await page.evaluate(() => {
  const els = [...document.querySelectorAll('.ant-statistic-title, .ant-card-extra, th, [style*="text-muted"]')];
  for (const el of els) {
    const cs = getComputedStyle(el);
    if (cs.color.startsWith('rgb')) return { color: cs.color, fontSize: cs.fontSize, tag: el.tagName + '.' + el.className.slice(0, 30) };
  }
  return null;
});
log(`muted 消费点 computed: ${JSON.stringify(mutedSample)}`);
await page.screenshot({ path: `${outDir}/${phase}_market.png`, fullPage: false });

// ---- backtest 页 ----
log(`==== ${phase} · backtest 页 ====`);
await page.getByRole('tab', { name: /回测/ }).click();
await page.waitForTimeout(2000);

const statContent = await page.evaluate(() => {
  const el = document.querySelector('.ant-statistic-content');
  if (!el) return null;
  const cs = getComputedStyle(el);
  return { fontSize: cs.fontSize, fontWeight: cs.fontWeight, fontFamily: cs.fontFamily, color: cs.color };
});
log(`回测 Statistic content computed: ${JSON.stringify(statContent)}`);

// 一致性判定（after 用：指数卡 vs Statistic 逐项一致）
if (idxStyle && statContent) {
  const same = idxStyle.fontSize === statContent.fontSize && idxStyle.fontWeight === statContent.fontWeight
    && idxStyle.fontFamily === statContent.fontFamily;
  log(`两页数字一致性: fontSize ${idxStyle.fontSize} vs ${statContent.fontSize} | fontWeight ${idxStyle.fontWeight} vs ${statContent.fontWeight} | font ${same ? '同栈' : '异栈'} => ${same ? '一致 ✓' : '不一致 ✗'}`);
}
await page.screenshot({ path: `${outDir}/${phase}_backtest.png`, fullPage: false });

fs.writeFileSync(`${outDir}/${phase}_computed_style.json`,
  JSON.stringify({ phase, idxStyle, statContent, chartBox, mutedSample, at: new Date().toISOString() }, null, 2));
fs.writeFileSync(`${outDir}/${phase}_playwright.log`, lines.join('\n') + '\n');
await browser.close();
log(`DONE ${phase}`);
