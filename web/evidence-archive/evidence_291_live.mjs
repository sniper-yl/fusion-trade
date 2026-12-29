// DS-DEV-291 · live 实盘接口与前端接线取证（8788 线上，Playwright + fetch）
// E1 四接口/只读  E2 433 笔与持仓聚合  E3 SIM 分离+待核+红线 caption  E4 build/交互/console
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev291';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://127.0.0.1:8788/';
const results = [];
function rec(id, desc, ok, detail = '') {
  results.push({ id, desc, ok: !!ok, detail });
  console.log(`${ok ? 'PASS' : 'FAIL'} ${id} ${desc}${detail ? ' :: ' + detail : ''}`);
}

// ---------- E1 接口 ----------
const get = async (p) => {
  const r = await fetch(`http://127.0.0.1:8788${p}`);
  const j = await r.json().catch(() => null);
  return { status: r.status, j };
};
const trades = await get('/api/live/trades');
const positions = await get('/api/live/positions');
const equity = await get('/api/live/equity');
const cash = await get('/api/live/cash-flow');
rec('E1a', 'GET /api/live/trades 200 且 433 笔', trades.status === 200 && trades.j?.count === 433, `count=${trades.j?.count}`);
rec('E1b', 'GET /api/live/positions 200 且未平仓 3', positions.status === 200 && positions.j?.count === 3, `count=${positions.j?.count}`);
rec('E1c', 'GET /api/live/equity 200 且快照 1 期', equity.status === 200 && equity.j?.count === 1 && equity.j?.item?.total_asset != null, `total_asset=${equity.j?.item?.total_asset}`);
rec('E1d', 'GET /api/live/cash-flow 200 合并 228 行', cash.status === 200 && cash.j?.count === 228, `count=${cash.j?.count}`);
const sample = trades.j?.items?.find((x) => x.stock_code) ?? trades.j?.items?.[0] ?? {};
rec('E1e', '契约字段在位（trade_date/direction/price/quantity/amount/fee/align_status）',
  ['trade_date', 'direction', 'price', 'quantity', 'amount', 'fee', 'align_status'].every((k) => k in sample),
  Object.keys(sample).slice(0, 10).join(','));

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const consoleErrors = [];
page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
page.on('pageerror', (e) => consoleErrors.push(String(e)));

const goto = async (mod, sub) => {
  await page.evaluate((m) => {
    const x = [...document.querySelectorAll('.side-module')].find((e) => e.textContent.includes(m));
    x && x.click();
  }, mod);
  await page.waitForTimeout(400);
  await page.evaluate((s) => {
    const t = [...document.querySelectorAll('.nav-tabs .nav-tab')].find((x) => x.textContent.trim() === s);
    t && t.click();
  }, sub);
  await page.waitForTimeout(1500);
};
const card = (title) => page.locator('.ant-card').filter({ has: page.locator('.ant-card-head-title', { hasText: title }) }).last();
const rows = (c) => c.locator('.ant-table-tbody tr.ant-table-row');
const drawer = page.locator('.ant-drawer-content:visible').first();
const drawerVisible = async () => drawer.isVisible().catch(() => false);

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(3000);

