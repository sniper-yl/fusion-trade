// DS-DEV-086 · Playwright 取证：16 子页全量截图（:8788 · v8 原型返工验收）
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev086';
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = []; const log = (s) => { lines.push(s); console.log(s); };
const errs = [];
page.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 160)); });
page.on('pageerror', e => errs.push(String(e).slice(0, 160)));
await page.goto('http://localhost:8788/', { waitUntil: 'networkidle' });
await page.waitForTimeout(6000); // breadth 全表扫描 ~11s：先给足首屏取数时间

// (模块名, 子页签文本, 截图 key)——16 子页与 /api/nav/modules 一致
const PAGES = [
  ['看板', '市场总览', 'mkt'], ['看板', '连板梯队', 'ladder'], ['看板', '板块与自选', 'sec'],
  ['选股', '模型批次', 'top'], ['选股', '批次对比与因子', 'cmp'],
  ['实盘', '持仓', 'pos'], ['实盘', '盈亏与风险', 'attr'], ['实盘', '交易与监控', 'trade'],
  ['验证', '回测绩效与参数', 'perf'], ['验证', '信号库', 'siglib'], ['验证', '模拟盘', 'paper'],
  ['数据', '总览与调度', 'ov'], ['数据', '质检与新鲜度', 'qc'],
  ['设置', '数据与质检', 'dp'], ['设置', '交易与风控', 'tp'], ['设置', '显示与交互', 'ui'],
];

async function gotoSub(mod, sub) {
  await page.evaluate((m) => { const x = [...document.querySelectorAll('.side-module')].find(e => e.textContent.includes(m)); x && x.click(); }, mod);
  await page.waitForTimeout(900);
  await page.evaluate((sb) => { const t = [...document.querySelectorAll('.nav-tabs .nav-tab')].find(x => x.textContent.trim() === sb); t && t.click(); }, sub);
  await page.waitForTimeout(3000);
}

for (const [mod, subLabel, key] of PAGES) {
  await gotoSub(mod, subLabel);
  // 首页（mkt）等待 breadth 到位（全表扫描 ~23s；DashboardView 挂载后状态跨子页保持）
  if (key === 'mkt') {
    await page.waitForFunction(() => /涨\s+[\d,]+/.test(document.body.innerText), null, { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(1000);
  }
  const info = await page.evaluate(() => {
    const mc = document.querySelector('.main-view-content') ?? document.body;
    const t = mc.innerText ?? '';
    return {
      cards: [...mc.querySelectorAll('.ant-card-head-title')].length,
      tables: mc.querySelectorAll('.ant-table').length,
      charts: mc.querySelectorAll('div[_echarts_instance_], canvas').length,
      rows: mc.querySelectorAll('.ant-table-row').length,
      snippet: t.replace(/\s+/g, ' ').slice(0, 120),
    };
  });
  await page.screenshot({ path: `${outDir}/${key}.png`, fullPage: false });
  log(`${key} (${mod}/${subLabel}): 卡头=${info.cards} 表=${info.tables} 图=${info.charts} 行=${info.rows} | ${info.snippet}`);
}

log('');
log('console errors=' + errs.length + (errs.length === 0 ? ' ✅' : ' ❌ ' + JSON.stringify(errs.slice(0, 3))));
await browser.close();
fs.writeFileSync(outDir + '/evidence_log.txt', lines.join('\n'));
console.log('\n取证完成 → ' + outDir);