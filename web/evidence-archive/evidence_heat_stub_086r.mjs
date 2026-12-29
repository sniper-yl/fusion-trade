// DS-DEV-086R · 热力图着色链路验证（测试桩：route 拦截注入合成权益曲线，仅验着色渲染，非线上数据）
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev086r';
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });

// 合成 2025-01 ~ 2026-06 的日权益（月度收益正负交替），只用于验证 visualMap 三档着色
const curve = [];
let eq = 100000;
for (let y = 2025; y <= 2026; y++) {
  for (let m = 1; m <= (y === 2026 ? 6 : 12); m++) {
    const ret = ((y + m) % 5 - 2) * 0.055; // -2.4% ~ +2.4%
    for (let d = 1; d <= 27; d += 3) {
      eq = eq * (1 + ret / 9);
      curve.push({ d: `${y}-${String(m).padStart(2, '0')}-${String(d).padStart(2, '0')}`, equity: Number(eq.toFixed(2)) });
    }
  }
}
await page.route('**/api/backtest/config*', (r) => r.fulfill({
  contentType: 'application/json',
  body: JSON.stringify({
    run_id: 'STUB_ONLY', strategy: 'stub', params: '{}', start_date: curve[0].d, end_date: curve[curve.length - 1].d,
    initial_capital: 100000, slippage: 0.0002, commission: 0.003, total_return: 0.1, annual_return: 0.05,
    max_drawdown: -0.12, sharpe: 0.8, win_rate: 0.5, n_trades: 4, n_unfilled: 0,
    verification_status: '测试桩', oos_seal: false,
  }),
}));
await page.route('**/api/backtest/equity*', (r) => r.fulfill({
  contentType: 'application/json',
  body: JSON.stringify({ run_id: 'STUB_ONLY', equity_curve: curve, verification_status: '测试桩' }),
}));
await page.route('**/api/index-benchmark*', (r) => r.fulfill({ contentType: 'application/json', body: JSON.stringify({ kline: [], verification_status: '测试桩' }) }));

await page.goto('http://localhost:8788/', { waitUntil: 'networkidle' });
await page.waitForTimeout(4000);
await page.evaluate(() => { const m = [...document.querySelectorAll('.side-module')].find(e => e.textContent.includes('验证')); m && m.click(); });
await page.waitForTimeout(600);
await page.evaluate(() => { const t = [...document.querySelectorAll('.nav-tabs .nav-tab')].find(x => x.textContent.trim() === '回测绩效与参数'); t && t.click(); });
await page.waitForTimeout(3500);

const res = await page.evaluate(() => {
  const el = document.querySelector('[data-key="bt:perf:mheat"]');
  if (!el) return { err: 'no container' };
  const cvs = el.querySelector('canvas');
  if (!cvs) return { err: 'no canvas', empty: el.getAttribute('data-empty') };
  const ctx = cvs.getContext('2d');
  const img = ctx.getImageData(0, 0, cvs.width, cvs.height).data;
  const counts = new Map();
  for (let i = 0; i < img.length; i += 4) {
    if (img[i + 3] < 200) continue;
    const hex = '#' + [img[i], img[i + 1], img[i + 2]].map(v => v.toString(16).padStart(2, '0')).join('');
    counts.set(hex, (counts.get(hex) ?? 0) + 1);
  }
  return { canvas: [cvs.width, cvs.height], topColors: [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 6) };
});
const box = await page.evaluate(() => {
  const card = document.querySelector('[data-key="bt:perf:mheat"]')?.closest('.ant-card');
  const r = card?.getBoundingClientRect();
  return r ? { x: Math.round(r.x), y: Math.round(r.y), width: Math.round(r.width), height: Math.round(r.height) } : null;
});
if (box) await page.screenshot({ path: `${outDir}/heatmap-stub.png`, clip: box });
await browser.close();
fs.writeFileSync(outDir + '/heatmap_stub.log', '测试桩（route 拦截注入，非线上数据）\n' + JSON.stringify(res, null, 1));
console.log(JSON.stringify(res));
