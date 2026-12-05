// DS-DEV-058 · Playwright 取证：token var() 解析实证 + 双页截图 + R2 反例（echarts 字面量 var() 不生效）
// 用法：node evidence_ui_058.mjs <输出目录绝对路径>
import { chromium } from 'playwright';
import fs from 'fs';

const outDir = process.argv[2] ?? '../data/dsdev058';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://localhost:8000/';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(1500);

// ---- 1. token var() 解析实证（computed style 应等于 token 值）----
log('==== token var() 解析实证（computed = token 值）====');
const tokenChecks = await page.evaluate(() => {
  const out = [];
  const root = getComputedStyle(document.documentElement);
  const checks = [
    ['--bg-primary', document.body, 'backgroundColor'],
    ['--text-primary', document.body, 'color'],
    ['--topbar-height', document.querySelector('.top-bar'), 'height'],
    ['--sidebar-expanded', document.querySelector('.ant-layout-sider'), 'width'],
    ['--border-color', document.querySelector('.top-bar'), 'borderBottomColor'],
    ['--text-muted', document.querySelector('.search-placeholder') || document.body, 'color'],
  ];
  for (const [token, el, prop] of checks) {
    if (!el) { out.push(`${token}: 元素缺失`); continue; }
    const cs = getComputedStyle(el);
    out.push(`${token} → computed ${prop} = ${cs[prop]}（token 定义值 = ${root.getPropertyValue(token).trim()}）`);
  }
  return out;
});
tokenChecks.forEach(l => log(l));

// ---- 2. 双页截图（market / backtest）----
await page.screenshot({ path: `${outDir}/after_market.png` });
log('market 页截图 → after_market.png');

// ---- 3. 接线后 echarts 真实图表底色实证（TradingChart 注入路径，market 页仍在线）----
log('==== 接线后真实图表 token 注入实证 ====');
const chartBg = await page.evaluate(() => {
  const chartDiv = document.querySelector('[_echarts_instance_]');
  if (!chartDiv) return '图表容器未找到（market 页 K 线图）';
  const canvas = chartDiv.querySelector('canvas');
  if (!canvas) return 'canvas 未找到';
  const ctx = canvas.getContext('2d');
  const d = ctx.getImageData(Math.floor(canvas.width / 2), Math.floor(canvas.height / 2), 1, 1).data;
  return `K 线图 canvas 中心像素 = rgba(${d[0]},${d[1]},${d[2]},${d[3]})（--echarts-bg 深色 #151a21 = rgb(21,26,33)）→ ${d[0] === 21 && d[1] === 26 && d[2] === 33 ? 'token 注入生效' : '未命中（透明底/数据区采样点）'}`;
});
log(chartBg);

await page.click('text=回测').catch(() => log('回测 tab 点击失败（兜底）'));
await page.waitForTimeout(1200);
await page.screenshot({ path: `${outDir}/after_backtest.png` });
log('backtest 页截图 → after_backtest.png');

// ---- 4. R2 反例：canvas 语境 var() 字面量不生效实证 ----
// 根因实证：ECharts 渲染走 canvas 2D 上下文——fillStyle 拒收 CSS var() 字面量，
// 保持前一值（浏览器级实证，无需 echarts bundle；应用 TradingChart.tsx 同口径）
log('==== R2 反例：canvas 语境 var(--echarts-bg) 字面量不生效实证 ====');
const r2 = await page.evaluate(() => {
  const canvas = document.createElement('canvas');
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#123456';           // 前置值
  ctx.fillStyle = 'var(--echarts-bg)';  // 反例输入：字面量 var()
  const after = ctx.fillStyle;          // 拒收 → 回退前置值
  return `fillStyle 前置 #123456 → 写入 var(--echarts-bg) → 读回 ${after}；` +
    (after === '#123456' ? '字面量被拒收（反例成立：canvas 不消费 CSS var()，必须走 getComputedStyle 注入）' : '字面量生效（反例失败）');
});
log(r2);

await browser.close();
fs.writeFileSync(`${outDir}/token_wiring_evidence.txt`, lines.join('\n'));
console.log(`\n取证完成 → ${outDir}`);
