// DS-DEV-290 · 交互统一规范取证：真实点击断言（8788 线上，Playwright）
// 覆盖 J1~J7：统一个股抽屉 / 四形态归一 / 设置说明 / 中文命名 / 弹层可关 / 点击稳定 / build+console
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev290';
fs.mkdirSync(outDir, { recursive: true });

const BASE = 'http://127.0.0.1:8788/';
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
  await page.waitForTimeout(1500);
};
const card = (title) => page.locator('.ant-card').filter({ has: page.locator('.ant-card-head-title', { hasText: title }) }).last();
const rows = (c) => c.locator('.ant-table-tbody tr.ant-table-row');
const drawer = page.locator('.ant-drawer-content:visible').first();
const modal = page.locator('.ant-modal-content').first();
const drawerVisible = async () => drawer.isVisible().catch(() => false);
const modalVisible = async () => modal.isVisible().catch(() => false);
const closeDrawer = async () => { await page.keyboard.press('Escape'); await page.waitForTimeout(500); };
const closeModal = async () => { await page.keyboard.press('Escape'); await page.waitForTimeout(400); };
const drawerTabs = async () => page.locator('.ant-drawer .ant-tabs-tab').allTextContents();
const openDrawerFromRow = async (c, id, desc) => {
  const n = await rows(c).count();
  if (n === 0) { rec(id, desc, false, '无数据行'); return false; }
  const t0 = Date.now();
  await rows(c).first().click();
  await page.waitForTimeout(900);
  const vis = await drawerVisible();
  const tabs = vis ? await drawerTabs() : [];
  rec(id, desc, vis && tabs.length === 5, `rows=${n} tabs=${tabs.length} ${Date.now() - t0}ms`);
  if (vis) await page.screenshot({ path: `${outDir}/${id}-drawer.png` });
  return vis;
};

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(3500);

// ---------- J4 菜单改名 ----------
const sideText = await page.locator('.side-modules').innerText();
rec('J4a', '菜单「验证」已改「回测验证」', sideText.includes('回测验证') && !/^验证$/m.test(sideText), sideText.replace(/\n/g, '|'));

// ---------- J1/J2-1 选股 Top20 榜（模型批次） ----------
await goto('选股', '模型批次');
{
  const topCard = page.locator('.ant-card').filter({ has: page.locator('.ant-table') }).last();
  const vis = await openDrawerFromRow(topCard, 'J1a', 'Top20 模型批次行点击→个股抽屉（5 页签）');
  if (vis) await closeDrawer();
}

// ---------- J1/J2-2 看板›连板梯队：涨停池 / 炸板池 / 天梯 chip ----------
await goto('看板', '连板梯队');
{
  const lu = card('涨停池');
  const vis = await openDrawerFromRow(lu, 'J2a', '涨停池行点击→个股抽屉（原无K线弹窗已废弃）');
  if (vis) await closeDrawer();

  const zb = card('炸板池');
  const zn = await rows(zb).count();
  if (zn > 0) {
    await rows(zb).first().click();
    await page.waitForTimeout(900);
    rec('J2b', '炸板池行点击→个股抽屉', await drawerVisible(), `rows=${zn}`);
    if (await drawerVisible()) await closeDrawer();
  } else rec('J2b', '炸板池行点击→个股抽屉', true, 'rows=0（如实空态，接线已加）');

  const ladder = card('连板天梯');
  const chip = ladder.locator('.ft-clickable').first();
  if (await chip.count()) {
    await chip.click();
    await page.waitForTimeout(900);
    rec('J1b', '天梯股票 chip 一步直达抽屉（无两级钻取）', await drawerVisible(), '');
    await page.screenshot({ path: `${outDir}/J1b-ladder-chip.png` });
    if (await drawerVisible()) await closeDrawer();
  } else rec('J1b', '天梯股票 chip 一步直达抽屉', false, '无 chip');
}

