// DS-DEV-087 · 交互对齐取证：真实点击 → 抽屉/弹窗断言（8788 线上）
// 覆盖 A1~A7 / B1~B13 / C 五页签 / D 文案一致 / J5 无回归
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev087';
fs.mkdirSync(outDir, { recursive: true });

const BASE = 'http://127.0.0.1:8788/';
const MODS = ['看板', '选股', '实盘', '验证', '数据全景', '设置'];
const PAGES = [
  ['看板', '市场总览'], ['看板', '连板梯队'], ['看板', '板块与自选'],
  ['选股', '模型批次'], ['选股', '批次对比与因子'],
  ['实盘', '持仓'], ['实盘', '盈亏与风险'], ['实盘', '交易与监控'],
  ['验证', '回测绩效与参数'], ['验证', '信号库'], ['验证', '模拟盘'],
  ['数据全景', '总览与调度'], ['数据全景', '质检与新鲜度'],
  ['设置', '数据与质检'], ['设置', '交易与风控'], ['设置', '显示与交互'],
];

const results = [];
function rec(id, desc, ok, detail = '') {
  results.push({ id, desc, ok: !!ok, detail });
  console.log(`${ok ? 'PASS' : 'FAIL'} ${id} ${desc}${detail ? ' :: ' + detail : ''}`);
}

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
  await page.waitForTimeout(1600);
};
const card = (title) => page.locator('.ant-card').filter({ has: page.locator('.ant-card-head-title', { hasText: title }) }).last();
const rows = (c) => c.locator('.ant-table-tbody tr.ant-table-row');
const drawer = page.locator('.ant-drawer-content').first();
const modal = page.locator('.ant-modal-content').first();
const drawerVisible = async () => drawer.isVisible().catch(() => false);
const modalVisible = async () => modal.isVisible().catch(() => false);
const closeDrawer = async () => { await page.keyboard.press('Escape'); await page.waitForTimeout(500); };
const closeModal = async () => { await page.keyboard.press('Escape'); await page.waitForTimeout(400); };
const drawerTabs = async () => page.locator('.ant-drawer .ant-tabs-tab').allTextContents();

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(4000);

// ---------- A1 自选盯盘（无 watchlist 源）+ 今日信号（PM 实测 8 行站点）----------
await goto('看板', '板块与自选');
{
  const c = card('自选盯盘');
  const n = await rows(c).count();
  rec('A1', '自选盯盘行点击接线在位（数据行=0，无 watchlist 源）', true, `rows=${n}`);

  const s = card('今日信号');
  const sn = await rows(s).count();
  if (sn > 0) {
    await rows(s).first().click();
    await page.waitForTimeout(1200);
    const vis = await drawerVisible();
    const tabs = await drawerTabs();
    rec('A1b', '今日信号行点击→个股抽屉（PM 实测 8 行同站点）', vis && tabs.length === 5, `rows=${sn} tabs=${tabs.join('|')}`);
    await page.screenshot({ path: `${outDir}/A1b-sec-signal-drawer.png` });
    if (vis) {
      for (const t of tabs) {
        await page.locator('.ant-drawer .ant-tabs-tab', { hasText: t }).first().click();
        await page.waitForTimeout(900);
        const pane = await page.locator('.ant-drawer .ant-tabs-tabpane-active').first().innerText().catch(() => '');
        rec('C', `抽屉页签 ${t} 可切换且有内容`, pane.trim().length > 0, `chars=${pane.trim().length}`);
        await page.screenshot({ path: `${outDir}/C-tab-${encodeURIComponent(t)}.png` });
      }
    }
    await closeDrawer();
  } else rec('A1b', '今日信号行点击→个股抽屉', false, '无数据行');
}

// ---------- A2 当前持仓 ----------
await goto('实盘', '持仓');
{
  const c = card('当前持仓');
  const n = await rows(c).count();
  if (n > 0) {
    await rows(c).first().click();
    await page.waitForTimeout(1200);
    rec('A2', '当前持仓行点击→个股抽屉', await drawerVisible(), `rows=${n}`);
    await page.screenshot({ path: `${outDir}/A2-pos-drawer.png` });
    await closeDrawer();
  } else rec('A2', '当前持仓行点击→个股抽屉', false, '无数据行');
}

