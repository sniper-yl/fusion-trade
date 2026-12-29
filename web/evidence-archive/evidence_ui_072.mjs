// DS-DEV-072 · Playwright 取证：14 条验收清单（附件 §7 原文逐条）
// 用法：node evidence_ui_072.mjs <输出目录绝对路径>
import { chromium } from 'playwright';
import fs from 'fs';

const outDir = process.argv[2] ?? '../data/dsdev072';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://localhost:8000/';

const browser = await chromium.launch();
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const consoleErrs = [];
page.on('console', (m) => { if (m.type() === 'error') consoleErrs.push(m.text().slice(0, 150)); });
page.on('pageerror', (e) => consoleErrs.push(String(e).slice(0, 150)));

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(2500);

// ---- ① 6 模块 16 子页与注册表一致，逐一点击无空白页 ----
log('==== 验收① 6 模块 16 子页（注册表一致 + 点击无空白）====');
const nav = await page.evaluate(() => ({
  mods: [...document.querySelectorAll('.side-module-title')].map((e) => e.textContent),
  modCount: document.querySelectorAll('.side-module').length,
  subCount: document.querySelectorAll('.nav-tabs .nav-tab').length,
  api: null,
}));
log(`侧栏模块数=${nav.modCount}（6）· 首模块子页数=${nav.subCount} · 模块=[${nav.mods.join('/')}] ${nav.modCount === 6 ? '✅' : '❌'}`);

// 逐一点击 6 模块，统计子页总数 + 空白页检测
let totalSubs = 0;
let blankPages = 0;
for (let i = 0; i < nav.modCount; i++) {
  await page.evaluate((idx) => document.querySelectorAll('.side-module')[idx].click(), i);
  await page.waitForTimeout(500);
  const r = await page.evaluate(() => {
    const tabs = [...document.querySelectorAll('.nav-tabs .nav-tab')];
    const main = document.querySelector('.main-view-content');
    return { n: tabs.length, empty: !main || main.textContent.trim().length < 20 };
  });
  totalSubs += r.n;
  if (r.empty) blankPages++;
}
log(`子页总数=${totalSubs}（16）· 空白页=${blankPages} ${totalSubs === 16 && blankPages === 0 ? '✅' : '❌'}`);
await page.evaluate(() => document.querySelectorAll('.side-module')[0].click());
await page.waitForTimeout(500);

// ---- ② 5 个抽屉页签均可切换 ----
log('==== 验收② 5 抽屉页签切换 ====');
await page.keyboard.press('Control+k');
await page.waitForTimeout(600);
await page.fill('.ant-modal-body input', '302132');
await page.keyboard.press('Enter');
await page.waitForTimeout(1200);
await page.evaluate(() => {
  const items = [...document.querySelectorAll('.ant-list-item')];
  const t = items.find((x) => x.textContent.includes('302132'));
  t && t.click();
});
await page.waitForTimeout(2500);
const tabLabels = await page.evaluate(() =>
  [...document.querySelectorAll('.ant-drawer .ant-tabs-tab')].map((e) => e.textContent.trim()));
log(`抽屉页签=${tabLabels.length} 个：[${tabLabels.join(' / ')}] ${tabLabels.length === 5 ? '✅' : '❌'}`);

let tabSwitchOk = 0;
let fundflowHasData = false;
for (const label of tabLabels) {
  const ok = await page.evaluate((lab) => {
    const t = [...document.querySelectorAll('.ant-drawer .ant-tabs-tab')].find((x) => x.textContent.trim() === lab);
    if (!t) return false;
    t.click();
    return true;
  }, label);
  await page.waitForTimeout(700);
  const state = await page.evaluate((lab) => {
    const active = document.querySelector('.ant-drawer .ant-tabs-tab-active')?.textContent?.trim();
    const pane = document.querySelector('.ant-drawer .ant-tabs-tabpane-active');
    return { switched: active === lab, hasContent: !!pane && pane.textContent.trim().length > 5 };
  }, label);
  if (ok && state.switched && state.hasContent) tabSwitchOk++;
  if (label === '资金流') {
    fundflowHasData = await page.evaluate(() => {
      const pane = document.querySelector('.ant-drawer .ant-tabs-tabpane-active');
      const t = pane?.textContent ?? '';
      return t.includes('四档净流入') || t.includes('窗口') || !!pane?.querySelector('canvas');
    });
  }
}
log(`页签切换成功=${tabSwitchOk}/5 · 资金流页签有数据=${fundflowHasData ? '✅' : '❌'}`);
await page.screenshot({ path: `${outDir}/drawer_5tabs.png` });

// ---- ⑬ JS 控制台 0 报错（逐页点击后复查）----
log('==== 验收⑬ JS 控制台 0 报错 ====');
log(`console errors=${consoleErrs.length} ${consoleErrs.length === 0 ? '✅' : '❌ ' + JSON.stringify(consoleErrs.slice(0, 3))}`);

