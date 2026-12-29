// DS-DEV-289 · 数据新鲜度图表仪表盘取证（落点：DataView.tsx · 数据全景→质检与新鲜度）
//
// 判据覆盖：E1 图表形式仪表盘（甘特/时间轴 + 状态指示器 + 趋势图）
//          E2 数据来自 /api/monitor/data-freshness 实值（禁造数/禁写死示意值）
//          E3 表格保留为折叠补充面板（点击展开看明细）
//          E4 前端构建通过 + console/pageerror = 0（build.log 由 npm run build 产出）
//          E5 取证齐全（本脚本产出 interaction/console/截图）
//          R1 缺数据「—」不填 0   R3 字段与 API 实际返回一致（禁假设字段）
//          R4 API 不可用时图表降级（禁崩溃、禁显示假数据）
//
// 用法（可复跑）：
//     cd web && npm run build            # 先出 build.log（BUILD_EXIT=0）
//     node evidence_289_freshness.mjs ../data/dsdev289
import { chromium } from 'playwright';
import fs from 'fs';

const outDir = process.argv[2] ?? '../data/dsdev289';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://127.0.0.1:8788/';

const results = [];
function rec(id, desc, ok, detail = '') {
  results.push({ id, desc, ok: !!ok, detail: String(detail) });
  console.log(`${ok ? 'PASS' : 'FAIL'} ${id} ${desc}${detail ? ' :: ' + detail : ''}`);
}
const get = async (p) => {
  const r = await fetch(`http://127.0.0.1:8788${p}`);
  return { status: r.status, j: await r.json().catch(() => null) };
};

// =====================================================================
// ① 接口层：/api/monitor/data-freshness 实值（E2 / R3 / R1 前提）
// =====================================================================
const api = await get('/api/monitor/data-freshness');
rec('A1', 'GET /api/monitor/data-freshness 返回 200 且 items 非空数组',
  api.status === 200 && Array.isArray(api.j?.items) && api.j.items.length > 0,
  `status=${api.status} items=${Array.isArray(api.j?.items) ? api.j.items.length : 'null'} reason=${api.j?.reason ?? '-'}`);

const items = Array.isArray(api.j?.items) ? api.j.items : [];
const LEVELS = ['info', 'warning', 'critical'];
rec('A2', '每个 item 含 table/level/passed/workday_lag 键；level ∈ {info,warning,critical}（R3 禁假设字段）',
  items.length > 0 && items.every((it) => 'table' in it && 'level' in it && 'passed' in it && 'workday_lag' in it
    && typeof it.table === 'string' && LEVELS.includes(String(it.level)) && typeof it.passed === 'boolean'),
  `levels=${JSON.stringify([...new Set(items.map((i) => i.level))])}`);
rec('A3', 'workday_lag 为 number 或 null（null 未被填 0，R1 前提）',
  items.every((it) => it.workday_lag === null || typeof it.workday_lag === 'number'),
  `null_count=${items.filter((i) => i.workday_lag === null).length}`);
const nullLagItem = items.find((i) => i.workday_lag === null);

const past = new Date(Date.now() - 3 * 86400000);
const pastDate = `${past.getFullYear()}-${String(past.getMonth() + 1).padStart(2, '0')}-${String(past.getDate()).padStart(2, '0')}`;
const apiPast = await get(`/api/monitor/data-freshness?date=${pastDate}`);
rec('A4', '按日参数可用（趋势图数据源为同一接口逐日实值）',
  apiPast.status === 200 && (apiPast.j?.items === null || Array.isArray(apiPast.j?.items)),
  `date=${pastDate} status=${apiPast.status} items=${Array.isArray(apiPast.j?.items) ? apiPast.j.items.length : 'null'}`);

// =====================================================================
// ② 浏览器层：页面渲染 / 交互 / 降级
// =====================================================================
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1100 } });
const consoleErrors = [];
const pageErrors = [];
page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text()); });
page.on('pageerror', (e) => pageErrors.push(String(e)));

