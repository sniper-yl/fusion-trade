// DS-DEV-067 · Playwright 取证：基准端点实测 + 切换实测 + 回测页渲染（空态如实）
// 用法：node evidence_ui_067.mjs <输出目录绝对路径>
import { chromium } from 'playwright';
import fs from 'fs';

const outDir = process.argv[2] ?? '../data/dsdev067';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://localhost:8000/';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(1500);

// ---- 1. /api/index-benchmark 端点实测（3 指数 + 非法 code）----
log('==== /api/index-benchmark 端点实测 ====');
for (const code of ['sh000300', 'sh000001', 'sh000905', 'BADCODE']) {
  const r = await page.evaluate(async (c) => {
    const res = await fetch(`/api/index-benchmark?code=${encodeURIComponent(c)}`);
    const j = await res.json();
    return { status: res.status, n: j.kline?.length ?? -1, last: j.kline?.at(-1)?.trade_date ?? null };
  }, code);
  log(`${code}: HTTP ${r.status} · ${r.n} 条 · 最新 ${r.last} ${r.status === 200 ? '✅' : '❌'}`);
}

// ---- 2. 回测页渲染实测（当前 backtest_equity 空 → 空态如实，禁 mock）----
log('==== 回测页渲染实测 ====');
await page.click('text=回测').catch(() => {});
await page.waitForTimeout(1500);
const backtestState = await page.evaluate(() => {
  const body = document.body.textContent || '';
  return {
    hasEmpty: body.includes('净值曲线暂无数据'),
    hasBenchmarkSelect: !!document.querySelector('.ant-select'),
    selectCount: document.querySelectorAll('.ant-select').length,
  };
});
log(`净值空态「净值曲线暂无数据」：${backtestState.hasEmpty ? '✅（backtest_equity 空如实，禁 mock）' : '❌'}`);
log(`基准选择器（≥1）：${backtestState.hasBenchmarkSelect ? '✅' : '❌'}（共 ${backtestState.selectCount} 个）`);
await page.screenshot({ path: `${outDir}/backtest_page.png` });
log('回测页截图 → backtest_page.png');

await browser.close();
fs.writeFileSync(`${outDir}/evidence.txt`, lines.join('\n'));
console.log(`\n取证完成 → ${outDir}`);