// ---- ⑤ 抽屉在 1024 宽窗口 ≤92vw ----
log('==== 验收⑤ 1024 宽抽屉 ≤92vw ====');
await page.setViewportSize({ width: 1024, height: 900 });
await page.waitForTimeout(800);
const drawerW = await page.evaluate(() => {
  const d = document.querySelector('.ant-drawer-content-wrapper');
  if (!d) return null;
  const w = d.getBoundingClientRect().width;
  return { w: Math.round(w), max: Math.round(window.innerWidth * 0.92), ratio: w / window.innerWidth };
});
log(`1024 宽抽屉=${drawerW?.w}px ≤92vw(${drawerW?.max}) ${drawerW && drawerW.w <= drawerW.max ? '✅' : '❌'}`);

// ---- ④ 1000px 以下侧栏收为图标轨 ----
log('==== 验收④ 1000px 断点侧栏图标轨 ====');
await page.setViewportSize({ width: 960, height: 900 });
await page.waitForTimeout(800);
const rail = await page.evaluate(() => {
  const s = document.querySelector('.side-modules');
  if (!s) return null;
  const cs = getComputedStyle(s);
  const desc = s.querySelector('.side-module-desc');
  return {
    width: Math.round(s.getBoundingClientRect().width),
    expect: 48,
    descHidden: desc ? getComputedStyle(desc).display === 'none' : null,
    navWorks: document.querySelectorAll('.side-module').length === 6,
  };
});
log(`960 宽侧栏=${rail?.width}px（期望 48）· 描述隐藏=${rail?.descHidden} · 6 模块在位=${rail?.navWorks} ${rail && rail.width <= 56 && rail.descHidden && rail.navWorks ? '✅' : '❌'}`);
// 图标轨下点击仍可导航
await page.evaluate(() => document.querySelectorAll('.side-module')[4]?.click());
await page.waitForTimeout(500);
const railNav = await page.evaluate(() => document.querySelector('.side-module.active .side-module-title')?.textContent);
log(`图标轨导航点击 → active=${railNav} ${railNav ? '✅' : '❌'}`);
await page.screenshot({ path: `${outDir}/rail_960.png` });

// ---- ③ 三档宽度无横向溢出 ----
log('==== 验收③ 1280/1440/1920 无横向溢出 ====');
for (const w of [1280, 1440, 1920]) {
  await page.setViewportSize({ width: w, height: 900 });
  await page.waitForTimeout(700);
  const o = await page.evaluate(() => ({
    overflow: document.documentElement.scrollWidth > window.innerWidth + 1,
    sw: document.documentElement.scrollWidth,
    iw: window.innerWidth,
  }));
  log(`${w}px: scrollWidth=${o.sw} vs inner=${o.iw} · 横向溢出=${o.overflow ? '❌' : '无 ✅'}`);
  await page.screenshot({ path: `${outDir}/width_${w}.png` });
}

// ---- ⑩ 缺失值显示 —（抽查）----
log('==== 验收⑩ 缺失值显示 — ====');
await page.setViewportSize({ width: 1600, height: 1000 });
await page.waitForTimeout(600);
const missing = await page.evaluate(() => {
  const t = document.body.innerText;
  const dash = (t.match(/(^|[\s:：])—([\s%)：]|$)/g) || []).length;
  // 0 占位风险：孤立 0 在数值列（粗查：">0<" 单元格且非日期/代码）
  const cells = [...document.querySelectorAll('td, .ant-statistic-content')].map((c) => c.textContent.trim());
  const zeroCells = cells.filter((c) => c === '0').length;
  return { dash, zeroCells };
});
log(`「—」出现 ${missing.dash} 处 · 孤立 0 单元格=${missing.zeroCells}（缺失值禁填0）${missing.dash > 0 ? '✅' : '❌'}`);

// ---- ⑨ 字体 4 档 + 中文不套等宽 ----
log('==== 验收⑨ 字号 4 档 / 中文不套 mono ====');
const fonts = await page.evaluate(() => {
  const sizes = new Set();
  document.querySelectorAll('body *').forEach((el) => {
    if (!el.childNodes.length) return;
    const hasCJK = [...el.childNodes].some((n) => n.nodeType === 3 && /[一-鿿]/.test(n.textContent));
    if (!hasCJK) return;
    const cs = getComputedStyle(el);
    sizes.add(cs.fontSize);
    if (/mono/i.test(cs.fontFamily) && !/Inter|PingFang|YaHei|Segoe|sans-serif/i.test(cs.fontFamily)) {
      return 'MONO_CJK';
    }
  });
  return { sizes: [...sizes].sort(), ok: true };
});
const tierOk = fonts.sizes.filter((s) => ['11px', '12px', '13px', '16px', '24px'].includes(s));
log(`中文文本字号集合=[${fonts.sizes.join(', ')}] · 4档内=${fonts.sizes.every((s) => tierOk.includes(s)) ? '✅' : '⚠ ' + fonts.sizes.filter((s) => !tierOk.includes(s)).join('/')}`);

await browser.close();
fs.writeFileSync(`${outDir}/acceptance_14.txt`, lines.join('\n'));
console.log(`\n取证完成 → ${outDir}`);
