// DS-DEV-076 · Playwright 取证：16 子页逐页截图 + 图表渲染命中核验
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev076';
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = []; const log = (s) => { lines.push(s); console.log(s); };
const errs = [];
page.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0,120)); });
page.on('pageerror', e => errs.push(String(e).slice(0,120)));
await page.goto('http://localhost:8000/', { waitUntil: 'networkidle' });
await page.waitForTimeout(2000);
const SUBS = [
  ['看板','市场总览','mkt'],['看板','连板梯队','ladder'],['看板','板块与自选','sec'],
  ['选股','模型批次','top'],['选股','批次对比与因子','cmp'],
  ['实盘','持仓','pos'],['实盘','盈亏与风险','attr'],['实盘','交易与监控','trade'],
  ['验证','回测绩效与参数','perf'],['验证','信号库','siglib'],['验证','模拟盘','paper'],
  ['数据全景','总览与调度','ov'],['数据全景','质检与新鲜度','qc'],
  ['设置','数据与质检','dp'],['设置','交易与风控','tp'],['设置','显示与交互','ui'],
];
for (const [mod, sub, file] of SUBS) {
  await page.evaluate((m) => { const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.includes(m)); x&&x.click(); }, mod);
  await page.waitForTimeout(900);
  await page.evaluate((sb) => { const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(x=>x.textContent.trim()===sb); t&&t.click(); }, sub);
  await page.waitForTimeout(1400);
  const r = await page.evaluate(() => {
    const mc = document.querySelector('.main-view-content');
    return {
      canvases: mc ? mc.querySelectorAll('canvas').length : 0,
      cards: mc ? mc.querySelectorAll('.ant-card').length : 0,
      empties: mc ? mc.querySelectorAll('.ant-empty').length : 0,
      len: (mc?.innerText ?? '').length,
    };
  });
  log(`${mod}/${sub} [${file}]: 卡片=${r.cards} canvas图=${r.canvases} 空态=${r.empties} 文本长=${r.len}`);
  await page.screenshot({ path: `${outDir}/${file}.png` });
}
log(`\nconsole errors=${errs.length} ${errs.length===0?'✅':'❌ '+JSON.stringify(errs.slice(0,3))}`);
await browser.close();
fs.writeFileSync(`${outDir}/subpage_audit.txt`, lines.join('\n'));
console.log('\n取证完成 → ' + outDir);
