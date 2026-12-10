// DS-DEV-086 返工 · 二级菜单布局实测（多视口）
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev086r';
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch();
const WIDTHS = [1920, 1600, 1440, 1366, 1280, 1024];
const PAGES = [
  ['看板', '市场总览'], ['看板', '连板梯队'], ['看板', '板块与自选'],
  ['选股', '模型批次'], ['选股', '批次对比与因子'],
  ['实盘', '持仓'], ['实盘', '盈亏与风险'], ['实盘', '交易与监控'],
  ['验证', '回测绩效与参数'], ['验证', '信号库'], ['验证', '模拟盘'],
  ['数据', '总览与调度'], ['数据', '质检与新鲜度'],
  ['设置', '数据与质检'], ['设置', '交易与风控'], ['设置', '显示与交互'],
];
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

for (const w of WIDTHS) {
  const page = await browser.newPage({ viewport: { width: w, height: 1000 } });
  await page.goto('http://localhost:8788/', { waitUntil: 'networkidle' });
  await page.waitForTimeout(3500);
  for (const [mod, sub] of PAGES) {
    await page.evaluate((m) => { const x = [...document.querySelectorAll('.side-module')].find(e => e.textContent.includes(m)); x && x.click(); }, mod);
    await page.waitForTimeout(500);
    await page.evaluate((sb) => { const t = [...document.querySelectorAll('.nav-tabs .nav-tab')].find(x => x.textContent.trim() === sb); t && t.click(); }, sub);
    await page.waitForTimeout(900);
    const r = await page.evaluate(() => {
      const bar = document.querySelector('.nav-tabs');
      if (!bar) return { err: 'no .nav-tabs' };
      const tabs = [...bar.querySelectorAll('.nav-tab')];
      const tops = tabs.map(t => Math.round(t.getBoundingClientRect().top));
      const lefts = tabs.map(t => Math.round(t.getBoundingClientRect().left));
      const multiline = tabs.filter(t => {
        const s = t.querySelector('span') ?? t;
        const cs = getComputedStyle(s);
        const lh = parseFloat(cs.lineHeight) || 20;
        return s.getBoundingClientRect().height > lh * 1.5;
      }).map(t => t.textContent.trim());
      return {
        barH: Math.round(bar.getBoundingClientRect().height),
        tabH: tabs.map(t => Math.round(t.getBoundingClientRect().height)),
        rowTops: [...new Set(tops)],
        overlaps: tops.filter((t, i) => i > 0 && Math.abs(t - tops[0]) > 1).length,
        multiline,
        barOverflow: bar.scrollWidth > bar.clientWidth + 1,
        centerOverflow: (() => { const c = document.querySelector('.top-bar-center'); return c ? c.scrollWidth > c.clientWidth + 1 : false; })(),
        lastRight: lefts.length ? Math.round(tabs[tabs.length - 1].getBoundingClientRect().right) : 0,
        searchLeft: Math.round((document.querySelector('.top-bar-right')?.getBoundingClientRect().left ?? 0)),
      };
    });
    log(`${w} ${sub}: barH=${r.barH} tabH=${JSON.stringify(r.tabH)} rows=${JSON.stringify(r.rowTops)} multiline=${JSON.stringify(r.multiline)} barOverflow=${r.barOverflow} centerOverflow=${r.centerOverflow} tabsRight=${r.lastRight} rightLeft=${r.searchLeft}`);
  }
  await page.close();
}
await browser.close();
fs.writeFileSync(outDir + '/nav_layout.log', lines.join('\n'));
console.log('→ ' + outDir + '/nav_layout.log');