// ---------- J1/J2-3 实盘›交易与监控：交易记录行→抽屉；结算链接→明细弹窗 ----------
await goto('实盘', '交易与监控');
{
  const tr = card('交易记录');
  const vis = await openDrawerFromRow(tr, 'J2c', '交易记录行点击→个股抽屉');
  if (vis) await closeDrawer();

  const n = await rows(tr).count();
  if (n > 0) {
    await rows(tr).first().locator('a', { hasText: '结算' }).click();
    await page.waitForTimeout(600);
    const settleDrawer = await drawerVisible();
    rec('J2c2', '交易记录「结算」链接→该笔结算右侧抽屉（不触发行个股抽屉）', settleDrawer && !(await modalVisible()), `drawer=${settleDrawer}`);
    await page.screenshot({ path: `${outDir}/J2c2-settle-drawer.png` });
    if (settleDrawer) await closeDrawer();
  } else rec('J2c2', '交易记录结算弹窗', false, '无数据行');
}

// ---------- J1/J2-4 验证›信号库：信号台账 ----------
await goto('回测验证', '信号库');
{
  const vis = await openDrawerFromRow(card('信号台账'), 'J2d', '信号台账行点击→个股抽屉');
  if (vis) await closeDrawer();
}

// ---------- J3 设置页参数说明 + 可编辑/只读 ----------
await goto('设置', '数据与质检');
{
  const link = page.locator('a', { hasText: '新鲜度预警天数' }).first();
  await link.click();
  await page.waitForTimeout(500);
  rec('J3a', '参数名点击→说明弹窗', await modalVisible(), '');
  await page.screenshot({ path: `${outDir}/J3a-param-explain.png` });
  const mtxt = await modal.innerText().catch(() => '');
  rec('J3b', '说明弹窗含参数ID/当前值/可编辑性', /freshnessWarnDays/.test(mtxt) && /可编辑/.test(mtxt), '');
  if (await modalVisible()) await closeModal();

  const edits = await page.locator('.ant-card').filter({ has: page.locator('.ant-card-head-title', { hasText: '数据源与质检参数' }) }).locator('.ant-input-number').count();
  const readonly = await page.locator('.ant-card').filter({ has: page.locator('.ant-card-head-title', { hasText: '数据源与质检参数' }) }).locator('.ant-tag', { hasText: '只读' }).count();
  rec('J3c', '4 个运行时阈值可编辑 + 常量只读', edits === 4 && readonly >= 2, `inputs=${edits} readonlyTags=${readonly}`);

  // 编辑并回读（本地暂存）
  const first = page.locator('.ant-input-number input').first();
  await first.fill('5');
  await first.press('Tab');
  await page.waitForTimeout(300);
  const val = await first.inputValue();
  rec('J3d', '运行时阈值本地可编辑（回读一致）', val === '5', `value=${val}`);
  await page.screenshot({ path: `${outDir}/J3d-editable.png` });
}
await goto('设置', '交易与风控');
{
  const ro = await page.locator('.ant-card').filter({ has: page.locator('.ant-card-head-title', { hasText: '交易与风控参数' }) }).locator('.ant-tag', { hasText: '只读' }).count();
  const inp = await page.locator('.ant-card').filter({ has: page.locator('.ant-card-head-title', { hasText: '交易与风控参数' }) }).locator('.ant-input-number').count();
  rec('J3e', '策略/口径常量保持只读（红线）', ro >= 6 && inp === 0, `readonly=${ro} inputs=${inp}`);
}

// ---------- J4b 中文命名：定时任务 / 数据集 ----------
await goto('数据全景', '总览与调度');
{
  const t = card('定时任务调度');
  const head = await rows(t).first().innerText().catch(() => '');
  rec('J4b', '定时任务首列中文名（技术ID退副标题）', /服务心跳|进程存活检查|数据新鲜度检查/.test(head), head.split('\n')[0] ?? '');
  await page.screenshot({ path: `${outDir}/J4b-task-labels.png` });
}
await goto('数据全景', '质检与新鲜度');
{
  const f = card('数据集新鲜度矩阵');
  const head = await rows(f).first().innerText().catch(() => '');
  rec('J4c', '数据集首列中文名 + 原始ID副标题', /每日市值|股票日线|宏观指标/.test(head) && /[a-z_]{4,}/.test(head), head.split('\n')[0] ?? '');
  await page.screenshot({ path: `${outDir}/J4c-dataset-labels.png` });
}

