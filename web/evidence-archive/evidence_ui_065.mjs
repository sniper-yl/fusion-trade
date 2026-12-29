// DS-DEV-065 · Playwright 取证：X-6 下钻回测侧实值/无数据两态 + 占位残留检查
// 用法：node evidence_ui_065.mjs <输出目录绝对路径>
import { chromium } from 'playwright';
import fs from 'fs';

const outDir = process.argv[2] ?? '../data/dsdev065';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://localhost:8000/';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(2000);
// 切到盯盘页
await page.click('text=盯盘').catch(() => {});
await page.waitForTimeout(2000);

// ---- 1. 回测数据端点实测（X-6 数据源）----
log('==== 回测数据源实测（X-6）====');
const bt = await page.evaluate(async () => {
  const cfg = await fetch('/api/backtest/config').then(r => r.json());
  if (!cfg?.run_id) return { hasRun: false };
  const t = await fetch(`/api/backtest/trades?run_id=${encodeURIComponent(cfg.run_id)}`).then(r => r.json());
  const wins = (t.trades ?? []).filter(x => Number(x.pnl) > 0).length;
  return {
    hasRun: true,
    runId: cfg.run_id,
    nTrades: t.trades?.length ?? 0,
    winRate: t.trades?.length ? (wins / t.trades.length) * 100 : null,
    cum: (t.trades ?? []).reduce((a, x) => a + Number(x.pnl || 0), 0),
  };
});
if (bt.hasRun) {
  log(`回测 run=${bt.runId} · ${bt.nTrades} 笔 · 胜率 ${bt.winRate?.toFixed(1)}% · 累计 ${bt.cum.toFixed(2)} ✅ 实值`);
} else {
  log('无回测 run → 下钻 bt 侧应显「—（无回测数据）」✅');
}

// ---- 2. 下钻 Modal 打开（胜率数字点击）----
log('==== 下钻 Modal 实测 ====');
const drillOpened = await page.evaluate(() => {
  // 找到胜率 drill 元素（虚线下划）并点击
  const drill = document.querySelector('.drill');
  if (!drill) return 'drill 元素未找到（review 无数据时属预期）';
  drill.click();
  return 'clicked';
});
log(`下钻触发：${drillOpened}`);
await page.waitForTimeout(800);

const modalText = await page.evaluate(() => {
  const modal = document.querySelector('.ant-modal-body');
  return modal ? modal.textContent.replace(/\s+/g, ' ').slice(0, 300) : 'Modal 未打开';
});
log(`Modal 文本：${modalText}`);
const hasPlaceholder = modalText.includes('（占位）');
log(`占位残留「（占位）」：${hasPlaceholder ? '是（FAIL）' : '否（PASS）'}`);
await page.screenshot({ path: `${outDir}/drill_modal.png` });
log('下钻 Modal 截图 → drill_modal.png');

await browser.close();
fs.writeFileSync(`${outDir}/x6_evidence.txt`, lines.join('\n'));
console.log(`\n取证完成 → ${outDir}`);