// ---------- E2 持仓页 ----------
await goto('实盘', '持仓');
{
  const c = card('当前持仓');
  const n = await rows(c).count();
  const body = await page.locator('.main-view-content').innerText();
  rec('E2a', '持仓页读 live：未平仓 3 行', n === 3, `rows=${n}`);
  rec('E2b', 'live caption 在位（只读/SIM 不混）', /live 库只读/.test(body) && /SIM 模拟数据不混入/.test(body), '');
  rec('E2c', '账户权益展示（总资产/现金/持仓市值）', /¥15906\.45/.test(body) && /持仓市值/.test(body), '');
  await page.screenshot({ path: `${outDir}/E2-pos.png` });

  const first = rows(c).first();
  const txt = await first.innerText();
  const unmatchedRow = rows(c).filter({ hasText: '代码待核' }).first();
  if (await unmatchedRow.count()) {
    await unmatchedRow.click();
    await page.waitForTimeout(700);
    const dtxt = await page.locator('.ant-drawer-content:visible').first().innerText().catch(() => '');
    const tabs = await page.locator('.ant-drawer .ant-tabs-tab').allTextContents().catch(() => []);
    rec('E3a', '代码待核行→待核说明（不猜 code、不冒充个股抽屉）', /代码待核/.test(dtxt) && tabs.length === 0, `tabs=${tabs.length}`);
    await page.keyboard.press('Escape'); await page.waitForTimeout(400);
  } else rec('E3a', '代码待核行', false, `首行=${txt.slice(0, 30)}`);
  const matchedRow = rows(c).filter({ hasText: '已匹配' }).first();
  if (await matchedRow.count()) {
    await matchedRow.click();
    await page.waitForTimeout(900);
    const tabs = await page.locator('.ant-drawer .ant-tabs-tab').allTextContents().catch(() => []);
    rec('E4a', '持仓行（已匹配）→个股抽屉 5 页签', (await drawerVisible()) && tabs.length === 5, `tabs=${tabs.length}`);
    await page.screenshot({ path: `${outDir}/E4a-pos-drawer.png` });
    if (await drawerVisible()) { await page.keyboard.press('Escape'); await page.waitForTimeout(500); }
  } else rec('E4a', '持仓行→抽屉', false, '无已匹配行');
}

// ---------- E2 交易记录 ----------
await goto('实盘', '交易与监控');
{
  const c = card('交易记录');
  const body = await page.locator('.main-view-content').innerText();
  rec('E2d', '交易页读 live：433 笔标识', /433 笔/.test(body), '');
  const n = await rows(c).count();
  rec('E2e', '交易记录分页行渲染（12/页）', n > 0 && n <= 12, `rows=${n}`);
  rec('E3b', '表中含「代码待核」标注', (await c.innerText()).includes('代码待核'), '');
  await page.screenshot({ path: `${outDir}/E2-trade.png` });

  const matched = rows(c).filter({ hasText: '已对齐' }).first();
  if (await matched.count()) {
    await matched.click();
    await page.waitForTimeout(900);
    const tabs = await page.locator('.ant-drawer .ant-tabs-tab').allTextContents().catch(() => []);
    rec('E4b', 'live 成交行（aligned）→个股抽屉', (await drawerVisible()) && tabs.length === 5, `tabs=${tabs.length}`);
    if (await drawerVisible()) { await page.keyboard.press('Escape'); await page.waitForTimeout(500); }
  } else rec('E4b', 'live 成交行→抽屉', false, '首屏无 aligned 行');
}

// ---------- E3 SIM 分离 ----------
await goto('回测验证', '模拟盘');
{
  const simCard = card('模拟成交（SIM · 旧模拟数据）');
  const txt = await simCard.innerText().catch(() => '');
  rec('E3c', 'SIM 旧模拟数据归模拟盘页且与 live 分离', (await simCard.count()) > 0 && /61 笔/.test(txt) && /不与 live 实盘混/.test(txt), txt.split('\n')[0] ?? '');
  await page.screenshot({ path: `${outDir}/E3-sim.png` });
}

rec('E4c', 'console/pageerror = 0', consoleErrors.length === 0, `errors=${consoleErrors.length}`);
const pass = results.filter((r) => r.ok).length;
fs.writeFileSync(`${outDir}/interaction.json`, JSON.stringify({ results, consoleErrors, pass }, null, 2));
fs.writeFileSync(`${outDir}/interaction.log`, results.map((r) => `${r.ok ? 'PASS' : 'FAIL'} ${r.id} ${r.desc}${r.detail ? ' :: ' + r.detail : ''}`).join('\n') + `\nSUMMARY total=${results.length} pass=${pass} fail=${results.length - pass}\n`);
console.log(`SUMMARY total=${results.length} pass=${pass} fail=${results.length - pass}`);
await browser.close();