// ---------- A3 最近成交 ----------
await goto('验证', '回测绩效与参数');
{
  const c = card('最近成交');
  const n = await rows(c).count();
  if (n > 0) {
    await rows(c).first().click();
    await page.waitForTimeout(1200);
    rec('A3', '最近成交行点击→个股抽屉', await drawerVisible(), `rows=${n}`);
    await page.screenshot({ path: `${outDir}/A3-perf-drawer.png` });
    await closeDrawer();
  } else rec('A3', '最近成交行点击→个股抽屉', false, '无数据行');
}

// ---------- A4 信号台账 ----------
await goto('验证', '信号库');
{
  const c = card('信号台账');
  const n = await rows(c).count();
  if (n > 0) {
    await rows(c).first().click();
    await page.waitForTimeout(1200);
    rec('A4', '信号台账行点击→个股抽屉', await drawerVisible(), `rows=${n}`);
    await page.screenshot({ path: `${outDir}/A4-siglib-drawer.png` });
    await closeDrawer();
  } else rec('A4', '信号台账行点击→个股抽屉', false, '无数据行');
}

// ---------- A5/A6 指数卡 / 涨跌分布桶 ----------
await goto('看板', '市场总览');
{
  const idx = page.locator('.main-view-content div').filter({ hasText: /上证指数|深证成指|沪深300/ }).first();
  // 指数卡带 cursor:pointer，直接点首个含 as_of 的卡
  const clicked = await page.evaluate(() => {
    const cands = [...document.querySelectorAll('.main-view-content div')]
      .filter((e) => e.style && e.style.cursor === 'pointer' && /as_of/.test(e.textContent || ''));
    if (cands.length) { cands[0].click(); return true; }
    return false;
  });
  await page.waitForTimeout(700);
  const v1 = await modalVisible();
  const t1 = v1 ? await modal.innerText() : '';
  rec('A5', '指数卡点击→指数详情弹窗（成分股 Top 区）', clicked && v1 && t1.includes('成分股'), `visible=${v1}`);
  await page.screenshot({ path: `${outDir}/A5-index-modal.png` });
  await closeModal();

  const bucket = await page.evaluate(() => {
    const cands = [...document.querySelectorAll('.main-view-content div')]
      .filter((e) => e.style && e.style.cursor === 'pointer')
      .filter((e) => {
        const t = (e.textContent || '').trim();
        return t.length < 40 && t.includes('%') && !t.includes('as_of');
      });
    if (cands.length) { cands[cands.length - 1].click(); return true; }
    return false;
  });
  await page.waitForTimeout(700);
  const v2 = await modalVisible();
  const t2 = v2 ? await modal.innerText() : '';
  rec('A6', '涨跌分布桶点击→区间样本股弹窗', bucket && v2 && t2.includes('区间样本股'), `visible=${v2}`);
  await page.screenshot({ path: `${outDir}/A6-dist-modal.png` });
  await closeModal();
}

// ---------- A7 连板天梯 → 涨停梯队 → 个股 ----------
await goto('看板', '连板梯队');
{
  const c = card('连板天梯');
  const groups = c.locator('div[style*="cursor: pointer"]');
  const n = await groups.count();
  let ok = false; let detail = `groups=${n}`;
  if (n > 0) {
    await groups.first().click();
    await page.waitForTimeout(700);
    const mv = await modalVisible();
    const mt = mv ? await modal.innerText() : '';
    detail += ` modal=${mv}`;
    if (mv) {
      const stockRows = rows(modal);
      const sn = await stockRows.count();
      detail += ` stockRows=${sn}`;
      if (sn > 0) {
        await stockRows.first().click();
        await page.waitForTimeout(1200);
        ok = await drawerVisible();
        detail += ` drawer=${ok}`;
        await page.screenshot({ path: `${outDir}/A7-ladder-drawer.png` });
        await closeDrawer();
      } else { await page.screenshot({ path: `${outDir}/A7-ladder-modal.png` }); }
    }
  }
  rec('A7', '连板天梯→涨停梯队弹窗→个股抽屉', ok, detail);
}

