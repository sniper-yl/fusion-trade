// DS-DEV-086 · 结构取证：16 子页卡片标题 / 表格列 / 图表实例 逐项导出（:8788）
// 用法：node evidence_struct_086.mjs ../data/dsdev086
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev086';
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const errs = [];
page.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0, 160)); });
page.on('pageerror', e => errs.push(String(e).slice(0, 160)));
await page.goto('http://localhost:8788/', { waitUntil: 'networkidle' });
await page.waitForTimeout(6000);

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
  await page.waitForTimeout(2500);
}

const out = { nav: [], pages: {}, consoleErrors: 0 };
out.nav = await page.evaluate(() => ({
  modules: [...document.querySelectorAll('.side-module')].map(e => e.textContent.trim().replace(/\s+/g, ' ')),
  tabs: [...document.querySelectorAll('.nav-tabs .nav-tab')].map(e => e.textContent.trim()),
}));

for (const [mod, subLabel, key] of PAGES) {
  await gotoSub(mod, subLabel);
  if (key === 'mkt') {
    await page.waitForFunction(() => /涨\s+[\d,]+/.test(document.body.innerText), null, { timeout: 60000 }).catch(() => {});
    await page.waitForTimeout(1000);
  }
  out.pages[key] = await page.evaluate(() => {
    const mc = document.querySelector('.main-view-content') ?? document.body;
    const cards = [...mc.querySelectorAll('.ant-card')].map(c => ({
      title: (c.querySelector('.ant-card-head-title')?.textContent ?? '').trim().replace(/\s+/g, ' '),
      keys: [...c.querySelectorAll('[data-key]')].map(e => e.getAttribute('data-key')),
      tables: [...c.querySelectorAll('.ant-table')].map(t => ({
        cols: [...t.querySelectorAll('thead th')].map(th => (th.textContent ?? '').trim().replace(/\s+/g, ' ')),
        rows: t.querySelectorAll('.ant-table-row').length,
      })),
    }));
    const looseTables = [...mc.querySelectorAll('.ant-table')]
      .filter(t => !t.closest('.ant-card'))
      .map(t => ({ cols: [...t.querySelectorAll('thead th')].map(th => (th.textContent ?? '').trim().replace(/\s+/g, ' ')), rows: t.querySelectorAll('.ant-table-row').length }));
    return { cards, looseTables, allKeys: [...mc.querySelectorAll('[data-key]')].map(e => e.getAttribute('data-key')) };
  });
}
out.consoleErrors = errs.length;
await browser.close();
fs.writeFileSync(outDir + '/structure_live.json', JSON.stringify(out, null, 1));
console.log('结构取证完成 pages=' + Object.keys(out.pages).length + ' consoleErrors=' + errs.length + ' → ' + outDir + '/structure_live.json');
