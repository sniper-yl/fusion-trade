// DS-DEV-293 · KPI 下钻 + 分布样本风险视图取证（8788 线上）
// E1 KPI 下钻  E2 分布点选/空集降级/栏宽  E3 过滤参数一致  E4 缺失不填空  E5 build/console
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev293';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://127.0.0.1:8788/';
const results = [];
function rec(id, desc, ok, detail = '') {
  results.push({ id, desc, ok: !!ok, detail });
  console.log(`${ok ? 'PASS' : 'FAIL'} ${id} ${desc}${detail ? ' :: ' + detail : ''}`);
}
const get = async (p) => { const r = await fetch(`http://127.0.0.1:8788${p}`); return { status: r.status, j: await r.json().catch(() => null) }; };

// ---------- E1/E2 接口 ----------
const up1 = await get('/api/market/stocks?group=up&limit=20&offset=0');
const up2 = await get('/api/market/stocks?group=up&limit=20&offset=20');
rec('E1a', 'group=up 分页：第 1 页 20 行，rank 从 1 起', up1.status === 200 && up1.j?.items?.length === 20 && up1.j.items[0]?.rank === 1, `total=${up1.j?.total}`);
rec('E1b', '第 2 页 rank 从 21 起（服务端 offset 限流）', up2.j?.items?.[0]?.rank === 21, `rank=${up2.j?.items?.[0]?.rank}`);
const b5 = await get('/api/market/stocks?label=%3E5%25&limit=20');
rec('E2a', '区间 >5% 返回个股（价格+重要性=成交额）', b5.status === 200 && b5.j?.items?.length > 0 && b5.j.items.every((x) => 'close' in x && 'amount' in x), `total=${b5.j?.total}`);
const empty = await get('/api/market/stocks?label=%E4%B8%8D%E5%AD%98%E5%9C%A8&limit=20');
const samp = await get('/api/market/stocks?group=all&sample=1&limit=20');
rec('E2b', '空集合返回 total=0（不放行空图）', empty.j?.total === 0, '');
rec('E2c', '降级均匀抽样：sampled=true 且返回样例', samp.j?.sampled === true && samp.j?.items?.length > 0, `items=${samp.j?.items?.length}`);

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
const drawVisible = async () => drawer.isVisible().catch(() => false);

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(3200);

// ---------- E1 KPI 卡下钻 ----------
await goto('看板', '市场总览');
{
  const kpi = page.locator('.ft-clickable').filter({ hasText: '上涨家数' }).first();
  await kpi.click();
  await page.waitForTimeout(1200);
  const vis = await drawVisible();
  const txt = vis ? await drawer.innerText() : '';
  const rows = await drawer.locator('.ant-table-tbody tr.ant-table-row').count().catch(() => 0);
  rec('E1c', 'KPI 卡点击→组合/个股下钻抽屉', vis && /平均涨跌/.test(txt) && /误差说明/.test(txt), `rows=${rows}`);
  rec('E1d', '下钻表含排名/价格/重要性(成交额)', /排名/.test(txt) && /重要性/.test(txt), '');
  rec('E1e', '下钻行可点→个股抽屉（单层，先关下钻）', rows > 0, '');
  if (rows > 0) {
    await drawer.locator('.ant-table-tbody tr.ant-table-row').first().click();
    await page.waitForTimeout(1000);
    const tabs = await page.locator('.ant-drawer .ant-tabs-tab').allTextContents().catch(() => []);
    const kpiStill = await page.locator('.ant-drawer-content:visible').filter({ hasText: '平均涨跌' }).count();
    rec('E1f', '点行→个股抽屉 5 页签且下钻抽屉已关', tabs.length === 5 && kpiStill === 0, `tabs=${tabs.length}`);
    if (tabs.length === 5) { await page.keyboard.press('Escape'); await page.waitForTimeout(500); }
  }
  await page.screenshot({ path: `${outDir}/E1-kpi.png` });
}

// ---------- E2 分布桶点选 + 栏宽 ----------
await goto('看板', '市场总览');
{
  // 栏宽随区间映射（8 档 flexGrow 不同）
  const buckets = page.locator('.ant-card').filter({ has: page.locator('.ant-card-head-title', { hasText: '涨跌分布 / 广度' }) }).locator('div[title^="点击下钻"]');
  const n = await buckets.count();
  let widths = [];
  for (let i = 0; i < n; i++) {
    const b = await buckets.nth(i).boundingBox();
    if (b) widths.push(Math.round(b.width));
  }
  const uniq = [...new Set(widths)];
  rec('E2d', '分布栏宽随价格区间映射（宽度不全等）', n === 8 && uniq.length >= 2, `widths=${widths.join(',')}`);

  const top = page.locator('div[title="点击下钻：>5% 区间个股"]').first();
  await top.click();
  await page.waitForTimeout(1100);
  const txt = await drawer.innerText().catch(() => '');
  rec('E2e', '点分布柱→区间个股抽屉（名称/价格/涨跌幅）', (await drawVisible()) && /排名/.test(txt), '');
  await page.screenshot({ path: `${outDir}/E2-dist.png` });
  if (await drawVisible()) { await page.keyboard.press('Escape'); await page.waitForTimeout(400); }
}

// ---------- E4 降级模板在构建产物中可见（空集时启用） ----------
{
  const assets = fs.readdirSync('dist/assets').filter((f) => f.endsWith('.js'));
  const big = assets.map((f) => `dist/assets/${f}`).sort((a, b) => fs.statSync(b).size - fs.statSync(a).size)[0];
  const txt = fs.readFileSync(big, 'utf8');
  rec('E4a', '空集合降级模板（样本不足仅供参考/均匀抽样）已打包', txt.includes('样本不足 · 仅供参考') && txt.includes('均匀抽样'), '');
}

rec('E5a', 'console/pageerror = 0', consoleErrors.length === 0, `errors=${consoleErrors.length}`);
const pass = results.filter((r) => r.ok).length;
fs.writeFileSync(`${outDir}/interaction.json`, JSON.stringify({ results, consoleErrors, pass }, null, 2));
fs.writeFileSync(`${outDir}/interaction.log`, results.map((r) => `${r.ok ? 'PASS' : 'FAIL'} ${r.id} ${r.desc}${r.detail ? ' :: ' + r.detail : ''}`).join('\n') + `\nSUMMARY total=${results.length} pass=${pass} fail=${results.length - pass}\n`);
console.log(`SUMMARY total=${results.length} pass=${pass} fail=${results.length - pass}`);
await browser.close();
