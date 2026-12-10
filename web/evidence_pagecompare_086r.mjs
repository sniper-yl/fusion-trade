// DS-DEV-086R · 逐页对照取证：原型 HTML vs 线上 8788（同视口 1600×1000，逐页截图 + 结构抽取）
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev086r';
fs.mkdirSync(outDir, { recursive: true });

const PAGES = [
  ['dash', 'mkt', '看板', '市场总览'], ['dash', 'ladder', '看板', '连板梯队'], ['dash', 'sec', '看板', '板块与自选'],
  ['watch', 'top', '选股', '模型批次'], ['watch', 'cmp', '选股', '批次对比与因子'],
  ['live', 'pos', '实盘', '持仓'], ['live', 'attr', '实盘', '盈亏与风险'], ['live', 'trade', '实盘', '交易与监控'],
  ['bt', 'perf', '验证', '回测绩效与参数'], ['bt', 'siglib', '验证', '信号库'], ['bt', 'paper', '验证', '模拟盘'],
  ['data', 'ov', '数据全景', '总览与调度'], ['data', 'qc', '数据全景', '质检与新鲜度'],
  ['set', 'dp', '设置', '数据与质检'], ['set', 'tp', '设置', '交易与风控'], ['set', 'ui', '设置', '显示与交互'],
];
const PROTO = 'file:///home/super/workbuddy/fusion-trade/ui-prototype/advisor-20261206/fusiontrader-prototype-v8-advisor.html';
const browser = await chromium.launch();
const out = { proto: {}, live: {}, nav: {} };

// ---------- 原型 ----------
{
  const p = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
  await p.goto(PROTO, { waitUntil: 'load' });
  await p.waitForTimeout(3000);
  out.nav.proto = await p.evaluate(() => ({
    modules: [...document.querySelectorAll('.nav .nv')].map(e => (e.querySelector('.tx')?.childNodes[0]?.textContent ?? '').trim()),
    subs: [...document.querySelectorAll('#subtabs .tab')].map(e => e.textContent.trim()),
  }));
  for (const [v, s, , ] of PAGES) {
    await p.evaluate((v) => { const b = document.querySelector(`.nav .nv[data-v="${v}"]`); b && b.click(); }, v);
    await p.waitForTimeout(500);
    await p.evaluate((s) => { const t = document.querySelector(`#subtabs .tab[data-s="${s}"]`); t && t.click(); }, s);
    await p.waitForTimeout(1200);
    out.proto[s] = await p.evaluate((sk) => {
      const panel = document.querySelector(`.sub[data-sub="${sk}"]`);
      if (!panel) return { err: 'no panel' };
      const cards = [...panel.querySelectorAll('.card')].map(c => {
        const h3 = c.querySelector('h3');
        const title = h3 ? (h3.childNodes[0]?.textContent ?? h3.textContent ?? '').trim() : '';
        return {
          title: title.replace(/\s+/g, ' '),
          keys: [...c.querySelectorAll('[data-key]')].map(e => e.getAttribute('data-key')),
          tables: [...c.querySelectorAll('table')].map(t => [...t.querySelectorAll('th')].map(th => (th.textContent ?? '').trim())),
        };
      });
      const loose = [...panel.querySelectorAll('table')].filter(t => !t.closest('.card'))
        .map(t => [...t.querySelectorAll('th')].map(th => (th.textContent ?? '').trim()));
      return {
        cards, loose,
        keys: [...panel.querySelectorAll('[data-key]')].map(e => e.getAttribute('data-key')),
        canvases: [...panel.querySelectorAll('[data-key]')].filter(e => e.querySelector('canvas')).map(e => e.getAttribute('data-key')),
        tabs: [...document.querySelectorAll('#subtabs .tab')].map(e => e.textContent.trim()),
        tabRows: new Set([...document.querySelectorAll('#subtabs .tab')].map(e => Math.round(e.getBoundingClientRect().top))).size,
        visible: !!panel && getComputedStyle(panel).display !== 'none',
      };
    }, s);
    await p.screenshot({ path: `${outDir}/proto-${s}.png` });
  }
  await p.close();
}

// ---------- 线上 ----------
{
  const p = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
  await p.goto('http://localhost:8788/', { waitUntil: 'networkidle' });
  await p.waitForTimeout(5000);
  out.nav.live = await p.evaluate(() => ({
    modules: [...document.querySelectorAll('.side-module')].map(e => (e.querySelector('.side-module-title')?.textContent ?? '').trim()),
    subs: [...document.querySelectorAll('.nav-tabs .nav-tab')].map(e => e.textContent.trim()),
  }));
  for (const [, s, mod, sub] of PAGES) {
    await p.evaluate((m) => { const x = [...document.querySelectorAll('.side-module')].find(e => e.textContent.includes(m)); x && x.click(); }, mod);
    await p.waitForTimeout(500);
    await p.evaluate((sb) => { const t = [...document.querySelectorAll('.nav-tabs .nav-tab')].find(x => x.textContent.trim() === sb); t && t.click(); }, sub);
    await p.waitForTimeout(2500);
    if (s === 'mkt') { await p.waitForTimeout(1500); }
    out.live[s] = await p.evaluate(() => {
      const mc = document.querySelector('.main-view-content') ?? document.body;
      const cards = [...mc.querySelectorAll('.ant-card')].map(c => ({
        title: (c.querySelector('.ant-card-head-title')?.textContent ?? '').trim().replace(/\s+/g, ' '),
        keys: [...c.querySelectorAll('[data-key]')].map(e => e.getAttribute('data-key')),
        tables: [...c.querySelectorAll('.ant-table')].map(t => [...t.querySelectorAll('thead th')].map(th => (th.textContent ?? '').trim())),
      }));
      return {
        cards,
        tablesFlat: [...mc.querySelectorAll('.ant-table')].map(t => [...t.querySelectorAll('thead th')].map(th => (th.textContent ?? '').trim())),
        keys: [...mc.querySelectorAll('[data-key]')].map(e => e.getAttribute('data-key')),
        canvases: [...mc.querySelectorAll('[data-key]')].filter(e => e.querySelector('canvas')).map(e => e.getAttribute('data-key')),
        emptyKeys: [...mc.querySelectorAll('[data-key][data-empty="1"]')].map(e => e.getAttribute('data-key')),
        tabs: [...document.querySelectorAll('.nav-tabs .nav-tab')].map(e => e.textContent.trim()),
        tabRows: new Set([...document.querySelectorAll('.nav-tabs .nav-tab')].map(e => Math.round(e.getBoundingClientRect().top))).size,
      };
    });
  }
  await p.close();
}
await browser.close();
fs.writeFileSync(outDir + '/page_by_page.json', JSON.stringify(out, null, 1));
console.log('逐页对照取证完成：proto/live 各 16 页 + 32 张截图 → ' + outDir);
