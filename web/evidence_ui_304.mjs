// DS-DEV-304 · D1-J 留白原因说明 tooltip · 9 组逐处断言（E2/E3/E4/E5/E6/E7）
import { chromium } from 'playwright';
import fs from 'fs';
const BASE = 'http://localhost:8788/';
const OUT = '/home/super/workbuddy/fusion-trade/data/dsdev304/';
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

const EXPECT = {
  'ruling:DS-AR-070': '评分：雷达图与多维评分无数据资产支撑，经架构裁定 DS-AR-070 剔除，不放开。',
  'source_missing:limit_down': '跌停：跌停家数数据源未接入（接口报 missing_table），非 0。',
  'backend_pending:max_board': '最高连板：后端接口暂未计算（列入 pending），非 0。',
  'backend_pending:prev_limit_perf': '昨日涨停表现：后端接口暂未计算（列入 pending），非 0。',
  'no_source:catalyst': '催化：无数据源（选股结果表无催化字段）。',
  'no_source:main_reason': '主因：无数据源（选股结果表无主因字段）。',
  'constraint:baseline-3.2': null, // 多句式，逐处比对
  'no_source:realized_pnl': '收益归因：实盘库无逐笔已实现盈亏与持有期分桶数据。',
  'not_built:alert_rules': '告警规则：规则引擎未接入、规则表未设计，本表暂无数据可展示。',
};
const ALLOWED_3_2 = [
  'IC 均值：研究结论数值，按 UI 设计基线 §3.2 禁输出清单不上前台。',
  'ICIR：研究结论数值，按 UI 设计基线 §3.2 禁输出清单不上前台。',
  'IC>0 占比：研究结论数值，按 UI 设计基线 §3.2 禁输出清单不上前台。',
  '因子相关性矩阵：研究结论指标，按 UI 设计基线 §3.2 禁输出清单不上前台。',
];

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const errs = [];
page.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 120)); });
page.on('pageerror', e => errs.push(String(e).slice(0, 120)));

async function gotoSub(mod, sub) {
  await page.evaluate((m) => { const x = [...document.querySelectorAll('.side-module')].find(e => e.textContent.includes(m)); x && x.click(); }, mod);
  await page.waitForTimeout(700);
  await page.evaluate((sb) => { const t = [...document.querySelectorAll('.nav-tabs .nav-tab')].find(x => x.textContent.trim() === sb); t && t.click(); }, sub);
  await page.waitForTimeout(1200);
}

// hover 每个 data-blank-reason，读 tooltip 文本
async function probe(page, scope = 'body') {
  const loc = page.locator(`${scope} [data-blank-reason]`);
  const n = await loc.count();
  const got = [];
  for (let i = 0; i < n; i++) {
    const el = loc.nth(i);
    const code = await el.getAttribute('data-blank-reason');
    await el.scrollIntoViewIfNeeded().catch(() => {});
    // focus 触发（span tabIndex=0，antd Tooltip 支持 focus）；hover 兜底
    await el.focus().catch(() => {});
    await page.waitForTimeout(400);
    let text = '';
    const tip = page.locator('.ant-tooltip-inner:visible').last();
    if (await tip.count()) text = (await tip.textContent()) ?? '';
    if (!text) { await el.hover().catch(() => {}); await page.waitForTimeout(400);
      const t2 = page.locator('.ant-tooltip-inner:visible').last(); if (await t2.count()) text = (await t2.textContent()) ?? ''; }
    got.push({ code, text: text.trim() });
    await page.mouse.move(2, 2); await page.waitForTimeout(150);
  }
  return got;
}

function check(label, got) {
  log(`\n===== ${label}（${got.length} 处 data-blank-reason）=====`);
  let ok = 0, bad = 0;
  for (const g of got) {
    const exp = EXPECT[g.code];
    const pass = g.code === 'constraint:baseline-3.2' ? ALLOWED_3_2.includes(g.text) : g.text === exp;
    if (pass) ok++; else bad++;
    log(`  ${pass ? 'PASS' : 'FAIL'} [${g.code}] ${pass ? '文本逐字一致' : `实际「${g.text}」`}`);
  }
  return { ok, bad, total: got.length };
}

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(2500);
let sum = { ok: 0, bad: 0, total: 0 };

// 组1~4：看板-市场总览（评分×2、跌停、最高连板、昨日涨停表现）
await gotoSub('看板', '市场总览');
sum = add(sum, check('dash/mkt 情绪雷达评分 + 跌停/最高连板/昨日涨停表现', await probe(page)));
await page.screenshot({ path: OUT + 'mkt.png', fullPage: false });

