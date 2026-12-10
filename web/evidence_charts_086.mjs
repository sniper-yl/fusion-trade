// DS-DEV-086 · 图表实例接线复核：每个 data-key 是否有 echarts 实例(canvas) 或空态
import { chromium } from 'playwright';
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
await page.goto('http://localhost:8788/', { waitUntil: 'networkidle' });
await page.waitForTimeout(6000);
const PAGES = [
  ['看板', '市场总览'], ['看板', '连板梯队'], ['看板', '板块与自选'],
  ['选股', '模型批次'], ['选股', '批次对比与因子'],
  ['实盘', '持仓'], ['实盘', '盈亏与风险'], ['实盘', '交易与监控'],
  ['验证', '回测绩效与参数'], ['验证', '信号库'], ['验证', '模拟盘'],
  ['数据', '总览与调度'], ['数据', '质检与新鲜度'],
  ['设置', '数据与质检'], ['设置', '交易与风控'], ['设置', '显示与交互'],
];
const seen = {};
for (const [mod, sub] of PAGES) {
  await page.evaluate((m) => { const x = [...document.querySelectorAll('.side-module')].find(e => e.textContent.includes(m)); x && x.click(); }, mod);
  await page.waitForTimeout(700);
  await page.evaluate((sb) => { const t = [...document.querySelectorAll('.nav-tabs .nav-tab')].find(x => x.textContent.trim() === sb); t && t.click(); }, sub);
  await page.waitForTimeout(2200);
  const found = await page.evaluate(() => {
    const mc = document.querySelector('.main-view-content') ?? document.body;
    return [...mc.querySelectorAll('[data-key]')].map((e) => ({
      key: e.getAttribute('data-key'),
      empty: e.getAttribute('data-empty') === '1',
      canvas: e.querySelectorAll('canvas').length,
      echarts: [...e.querySelectorAll('div')].filter(d => d.getAttribute('_echarts_instance_')).length,
      w: Math.round(e.getBoundingClientRect().width), h: Math.round(e.getBoundingClientRect().height),
    }));
  });
  for (const f of found) seen[f.key] = { ...f, page: sub };
}
await browser.close();
for (const k of Object.keys(seen).sort()) {
  const v = seen[k];
  console.log(`${k} | ${v.page} | ${v.empty ? '空态' : '渲染'} | canvas=${v.canvas} | `);
}
console.log('实例总数=' + Object.keys(seen).length);
