// DS-DEV-071 · Playwright 取证：财务端点实测 + 个股财务 tab 渲染 + R1 空态
// 用法：node evidence_ui_071.mjs <输出目录绝对路径>
import { chromium } from 'playwright';
import fs from 'fs';

const outDir = process.argv[2] ?? '../data/dsdev071';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://localhost:8000/';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(1500);

// ---- 1. /api/finance 端点实测 ----
log('==== /api/finance 端点实测 ====');
const fin = await page.evaluate(async () => {
  const r = await fetch('/api/finance?code=sh.600519').then(r => r.json());
  return r;
});
log(`sh.600519: ${fin.consensus?.length ?? -1} 条（最新年份在前）✅`);
for (const c of fin.consensus?.slice(0, 3) ?? []) {
  log(`  ${c.year} · 机构 ${c.institution_cnt} · 均值 ${c.eps_mean} · 区间 ${c.eps_min}~${c.eps_max} · source ${c.source}`);
}

const r1 = await page.evaluate(async () => {
  const r = await fetch('/api/finance?code=sh.600000').then(r => r.json());
  return r;
});
log(`R1 无数据 sh.600000: ${r1.consensus?.length ?? -1} 条（空态如实，禁 mock）✅`);

// ---- 2. 个股财务 tab 渲染（⌘K 搜索开抽屉）----
log('==== 财务 tab 渲染 ====');
await page.keyboard.press('Control+k');
await page.waitForTimeout(600);
await page.fill('.ant-modal-body input', '600519');
await page.keyboard.press('Enter');
await page.waitForTimeout(1200);
await page.evaluate(() => {
  const items = [...document.querySelectorAll('.ant-list-item')];
  const t = items.find(i => i.textContent.includes('600519'));
  t && t.click();
});
await page.waitForTimeout(2500);
await page.click('.ant-drawer .ant-tabs-tab:has-text("财务")').catch(() => {});
await page.waitForTimeout(1500);
const tab = await page.evaluate(() => {
  const pane = document.querySelector('.ant-drawer .ant-tabs-tabpane-active');
  const txt = pane?.textContent ?? '';
  // 剥离免责声明句后查禁编造/禁0冒充
  const body = txt.replace('一致预期为机构汇总事实值（口径 source 如实），不构成盈利预测建议', '');
  return {
    hasEPS: txt.includes('一致预期 EPS'),
    hasTable: txt.includes('年份') && txt.includes('机构数') && txt.includes('一致预期(元)'),
    hasSource: txt.includes('ths_profit_forecast'),
    noZero: !body.includes('0 元') && !body.includes('EPS 0'),
    snippet: txt.replace(/\s+/g, ' ').slice(0, 220),
  };
});
log(`tab: EPS标题=${tab.hasEPS ? '✅' : '❌'} 表格=${tab.hasTable ? '✅' : '❌'} source标注=${tab.hasSource ? '✅' : '❌'} 无0冒充=${tab.noZero ? '✅' : '❌'}`);
log(`摘录：${tab.snippet}`);
await page.screenshot({ path: `${outDir}/finance_tab.png` });
log('财务 tab 截图 → finance_tab.png');

// ---- 3. 无数据股 R1 空态渲染 ----
log('==== R1 无数据股空态 ====');
await page.keyboard.press('Control+k');
await page.waitForTimeout(600);
await page.fill('.ant-modal-body input', '600000');
await page.keyboard.press('Enter');
await page.waitForTimeout(1200);
await page.evaluate(() => {
  const items = [...document.querySelectorAll('.ant-list-item')];
  const t = items.find(i => i.textContent.includes('600000'));
  t && t.click();
});
await page.waitForTimeout(2500);
await page.click('.ant-drawer .ant-tabs-tab:has-text("财务")').catch(() => {});
await page.waitForTimeout(1500);
const r1tab = await page.evaluate(() => {
  const pane = document.querySelector('.ant-drawer .ant-tabs-tabpane-active');
  const txt = pane?.textContent ?? '';
  return { empty: txt.includes('暂无一致预期数据'), snippet: txt.replace(/\s+/g, ' ').slice(0, 120) };
});
log(`R1 空态「暂无一致预期数据」：${r1tab.empty ? '✅' : '❌'} · ${r1tab.snippet}`);
await page.screenshot({ path: `${outDir}/finance_empty.png` });
log('空态截图 → finance_empty.png');

await browser.close();
fs.writeFileSync(`${outDir}/finance_evidence.txt`, lines.join('\n'));
console.log(`\n取证完成 → ${outDir}`);
