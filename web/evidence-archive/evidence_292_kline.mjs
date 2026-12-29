// DS-DEV-292 · 指数/板块 K 线接线取证（8788 线上，Playwright + fetch）
// E1 指数接口+抽屉  E2 板块未采集模板  E3 复用组件  E4 缺失不填空  E5 build/console
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev292';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://127.0.0.1:8788/';
const results = [];
function rec(id, desc, ok, detail = '') {
  results.push({ id, desc, ok: !!ok, detail });
  console.log(`${ok ? 'PASS' : 'FAIL'} ${id} ${desc}${detail ? ' :: ' + detail : ''}`);
}
const get = async (p) => { const r = await fetch(`http://127.0.0.1:8788${p}`); return { status: r.status, j: await r.json().catch(() => null) }; };

const idx = await get('/api/indicator/index_K?code=000300.SH&limit=10');
const sector = await get('/api/sector/K?code=880081');
rec('E1a', 'GET /api/indicator/index_K 200 且返回 OHLC+成交量', idx.status === 200 && idx.j?.count > 0 && ['open', 'high', 'low', 'close', 'volume'].every((k) => k in (idx.j.items[0] ?? {})), `count=${idx.j?.count} name=${idx.j?.name}`);
rec('E2a', 'GET /api/sector/K 200 且显式 not_collected', sector.status === 200 && sector.j?.status === 'not_collected' && sector.j?.count === 0, `status=${sector.j?.status} msg=${String(sector.j?.message ?? '').slice(0, 18)}`);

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
  await page.waitForTimeout(1400);
};
const drawer = page.locator('.ant-drawer-content:visible').first();
const drawerVisible = async () => drawer.isVisible().catch(() => false);

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(3000);

// ---------- E1 指数卡 → K 线抽屉 ----------
await goto('看板', '市场总览');
{
  const card = page.locator('div[style*="cursor: pointer"]').filter({ hasText: '沪深300' }).first();
  const target = (await card.count()) ? card : page.getByText('沪深300', { exact: true }).first();
  await target.click();
  await page.waitForTimeout(1600);
  const vis = await drawerVisible();
  const canvases = await page.locator('.ant-drawer-content:visible canvas').count().catch(() => 0);
  const rows = await drawer.locator('.ant-table-tbody tr.ant-table-row').count().catch(() => 0);
  rec('E1b', '指数卡点击→K 线抽屉一次打开', vis && canvases > 0, `drawer=${vis} canvas=${canvases}`);
  rec('E1c', '抽屉内日 K 明细行（价格/成交量）', rows > 0, `rows=${rows}`);
  const txt = await drawer.innerText().catch(() => '');
  rec('E1d', '换手率/主力资金缺失显「—」不填 0', /换手率/.test(txt) && /—/.test(txt) && !/换手率\s*\n?\s*0/.test(txt), '');
  await page.screenshot({ path: `${outDir}/E1-index-k.png` });
  // 行点击切换价格/成交量
  if (rows > 0) {
    const before = await drawer.innerText();
    await drawer.locator('.ant-table-tbody tr.ant-table-row').nth(1).click();
    await page.waitForTimeout(500);
    const after = await drawer.innerText();
    rec('E1e', '点行切换上方价格/成交量', before !== after, '');
  } else rec('E1e', '点行切换', false, '无行');
  if (await drawerVisible()) { await page.keyboard.press('Escape'); await page.waitForTimeout(500); }
}

// ---------- E2 板块热力 → 未采集模板 ----------
await goto('看板', '板块与自选');
{
  const cv = page.locator('.ant-card').filter({ has: page.locator('.ant-card-head-title', { hasText: '板块热力' }) }).locator('canvas').first();
  if (await cv.count()) {
    const box = await cv.boundingBox();
    if (box) await page.mouse.click(box.x + box.width / 2, box.y + box.height / 2);
    await page.waitForTimeout(1200);
    const vis = await drawerVisible();
    const txt = vis ? await drawer.innerText() : '';
    rec('E2b', '板块热力点击→板块详情抽屉（一次打开）', vis, `visible=${vis}`);
    rec('E2c', '「尚未开始采集 / 本周数据非空心」模板在位', /尚未开始采集/.test(txt) && /本周数据非空心/.test(txt), '');
    const canvases = vis ? await page.locator('.ant-drawer-content:visible canvas').count() : -1;
    rec('E4a', '板块无数据不画假线（抽屉内无图表）', vis && canvases === 0, `canvas=${canvases}`);
    await page.screenshot({ path: `${outDir}/E2-sector.png` });
    if (vis) { await page.keyboard.press('Escape'); await page.waitForTimeout(400); }
  } else rec('E2b', '板块热力 canvas', false, '未渲染（热力无数据）');
}

// ---------- E3 复用既有组件（无新抽屉实现） ----------
{
  const files = fs.readdirSync('src/components').filter((f) => f.endsWith('.tsx'));
  const dup = files.filter((f) => /Kline|KLine|IndexDrawer|SectorDrawer/i.test(f));
  rec('E3a', '未新增 K 线/指数/板块专用抽屉组件', dup.length === 0, `matches=${dup.join(',') || '无'}`);
  const hasTradingChart = fs.existsSync('src/components/TradingChart.tsx');
  rec('E3b', '复用既有 TradingChart（StockDetailDrawer 同款 K 线组件）', hasTradingChart, '');
}

rec('E5a', 'console/pageerror = 0', consoleErrors.length === 0, `errors=${consoleErrors.length}`);
const pass = results.filter((r) => r.ok).length;
fs.writeFileSync(`${outDir}/interaction.json`, JSON.stringify({ results, consoleErrors, pass }, null, 2));
fs.writeFileSync(`${outDir}/interaction.log`, results.map((r) => `${r.ok ? 'PASS' : 'FAIL'} ${r.id} ${r.desc}${r.detail ? ' :: ' + r.detail : ''}`).join('\n') + `\nSUMMARY total=${results.length} pass=${pass} fail=${results.length - pass}\n`);
console.log(`SUMMARY total=${results.length} pass=${pass} fail=${results.length - pass}`);
await browser.close();