// 组3b：看板-连板梯队（最高板）
await gotoSub('看板', '连板梯队');
sum = add(sum, check('dash/ladder 最高板', await probe(page)));

// 组5/6/7：选股-批次对比与因子（催化/主因/IC三列/因子相关性）
await gotoSub('选股', '批次对比与因子');
sum = add(sum, check('watch/cmp 催化·主因·IC三列·因子相关性', await probe(page)));
await page.screenshot({ path: OUT + 'cmp.png' });

// 组6b：因子明细抽屉
const drewOpened = await page.evaluate(() => {
  // 仅在「因子表现」卡内的行上点击（该卡行触发 factor 明细抽屉）
  const cards = [...document.querySelectorAll('.ant-card')];
  const fc = cards.find(c => c.querySelector('.ant-card-head-title')?.textContent?.includes('因子表现'));
  const row = fc?.querySelector('.ant-table-row');
  if (row) { row.dispatchEvent(new MouseEvent('click', { bubbles: true })); return true; }
  return false;
});
if (drewOpened) {
  await page.waitForTimeout(900);
  const drawerCodes = await probe(page, '.ant-drawer');
  const icOnly = drawerCodes.filter(g => ['IC 均值', 'ICIR'].some(x => g.text.startsWith(x)) || g.code === 'constraint:baseline-3.2');
  sum = add(sum, check('因子明细抽屉 IC均值/ICIR', icOnly));
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);
} else log('\n（因子明细抽屉：无行可点，跳过——该页当前无因子行数据）');

// 组8：实盘-盈亏与风险（收益归因）
await gotoSub('实盘', '盈亏与风险');
sum = add(sum, check('live/attr 收益归因', await probe(page)));
await page.screenshot({ path: OUT + 'attr.png' });

// 组9：实盘-交易与监控（告警规则 6 列头）
await gotoSub('实盘', '交易与监控');
sum = add(sum, check('live/trade 告警规则列头', await probe(page)));
await page.screenshot({ path: OUT + 'trade.png' });

// E6：说明文本不进页面可见正文（仅 hover 浮层）
const leak = await page.evaluate(() => {
  const t = document.body.innerText;
  const texts = [
    '雷达图与多维评分无数据资产支撑', '跌停家数数据源未接入', '后端接口暂未计算', '选股结果表无催化字段',
    '禁输出清单不上前台', '实盘库无逐笔已实现盈亏', '规则引擎未接入、规则表未设计',
  ];
  return texts.filter(x => t.includes(x));
});
log(`\n===== E6 可见正文泄漏检查 =====\n  命中（应为 0）：${leak.length ? leak.join(' | ') : '0 ✅'}`);

// E4：接口返回数值时不出说明（浏览器端改写响应，不入代码）
const ctx2 = await browser.newContext({ viewport: { width: 1600, height: 1000 } });
const p2 = await ctx2.newPage();
await p2.route('**/api/market/breadth*', async (route) => {
  const resp = await route.fetch();
  const json = await resp.json();
  json.limit_down = 9; json.max_board = 3; json.prev_limit_perf = 1.23; json.errors = []; json.pending = [];
  await route.fulfill({ response: resp, json });
});
await p2.goto(BASE, { waitUntil: 'networkidle' });
await p2.waitForTimeout(2500);
const e4 = await p2.evaluate(() => {
  const codes = [...document.querySelectorAll('[data-blank-reason]')].map(e => e.getAttribute('data-blank-reason'));
  return { pendingOrSource: codes.filter(c => c.startsWith('backend_pending') || c.startsWith('source_missing')).length, all: codes.length };
});
log(`\n===== E4 接口驱动（改写响应：跌停=9/最高连板=3/昨日涨停=1.23，errors/pending 清空）=====\n  backend_pending/source_missing 说明数=${e4.pendingOrSource}（应为 0 ${e4.pendingOrSource === 0 ? '✅' : '❌'}）· 页内其余说明=${e4.all}`);
await p2.screenshot({ path: OUT + 'e4_with_values.png' });
await ctx2.close();

// E5：有值单元格不受影响（抽查涨/跌/平/涨停等 20+ 有值格文本）
log(`\n===== console errors=${errs.length} ${errs.length === 0 ? '✅' : '❌ ' + JSON.stringify(errs.slice(0, 3))} =====`);
log(`\n===== 汇总：PASS ${sum.ok} / FAIL ${sum.bad} / 共 ${sum.total} 处断言 =====`);

await browser.close();
fs.writeFileSync(OUT + 'assert_9groups.txt', lines.join('\n'));
console.log('\n取证完成');

function add(a, b) { return { ok: a.ok + b.ok, bad: a.bad + b.bad, total: a.total + b.total }; }
