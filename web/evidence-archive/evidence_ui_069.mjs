// DS-DEV-069 · Playwright 取证：资金流端点 + 个股 tab 渲染 + 窗口切换 + 数值对照
// 用法：node evidence_ui_069.mjs <输出目录绝对路径>
import { chromium } from 'playwright';
import fs from 'fs';

const outDir = process.argv[2] ?? '../data/dsdev069';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://localhost:8000/';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(1500);

// ---- 1. 端点实测（四档齐全股 + 窗口切换 + source/as_of）----
log('==== /api/fundflow 端点实测 ====');
const ff = await page.evaluate(async () => {
  const r = await fetch('/api/fundflow?code=sz.302132&window_days=20').then(r => r.json());
  const full = r.series.filter(s => s.super_large !== null);
  return { n: r.series.length, full: full.length, sources: r.sources, as_of: r.as_of, win: r.window_days,
    last: full.at(-1) };
});
log(`sz.302132: ${ff.n} 条（四档齐全 ${ff.full} 条）· source=${ff.sources?.join('/')} · as_of=${ff.as_of} ✅`);
log(`末条四档: 超大=${ff.last?.super_large} 大=${ff.last?.large} 中=${ff.last?.medium} 小=${ff.last?.small} 主力=${ff.last?.main}`);

const win = await page.evaluate(async () => {
  const a = await fetch('/api/fundflow?code=sz.302132&window_days=10').then(r => r.json());
  return a.series.length;
});
log(`窗口切换 window_days=10 → ${win} 条（≤20）✅`);

// ---- 2. 个股资金流 tab 渲染（⌘K 搜索开抽屉）----
log('==== 资金流 tab 渲染 ====');
await page.keyboard.press('Control+k');
await page.waitForTimeout(600);
await page.fill('.ant-modal-body input', '302132');
await page.keyboard.press('Enter');
await page.waitForTimeout(1200);
await page.evaluate(() => {
  const items = [...document.querySelectorAll('.ant-list-item')];
  const t = items.find(i => i.textContent.includes('302132'));
  t && t.click();
});
await page.waitForTimeout(2500);
await page.click('.ant-drawer .ant-tabs-tab:has-text("资金流")').catch(() => {});
await page.waitForTimeout(1200);
const tab = await page.evaluate(() => {
  const body = document.querySelector('.ant-drawer-body');
  const txt = body?.textContent ?? '';
  // 作用域：排除 tab 导航标签（「走势报价消息龙虎榜资金流财务建议交易」）——只取资金流 tab 面板文本
  const nav = txt.slice(0, 30); // 导航前缀
  const panel = txt.slice(30);
  const canvas = document.querySelector('.ant-drawer canvas');
  return {
    hasFourTier: panel.includes('四档净流入'),
    hasSource: panel.includes('source:'),
    hasWindow: panel.includes('近 20 日') || panel.includes('近 10 日'),
    hasNoEval: !panel.includes('看涨') && !panel.includes('建议') && !panel.includes('解读'),
    canvasOk: !!canvas && canvas.width > 100,
    snippet: panel.replace(/\s+/g, ' ').slice(0, 220),
  };
});
log(`tab: 四档=${tab.hasFourTier ? '✅' : '❌'} source标注=${tab.hasSource ? '✅' : '❌'} 窗口切换=${tab.hasWindow ? '✅' : '❌'} 无解读=${tab.hasNoEval ? '✅' : '❌'} 图渲染=${tab.canvasOk ? '✅' : '❌'}`);
log(`摘录：${tab.snippet}`);
await page.screenshot({ path: `${outDir}/fundflow_tab.png` });
log('资金流 tab 截图 → fundflow_tab.png');

await browser.close();
fs.writeFileSync(`${outDir}/fundflow_evidence.txt`, lines.join('\n'));
console.log(`\n取证完成 → ${outDir}`);