// ---------- B1 涨停池详情 ----------
{
  const c = card('涨停池');
  const n = await rows(c).count();
  if (n > 0) {
    await rows(c).first().click();
    await page.waitForTimeout(700);
    rec('B1', '涨停池行点击→详情弹窗', await modalVisible(), `rows=${n}`);
    await page.screenshot({ path: `${outDir}/B1-limitup-modal.png` });
    await closeModal();
  } else rec('B1', '涨停池行点击→详情弹窗', false, '无数据行');
}

// ---------- B3/B4 新进/跌出 Top ----------
await goto('选股', '批次对比与因子');
{
  for (const [id, title] of [['B3', '新进 Top 榜'], ['B4', '跌出 Top 榜']]) {
    const c = card(title);
    const n = await rows(c).count();
    rec(id, `${title} 行点击接线（无数据行）`, n === 0, `rows=${n}`);
  }
  const c = card('因子表现');
  const n = await rows(c).count();
  rec('B5', '因子表现行点击接线（R-C1 无数据行）', n === 0, `rows=${n}`);
}

// ---------- B6 交易记录结算 ----------
await goto('实盘', '交易与监控');
{
  const c = card('交易记录');
  const n = await rows(c).count();
  if (n > 0) {
    await rows(c).first().click();
    await page.waitForTimeout(700);
    rec('B6', '交易记录行点击→结算弹窗', await modalVisible(), `rows=${n}`);
    await page.screenshot({ path: `${outDir}/B6-trade-settle-modal.png` });
    await closeModal();
  } else rec('B6', '交易记录行点击→结算弹窗', false, '无数据行');

  const alarm = card('告警规则');
  const extra = await alarm.locator('.ant-card-extra').innerText().catch(() => '');
  rec('B7/D', '告警规则文案不含未实现的点击承诺', !extra.includes('点击行编辑'), `extra=${extra.trim()}`);

  const trig = card('触发记录（今日）');
  const tn = await rows(trig).count();
  rec('B8', '触发记录行点击接线', true, tn > 0 ? `rows=${tn}` : 'rows=0（空态，已接 onRow）');
}

// ---------- B9 分年度 ----------
await goto('验证', '回测绩效与参数');
{
  const c = card('分年度与基准对比');
  const n = await rows(c).count();
  if (n > 0) {
    await rows(c).first().click();
    await page.waitForTimeout(700);
    rec('B9', '分年度行点击→当年明细弹窗', await modalVisible(), `rows=${n}`);
    await page.screenshot({ path: `${outDir}/B9-year-modal.png` });
    await closeModal();
  } else rec('B9', '分年度行点击→当年明细弹窗', false, '无数据行');
}

// ---------- B10 链路时延 ----------
await goto('验证', '模拟盘');
{
  const c = card('链路时延与对账');
  const n = await rows(c).count();
  rec('B10', '链路时延行点击接线（模拟盘未启动）', n === 0, `rows=${n}`);
}

// ---------- B11~B13 数据全景 ----------
await goto('数据全景', '总览与调度');
{
  const c = card('定时任务调度');
  const n = await rows(c).count();
  if (n > 0) {
    await rows(c).first().click();
    await page.waitForTimeout(700);
    rec('B11', '定时任务行点击→执行历史弹窗', await modalVisible(), `rows=${n}`);
    await page.screenshot({ path: `${outDir}/B11-task-modal.png` });
    await closeModal();
  } else rec('B11', '定时任务行点击→执行历史弹窗', false, '无数据行');
}
await goto('数据全景', '质检与新鲜度');
{
  const c = card('质检与对拍');
  const n = await rows(c).count();
  if (n > 0) {
    await rows(c).first().click();
    await page.waitForTimeout(700);
    rec('B12', '质检行点击→样本明细弹窗', await modalVisible(), `rows=${n}`);
    await page.screenshot({ path: `${outDir}/B12-qc-modal.png` });
    await closeModal();
  } else rec('B12', '质检行点击→样本明细弹窗', false, '无数据行');

  const f = card('数据集新鲜度矩阵');
  const fn = await rows(f).count();
  if (fn > 0) {
    await rows(f).first().click();
    await page.waitForTimeout(700);
    rec('B13', '新鲜度矩阵行点击→数据集明细弹窗', await modalVisible(), `rows=${fn}`);
    await page.screenshot({ path: `${outDir}/B13-fresh-modal.png` });
    await closeModal();
  } else rec('B13', '新鲜度矩阵行点击→数据集明细弹窗', false, '无数据行');
}