const goto = async (mod, sub) => {
  await page.evaluate((m) => {
    const x = [...document.querySelectorAll('.side-module')].find((e) => e.textContent.includes(m));
    x && x.click();
  }, mod);
  await page.waitForTimeout(500);
  await page.evaluate((s) => {
    const t = [...document.querySelectorAll('.nav-tabs .nav-tab')].find((x) => x.textContent.trim() === s);
    t && t.click();
  }, sub);
  await page.waitForTimeout(1500);
};
// canvas 非空像素统计（证明图表真渲染，不是空容器）
const canvasInk = async (key) => page.evaluate((k) => {
  const c = document.querySelector(`div[data-key="${k}"] canvas`);
  if (!c) return -1;
  const ctx = c.getContext('2d');
  const d = ctx.getImageData(0, 0, c.width, c.height).data;
  let ink = 0;
  for (let i = 3; i < d.length; i += 4) if (d[i] > 0) ink++;
  return ink;
}, key);

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(2500);
await goto('数据全景', '质检与新鲜度');

// ---------- E1：图表形式仪表盘 ----------
await page.waitForSelector('div[data-key="data:qc:freshness-gantt"] canvas', { timeout: 20000 }).catch(() => {});
await page.waitForTimeout(1500);
const ganttInk = await canvasInk('data:qc:freshness-gantt');
rec('E1a', '甘特图/时间轴已渲染（div[data-key=data:qc:freshness-gantt] + canvas 有非空像素）',
  ganttInk > 500, `canvas_ink_pixels=${ganttInk}`);

await page.waitForSelector('div[data-key="data:qc:freshness-trend"] canvas', { timeout: 20000 }).catch(() => {});
await page.waitForTimeout(1200);
const trendInk = await canvasInk('data:qc:freshness-trend');
rec('E1b', '趋势图已渲染（div[data-key=data:qc:freshness-trend] + canvas 有非空像素）',
  trendInk > 500, `canvas_ink_pixels=${trendInk}`);

const dotCount = await page.locator('[data-testid="freshness-status-grid"] [data-fresh-table]').count();
rec('E1c', '状态仪表盘：每表一个三色圆形指示器（数量 == API items 数）',
  dotCount === items.length, `indicators=${dotCount} api_items=${items.length}`);

// ---------- E2 / R3：图表数据 == API 实值（无多、无少、无造数） ----------
const uiTables = await page.$$eval('[data-testid="freshness-status-grid"] [data-fresh-table]', (els) => els.map((e) => e.getAttribute('data-fresh-table')));
const apiTables = items.map((i) => i.table);
rec('E2a', '状态仪表盘表名集合 == API items 表名集合（禁造数/禁多造/禁少造）',
  uiTables.length === apiTables.length && uiTables.every((t) => apiTables.includes(t)),
  `ui=${uiTables.length} api=${apiTables.length} diff=${JSON.stringify(apiTables.filter((t) => !uiTables.includes(t)))}`);

const lagMismatch = [];
for (const it of items) {
  const el = page.locator(`[data-fresh-table="${it.table}"]`).first();
  const txt = (await el.innerText().catch(() => '')) || '';
  const expect = it.workday_lag == null ? '—' : `${it.workday_lag} 工作日`;
  if (!txt.includes(expect)) lagMismatch.push(`${it.table}:${expect}`);
}
rec('E2b', '每个指示器上的滞后值 == API 的 workday_lag（null → 「—」，R3 字段一致）',
  lagMismatch.length === 0, `mismatch=${JSON.stringify(lagMismatch)}`);

await page.screenshot({ path: `${outDir}/E1-dashboard.png`, fullPage: false });

// ---------- E3：表格保留为折叠补充面板 ----------
const matrixCard = () => page.evaluate(() => {
  const head = [...document.querySelectorAll('.ant-card-head-title')].find((h) => (h.innerText || '').includes('数据集新鲜度矩阵'));
  const card = head?.closest('.ant-card');
  if (!card) return null;
  return {
    rows: card.querySelectorAll('.ant-table-tbody tr.ant-table-row').length,
    headers: card.querySelectorAll('.ant-collapse-header').length,
    label: (card.querySelector('.ant-collapse-header')?.innerText || '').trim(),
  };
});
const before = await matrixCard();
const collapsedHidden = before !== null && before.rows === 0 && before.headers >= 1;
rec('E3a', '数据集新鲜度矩阵默认折叠（折叠面板，点击展开看明细）',
  collapsedHidden, `before_expand=${JSON.stringify(before)}`);

