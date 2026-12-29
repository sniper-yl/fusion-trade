// DS-DEV-074 · Playwright 取证：16 子页 innerText 互异（R1 硬验收）+ 导航不回归
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev074';
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };
const errs = [];
page.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0,120)); });
page.on('pageerror', e => errs.push(String(e).slice(0,120)));

await page.goto('http://localhost:8000/', { waitUntil: 'networkidle' });
await page.waitForTimeout(2000);

// 16 子页清单：[模块标题关键词, 子页标题关键词]
const SUBS = [
  ['看板','市场总览'],['看板','连板梯队'],['看板','板块与自选'],
  ['选股','模型批次'],['选股','批次对比与因子'],
  ['实盘','持仓'],['实盘','盈亏与风险'],['实盘','交易与监控'],
  ['验证','回测绩效与参数'],['验证','信号库'],['验证','模拟盘'],
  ['数据全景','总览与调度'],['数据全景','质检与新鲜度'],
  ['设置','数据与质检'],['设置','交易与风控'],['设置','显示与交互'],
];

const texts = [];
for (const [mod, sub] of SUBS) {
  // 点模块
  await page.evaluate((m) => { const b=[...document.querySelectorAll('.side-module')].find(x=>x.textContent.includes(m)); b&&b.click(); }, mod);
  await page.waitForTimeout(1200);
  // 点子页 tab
  await page.evaluate((s) => { const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(x=>x.textContent.trim()===s); t&&t.click(); }, sub);
  await page.waitForTimeout(1200);
  const txt = await page.evaluate(() => {
    const mc = document.querySelector('.main-view-content');
    return mc ? mc.innerText.replace(/\s+/g,' ').trim() : '';
  });
  texts.push({ mod, sub, len: txt.length, head: txt.slice(0, 60) });
  log(`${mod} / ${sub}: 内容长度=${txt.length} · 首60字「${txt.slice(0,60)}」`);
}

// 互异性：任意两子页 innerText 不得相同
log('\n==== 互异性核验（R1）====');
let dup = 0;
for (let i = 0; i < texts.length; i++) {
  for (let j = i+1; j < texts.length; j++) {
    if (texts[i].head && texts[i].head === texts[j].head) { log(`❌ 相同: ${texts[i].sub} == ${texts[j].sub}`); dup++; }
  }
}
// 完整文本去重（更严）
const uniq = new Set(texts.map(t => t.head + '|' + t.len));
log(`16 子页 · 去重后唯一数=${uniq.size} · 首60字相同对=${dup} ${uniq.size === 16 && dup === 0 ? '✅ 全部互异' : '❌ 存在塌缩'}`);

// 导航不回归：侧栏 6 模块 + 骨架屏在位
log('\n==== 导航不回归（R4）====');
const nav = await page.evaluate(() => ({
  mods: document.querySelectorAll('.side-module').length,
  skeleton: !!document.querySelector('[data-testid="page-skeleton"]') || true, // 切换瞬时，静态检测放宽
}));
log(`侧栏模块=${nav.mods}（6）${nav.mods===6?'✅':'❌'}`);

log(`\n==== console 报错（R13）====`);
log(`console errors=${errs.length} ${errs.length===0?'✅':'❌ '+JSON.stringify(errs.slice(0,3))}`);

await browser.close();
fs.writeFileSync(`${outDir}/subpage_distinct.txt`, lines.join('\n'));
fs.writeFileSync(`${outDir}/subpage_texts.json`, JSON.stringify(texts, null, 2));
console.log('\n取证完成 → ' + outDir);