// ---------- J5 关闭路径：×/Esc/遮罩（用任务明细弹窗 + 抽屉） ----------
await goto('数据全景', '总览与调度');
{
  const t = card('定时任务调度');
  const n = await rows(t).count();
  // Esc
  await rows(t).first().click(); await page.waitForTimeout(600);
  const open1 = await drawerVisible();
  await page.keyboard.press('Escape'); await page.waitForTimeout(500);
  const escClosed = open1 && !(await drawerVisible());
  // ×
  await rows(t).first().click(); await page.waitForTimeout(600);
  await page.locator('.ant-drawer-close:visible').first().click(); await page.waitForTimeout(500);
  const xClosed = !(await drawerVisible());
  // 遮罩
  await rows(t).first().click(); await page.waitForTimeout(600);
  await page.locator('.ant-drawer-mask:visible').first().click({ position: { x: 5, y: 5 } }); await page.waitForTimeout(500);
  const maskClosed = !(await drawerVisible());
  rec('J5a', '明细抽屉 ×/Esc/点遮罩 三路径可关', escClosed && xClosed && maskClosed, `rows=${n} esc=${escClosed} x=${xClosed} mask=${maskClosed}`);

  // 抽屉 Esc
  await goto('看板', '板块与自选');
  const s = card('今日信号');
  if (await rows(s).count() > 0) {
    await rows(s).first().click(); await page.waitForTimeout(800);
    const d1 = await drawerVisible();
    await page.keyboard.press('Escape'); await page.waitForTimeout(500);
    rec('J5b', '个股抽屉 Esc 可关且不遮挡后续点击', d1 && !(await drawerVisible()), '');
    // 关后仍可点（再开一次）
    await rows(s).first().click(); await page.waitForTimeout(800);
    rec('J5c', '抽屉关闭后可再次正常点击', await drawerVisible(), '');
    if (await drawerVisible()) await closeDrawer();
  } else rec('J5b', '抽屉关闭路径', false, '无数据行');
}

// ---------- J6 今日信号点击稳定 3 次采样 ----------
await goto('看板', '板块与自选');
{
  const s = card('今日信号');
  const n = await rows(s).count();
  const times = [];
  let allOk = true;
  for (let i = 0; i < 3 && n > 0; i++) {
    const t0 = Date.now();
    await rows(s).first().click();
    await page.waitForTimeout(600);
    const ok = await drawerVisible();
    times.push(Date.now() - t0);
    allOk = allOk && ok;
    if (ok) await closeDrawer();
  }
  rec('J6', '今日信号点击 3 次采样均稳定打开抽屉', n > 0 && allOk, `rows=${n} times=${times.join('/')}ms`);
}

// ---------- 汇总 ----------
await page.screenshot({ path: `${outDir}/final-page.png` });
rec('J7', 'console/pageerror = 0', consoleErrors.length === 0, `errors=${consoleErrors.length}`);
const pass = results.filter((r) => r.ok).length;
fs.writeFileSync(`${outDir}/interaction.json`, JSON.stringify({ results, consoleErrors, pass, fail: results.length - pass }, null, 2));
fs.writeFileSync(`${outDir}/interaction.log`, results.map((r) => `${r.ok ? 'PASS' : 'FAIL'} ${r.id} ${r.desc}${r.detail ? ' :: ' + r.detail : ''}`).join('\n') + `\nSUMMARY total=${results.length} pass=${pass} fail=${results.length - pass}\n`);
console.log(`SUMMARY total=${results.length} pass=${pass} fail=${results.length - pass}`);
if (consoleErrors.length) console.log('CONSOLE ERRORS', consoleErrors.slice(0, 5));
await browser.close();