await page.locator('.ant-collapse-header').first().click();
await page.waitForTimeout(900);
const after = await matrixCard();
rec('E3b', '点击展开后明细表可见且行数 == API items 数（27 张表明细）',
  after !== null && after.rows === items.length, `rows=${after?.rows} api_items=${items.length} label=${after?.label}`);
await page.screenshot({ path: `${outDir}/E3-matrix-expanded.png`, fullPage: false });

// ---------- R1：缺数据「—」不填 0 ----------
if (nullLagItem) {
  const cell = await page.evaluate((t) => {
    const head = [...document.querySelectorAll('.ant-card-head-title')].find((h) => (h.innerText || '').includes('数据集新鲜度矩阵'));
    const card = head?.closest('.ant-card');
    if (!card) return null;
    const rows = [...card.querySelectorAll('.ant-table-tbody tr.ant-table-row')];
    const row = rows.find((r) => (r.innerText || '').includes(t));
    if (!row) return null;
    const tds = [...row.querySelectorAll('td')];
    return tds[3]?.innerText?.trim() ?? null;
  }, nullLagItem.table);
  rec('R1a', `无滞后字段的表「${nullLagItem.table}」距今列显「—」而非 0`,
    cell !== null && cell.includes('—') && !/\b0\b/.test(cell), `cell=${JSON.stringify(cell)}`);
  const covCell = await page.evaluate((t) => {
    const head = [...document.querySelectorAll('.ant-card-head-title')].find((h) => (h.innerText || '').includes('数据集新鲜度矩阵'));
    const card = head?.closest('.ant-card');
    if (!card) return null;
    const rows = [...card.querySelectorAll('.ant-table-tbody tr.ant-table-row')];
    const row = rows.find((r) => (r.innerText || '').includes(t));
    if (!row) return null;
    const tds = [...row.querySelectorAll('td')];
    return tds[1]?.innerText?.trim() ?? null;
  }, nullLagItem.table);
  rec('R1b', '无数据的列（覆盖/行数）显「—」而非 0',
    covCell !== null && covCell.includes('—') && !/\d/.test(covCell), `cell=${JSON.stringify(covCell)}`);
} else {
  rec('R1a', '本次 API 无 workday_lag=null 的表（跳过该反例）', true, 'no-null-sample');
}

// ---------- E4：console / pageerror ----------
rec('E4a', '主流程 console error 数 = 0', consoleErrors.length === 0, `console_errors=${consoleErrors.length} ${JSON.stringify(consoleErrors.slice(0, 5))}`);
rec('E4b', '主流程 pageerror 数 = 0', pageErrors.length === 0, `page_errors=${pageErrors.length} ${JSON.stringify(pageErrors.slice(0, 5))}`);

// ---------- R4：API 不可用 → 图表降级（禁崩溃、禁显示假数据） ----------
const degradeErrors = [];
const degradePageErrors = [];
const page2 = await browser.newPage({ viewport: { width: 1600, height: 1100 } });
page2.on('console', (m) => { if (m.type() === 'error') degradeErrors.push(m.text()); });
page2.on('pageerror', (e) => degradePageErrors.push(String(e)));
await page2.route('**/api/monitor/data-freshness**', (route) => route.abort());
await page2.goto(BASE, { waitUntil: 'networkidle' });
await page2.waitForTimeout(2000);
await (async () => {
  await page2.evaluate(() => {
    const x = [...document.querySelectorAll('.side-module')].find((e) => e.textContent.includes('数据全景'));
    x && x.click();
  });
  await page2.waitForTimeout(500);
  await page2.evaluate(() => {
    const t = [...document.querySelectorAll('.nav-tabs .nav-tab')].find((x) => x.textContent.trim() === '质检与新鲜度');
    t && t.click();
  });
  await page2.waitForTimeout(1500);
})();
const degradeState = await page2.evaluate(() => {
  const gantt = document.querySelector('div[data-key="data:qc:freshness-gantt"]');
  const trend = document.querySelector('div[data-key="data:qc:freshness-trend"]');
  const grid = document.querySelector('[data-testid="freshness-status-grid"]');
  return {
    ganttEmpty: gantt?.getAttribute('data-empty') === '1',
    trendEmpty: trend?.getAttribute('data-empty') === '1',
    indicatorCount: grid ? grid.querySelectorAll('[data-fresh-table]').length : 0,
    gridText: (grid?.innerText || '').slice(0, 120),
    bodyAlive: !!document.querySelector('.ant-table') || !!document.querySelector('.side-module'),
  };
});
rec('R4a', 'API 不可用时图表降级为空态（data-empty=1），不渲染假数据',
  degradeState.ganttEmpty && degradeState.trendEmpty,
  `gantt_empty=${degradeState.ganttEmpty} trend_empty=${degradeState.trendEmpty}`);
