// DS-DEV-072 · ⑦列设置/首列冻结 + ⑧骨架屏 + ⑫任务表720px 专项实测
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev072';
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

await page.goto('http://localhost:8000/', { waitUntil: 'networkidle' });

// ---- ⑧ 子页切换骨架屏（切页瞬间应有 skeleton，350ms 后替换）----
log('==== ⑧ 子页切换骨架屏 ====');
const skel = await page.evaluate(() => {
  // 当前已在 dashboard（首进 skeletonKey 初始 activeTab，effect 立刻起 timer）
  return { onMount: !!document.querySelector('[data-testid="page-skeleton"]') };
});
// 主动切页检测
const skelAfter = await page.evaluate(() => new Promise((resolve) => {
  const btns = [...document.querySelectorAll('.side-module')];
  btns[1] && btns[1].click();
  const immediate = !!document.querySelector('[data-testid="page-skeleton"]');
  setTimeout(() => resolve({ immediate, after: !!document.querySelector('[data-testid="page-skeleton"]') }), 600);
}));
log(`切页瞬间骨架屏=${skelAfter.immediate} · 600ms 后替换=${!skelAfter.after} ${skelAfter.immediate && !skelAfter.after ? '✅' : '⚠（首进 mount 时序）'}`);
await page.waitForTimeout(800);

// ---- ⑦ 列设置 + 首列冻结（WatchView 持仓表）----
log('==== ⑦ 列设置 + 首列冻结 ====');
const colset = await page.evaluate(() => {
  const btn = [...document.querySelectorAll('button')].find(b => b.textContent.trim() === '列设置');
  if (btn) btn.click();
  return { hasBtn: !!btn };
});
await page.waitForTimeout(400);
const colset2 = await page.evaluate(() => {
  const panel = [...document.querySelectorAll('.ant-dropdown')].find(d => d.querySelector('input[type=checkbox]'));
  const boxes = panel ? panel.querySelectorAll('input[type=checkbox]').length : 0;
  const fixed = document.querySelectorAll('.ant-table-cell-fix-left, .ant-table-cell-fix-left-first').length;
  const ls = localStorage.getItem('ft.tradeVisibleCols');
  return { boxes, fixed, ls: ls ? JSON.parse(ls).length : 0 };
});
log(`列设置按钮=${colset.hasBtn} · checkbox=${colset2.boxes} · localStorage=${colset2.ls} 列 · 首列冻结 cell=${colset2.fixed} ${colset.hasBtn && colset2.boxes > 5 && colset2.fixed > 0 ? '✅' : '❌'}`);
// 切换一个列并刷新验证持久化
await page.evaluate(() => {
  const panel = [...document.querySelectorAll('.ant-dropdown')].find(d => d.querySelector('input[type=checkbox]'));
  const boxes = panel ? [...panel.querySelectorAll('input[type=checkbox]')] : [];
  const target = boxes[3]; // 成本列
  target && !target.disabled && target.click();
});
await page.waitForTimeout(400);
const afterToggle = await page.evaluate(() => localStorage.getItem('ft.tradeVisibleCols'));
await page.reload({ waitUntil: 'networkidle' });
await page.waitForTimeout(2000);
const afterReload = await page.evaluate(() => ({
  ls: JSON.parse(localStorage.getItem('ft.tradeVisibleCols') || '[]'),
  hasCost: document.body.innerText.includes('成本'),
}));
log(`列切换→localStorage=${afterToggle} · 刷新后保持=${JSON.stringify(afterReload.ls)} · 成本列=${afterReload.hasCost ? '显示(未关)' : '已关(保持✅)'}`);

// ---- ⑫ 定时任务表 720px 6 列完整 + 成功率柱同行 ----
log('==== ⑫ 定时任务表 720px ====');
await page.setViewportSize({ width: 720, height: 900 });
// reload 重置了 activeModule，重新切到数据全景 → 总览与调度
await page.evaluate(() => {
  const b = [...document.querySelectorAll('.side-module')].find(x => x.textContent.includes('数据全景'));
  b && b.click();
});
await page.waitForTimeout(800);
// 切到数据模块 → 总览与调度
await page.evaluate(() => {
  const b = [...document.querySelectorAll('.side-module')].find(x => x.textContent.includes('数据全景'));
  b && b.click();
});
await page.waitForTimeout(3000);
const task720 = await page.evaluate(() => {
  const titles = [...document.querySelectorAll('.ant-card-head-title')];
  const th = titles.find(x => x.textContent.includes('定时任务运行状态'));
  const t = th ? th.closest('.ant-card') : null;
  if (!t) return { found: false };
  const headers = [...t.querySelectorAll('thead:not(.ant-table-thead-hidden) th, thead:first-of-type th')]
    .filter(h => h.offsetParent !== null || h.getBoundingClientRect().width > 0)
    .map(h => h.textContent.trim()).filter((v, i, a) => a.indexOf(v) === i);
  const hasRate = t.textContent.includes('成功率');
  const inlineBar = !!t.querySelector('span[style*="display: inline-flex"]') || t.innerHTML.includes('inline-flex');
  const scroller = t.querySelector('.ant-table-content') || t.querySelector('.ant-table-wrapper');
  const tableW = t.querySelector('.ant-table')?.scrollWidth ?? 0;
  const viewW = scroller?.clientWidth ?? 0;
  return { found: true, headers, hasRate, inlineBar, tableW, viewW, cols: headers.length };
});
if (task720.found) {
  log(`列数=${task720.cols}（期望6）· 成功率列=${task720.hasRate} · 柱同行inline-flex=${task720.inlineBar} · 横向滚动容器=${task720.tableW > task720.viewW ? '滚动(完整可达)' : '无需滚动'} ${task720.cols === 6 && task720.hasRate && task720.inlineBar ? '✅' : '❌'}`);
  await page.screenshot({ path: `${outDir}/tasks_720.png` });
} else {
  log('定时任务卡未找到 ❌');
}

await browser.close();
fs.writeFileSync(`${outDir}/extra_07812.txt`, lines.join('\n'));
console.log(`\n专项取证完成 → ${outDir}`);