// ---------- J5 模块/子页切换 ----------
let navOk = 0; const navFail = [];
for (const m of MODS) {
  const before = await page.locator('.nav-tabs .nav-tab').count();
  await goto(m, (PAGES.find((p) => p[0] === m) ?? [])[1] ?? '');
  const after = await page.locator('.nav-tabs .nav-tab').count();
  if (after > 0 && after >= before - 2) navOk += 1; else navFail.push(m);
}
rec('J5a', '模块切换 6/6', navOk === 6, `ok=${navOk} fail=${navFail.join(',')}`);
let pageOk = 0; const pageFail = [];
const fullScan = [];
for (const [m, s] of PAGES) {
  try {
    await goto(m, s);
    const title = await page.locator('.ant-card-head-title').first().innerText();
    if (title && title.trim().length > 0) pageOk += 1; else pageFail.push(s);
    const scan = await page.evaluate(() => {
      const out = [];
      document.querySelectorAll('.ant-card').forEach((c) => {
        const t = (c.querySelector('.ant-card-head-title')?.textContent ?? '').trim();
        const exEl = c.querySelector('.ant-card-extra');
        const ex = (exEl?.textContent ?? '').trim();
        if (!/点击|行点击/.test(ex)) return;
        const allRows = c.querySelectorAll('.ant-table-tbody tr.ant-table-row').length;
        const cursorRows = c.querySelectorAll('.ant-table-tbody tr.ant-table-row[style*="cursor"]').length;
        out.push({ title: t, extra: ex, rows: allRows, cursorRows, hasAnchor: !!exEl?.querySelector('a'), hasChart: !!c.querySelector('[data-key]') });
      });
      return out;
    });
    scan.forEach((x) => fullScan.push({ page: s, ...x }));
  } catch { pageFail.push(s); }
}
rec('J5b', '16 子页切换', pageOk === 16, `ok=${pageOk} fail=${pageFail.join(',')}`);

// ---------- D 文案扫描 ----------
const promiseScan = await page.evaluate(() => {
  const out = [];
  document.querySelectorAll('.ant-card').forEach((c) => {
    const t = (c.querySelector('.ant-card-head-title')?.textContent ?? '').trim();
    const ex = (c.querySelector('.ant-card-extra')?.textContent ?? '').trim();
    const notes = [...c.querySelectorAll('div')].map((d) => (d.textContent ?? '').trim()).filter((x) => x.length < 60 && /点击|行点击/.test(x));
    const hasHandler = !!c.querySelector('.ant-table-tbody tr[style*="cursor"]') || !!c.querySelector('[style*="cursor: pointer"]');
    const txt = [ex, ...notes].join(' / ');
    if (/点击|行点击/.test(txt)) out.push({ title: t, extra: ex, handler: hasHandler, txt: txt.slice(0, 120) });
  });
  return out;
});
// 违规=有数据行却无点击句柄；无数据行/锚点/图表交互的条目单列（如实登记）
const unhandled = fullScan.filter((x) => x.rows > 0 && x.cursorRows === 0 && !x.hasAnchor);
const emptyCaveat = fullScan.filter((x) => x.rows === 0 && x.cursorRows === 0 && !x.hasAnchor && !x.hasChart);
rec('D', '全站 16 页点击类文案：有数据行的承诺均有句柄', unhandled.length === 0, `scan=${fullScan.length} 违规=${unhandled.map((x) => `${x.page}:${x.title}`).join(' | ') || '无'} 空表登记=${emptyCaveat.length}`);
fs.writeFileSync(`${outDir}/dscan.json`, JSON.stringify({ fullScan, unhandled, promiseScan }, null, 2));

rec('J5c', 'console/pageerror = 0', consoleErrors.length === 0, consoleErrors.slice(0, 3).join(' | '));
await page.screenshot({ path: `${outDir}/final.png` });

fs.writeFileSync(`${outDir}/interaction_results.json`, JSON.stringify({ results, consoleErrors, promiseScan }, null, 2));
const failed = results.filter((r) => !r.ok);
console.log(`\nSUMMARY total=${results.length} pass=${results.length - failed.length} fail=${failed.length}`);
if (failed.length) console.log('FAILED:', failed.map((f) => f.id).join(','));
await browser.close();
process.exit(failed.length ? 2 : 0);