rec('R4b', 'API 不可用时指示器 0 个且显如实空态文案（禁造数/禁显示假数据）',
  degradeState.indicatorCount === 0 && /如实空态|暂无/.test(degradeState.gridText),
  `indicators=${degradeState.indicatorCount} text=${JSON.stringify(degradeState.gridText)}`);
rec('R4c', 'API 不可用时页面不崩溃（无 pageerror，主体仍在）',
  degradePageErrors.length === 0 && degradeState.bodyAlive,
  `page_errors=${degradePageErrors.length} body_alive=${degradeState.bodyAlive} console_errors=${degradeErrors.length} (其中网络中断噪声 ${degradeErrors.filter((t) => /Failed to load resource|ERR_FAILED|net::/i.test(t)).length} 条为本次主动 abort 所致，非应用错误)`);
await page2.screenshot({ path: `${outDir}/R4-degrade.png`, fullPage: false });
await page2.close();

// ---------- 汇总落盘 ----------
const total = results.length;
const pass = results.filter((r) => r.ok).length;
const fail = total - pass;
const payload = {
  task_id: 'DS-DEV-289',
  generated_at: new Date().toISOString(),
  base: BASE,
  api: { endpoint: '/api/monitor/data-freshness', date: api.j?.date ?? null, items: items.length, levels: [...new Set(items.map((i) => i.level))] },
  total, pass, fail,
  console_errors: consoleErrors.length,
  page_errors: pageErrors.length,
  degrade_console_errors: degradeErrors.length,
  degrade_console_errors_net_abort_noise: degradeErrors.filter((t) => /Failed to load resource|ERR_FAILED|net::/i.test(t)).length,
  degrade_page_errors: degradePageErrors.length,
  results,
};
fs.writeFileSync(`${outDir}/interaction.json`, JSON.stringify(payload, null, 2), 'utf8');
fs.writeFileSync(`${outDir}/interaction.log`,
  results.map((r) => `${r.ok ? 'PASS' : 'FAIL'} ${r.id} ${r.desc}${r.detail ? ' :: ' + r.detail : ''}`).join('\n')
  + `\nSUMMARY total=${total} pass=${pass} fail=${fail}\n`, 'utf8');
fs.writeFileSync(`${outDir}/console.log`,
  [
    `# DS-DEV-289 console/pageerror 取证（主流程 · 数据全景→质检与新鲜度）`,
    `console_error_count=${consoleErrors.length}`,
    ...consoleErrors.map((t) => `[console.error] ${t}`),
    `pageerror_count=${pageErrors.length}`,
    ...pageErrors.map((t) => `[pageerror] ${t}`),
    `# 降级场景（R4：/api/monitor/data-freshness 断网）`,
    `degrade_console_error_count=${degradeErrors.length}`,
    ...degradeErrors.map((t) => `[degrade console.error] ${t}`),
    `degrade_pageerror_count=${degradePageErrors.length}`,
    ...degradePageErrors.map((t) => `[degrade pageerror] ${t}`),
  ].join('\n') + '\n', 'utf8');

await browser.close();
console.log(`SUMMARY total=${total} pass=${pass} fail=${fail}`);
process.exit(fail === 0 ? 0 : 1);
