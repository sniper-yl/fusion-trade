// DS-DEV-086R 返工实测：二级菜单布局（多视口 16 页）+ 漏斗/热力图着色配置
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev086r';
fs.mkdirSync(outDir, { recursive: true });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };
const browser = await chromium.launch();

const PAGES = [
  ['看板', '市场总览', 'mkt'], ['看板', '连板梯队', 'ladder'], ['看板', '板块与自选', 'sec'],
  ['选股', '模型批次', 'top'], ['选股', '批次对比与因子', 'cmp'],
  ['实盘', '持仓', 'pos'], ['实盘', '盈亏与风险', 'attr'], ['实盘', '交易与监控', 'trade'],
  ['验证', '回测绩效与参数', 'perf'], ['验证', '信号库', 'siglib'], ['验证', '模拟盘', 'paper'],
  ['数据', '总览与调度', 'ov'], ['数据', '质检与新鲜度', 'qc'],
  ['设置', '数据与质检', 'dp'], ['设置', '交易与风控', 'tp'], ['设置', '显示与交互', 'ui'],
];
const WIDTHS = [1920, 1600, 1440, 1366, 1280];

async function gotoSub(page, mod, sub) {
  await page.evaluate((m) => { const x = [...document.querySelectorAll('.side-module')].find(e => e.textContent.includes(m)); x && x.click(); }, mod);
  await page.waitForTimeout(500);
  await page.evaluate((sb) => { const t = [...document.querySelectorAll('.nav-tabs .nav-tab')].find(x => x.textContent.trim() === sb); t && t.click(); }, sub);
  await page.waitForTimeout(1200);
}

const navCheck = async (page) => page.evaluate(() => {
  const bar = document.querySelector('.nav-tabs');
  if (!bar) return { err: 'no .nav-tabs' };
  const tabs = [...bar.querySelectorAll('.nav-tab')];
  const rects = tabs.map(t => t.getBoundingClientRect());
  const tops = [...new Set(rects.map(r => Math.round(r.top)))];
  // 文字是否竖排：单行文字高度应 ≈ 标签高度，且宽度 > 高度
  const bad = tabs.filter((t, i) => rects[i].height > 34 || rects[i].width < 24).map(t => t.textContent.trim());
  const cs = getComputedStyle(bar);
  return {
    barH: Math.round(bar.getBoundingClientRect().height),
    tabH: rects.map(r => Math.round(r.height)),
    tabW: rects.map(r => Math.round(r.width)),
    rows: tops.length,
    bad,
    wrap: cs.flexWrap,
    nowrap: getComputedStyle(tabs[0]).whiteSpace,
    clipped: bar.scrollWidth > bar.clientWidth + 1,
  };
});

// ---------- A. 多视口导航 ----------
for (const w of WIDTHS) {
  const page = await browser.newPage({ viewport: { width: w, height: 1000 } });
  await page.goto('http://localhost:8788/', { waitUntil: 'networkidle' });
  await page.waitForTimeout(3500);
  let worst = { rows: 0, bad: [] };
  for (const [mod, sub] of PAGES) {
    await gotoSub(page, mod, sub);
    const r = await navCheck(page);
    if (r.err) { log(`${w} ${sub}: ${r.err}`); continue; }
    const ok = r.rows === 1 && r.bad.length === 0 && !r.clipped;
    log(`${w} ${sub}: ${ok ? 'OK' : 'BAD'} rows=${r.rows} barH=${r.barH} tabH=${JSON.stringify(r.tabH)} tabW=${JSON.stringify(r.tabW)} wrap=${r.wrap} whiteSpace=${r.nowrap} clipped=${r.clipped} bad=${JSON.stringify(r.bad)}`);
    if (!ok) worst = r;
  }
  if (w === 1440) {
    await page.screenshot({ path: `${outDir}/nav-1440.png`, clip: { x: 0, y: 0, width: 1440, height: 80 } });
  }
  if (w === 1280) {
    await page.screenshot({ path: `${outDir}/nav-1280.png`, clip: { x: 0, y: 0, width: 1280, height: 80 } });
  }
  await page.close();
}

// ---------- B. 着色配置（1600） ----------
{
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
  await page.goto('http://localhost:8788/', { waitUntil: 'networkidle' });
  await page.waitForTimeout(5000);
  await gotoSub(page, '实盘', '交易与监控');
  await page.waitForTimeout(1500);
  const funnel = await page.evaluate(() => {
    const el = document.querySelector('[data-key="live:trade:funnelbox"]');
    if (!el) return { err: 'no funnel container' };
    const cvs = el.querySelector('canvas');
    if (!cvs) return { err: 'no canvas', empty: el.getAttribute('data-empty') };
    // 画布取色：统计漏斗区域出现的主要色块（ECharts 渲染结果，非配置推断）
    const ctx = cvs.getContext('2d');
    const img = ctx.getImageData(0, 0, cvs.width, cvs.height).data;
    const counts = new Map();
    for (let i = 0; i < img.length; i += 4) {
      if (img[i + 3] < 200) continue;
      const hex = '#' + [img[i], img[i + 1], img[i + 2]].map(v => v.toString(16).padStart(2, '0')).join('');
      counts.set(hex, (counts.get(hex) ?? 0) + 1);
    }
    const top = [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 6);
    return { canvas: [cvs.width, cvs.height], topColors: top };
  });
  log('funnel=' + JSON.stringify(funnel));
  await page.screenshot({ path: `${outDir}/trade.png`, clip: { x: 0, y: 0, width: 1600, height: 1000 } });

  await gotoSub(page, '验证', '回测绩效与参数');
  await page.waitForTimeout(1500);
  const perf = await page.evaluate(() => {
    const out = {};
    for (const k of ['bt:perf:mheat', 'bt:perf:pheat']) {
      const el = document.querySelector(`[data-key="${k}"]`);
      out[k] = { found: !!el, empty: el?.getAttribute('data-empty') === '1' };
    }
    return out;
  });
  log('heatmap DOM=' + JSON.stringify(perf));
  await page.screenshot({ path: `${outDir}/perf.png`, clip: { x: 0, y: 0, width: 1600, height: 1000 } });
  await page.close();
}
await browser.close();
fs.writeFileSync(outDir + '/verify_086r.log', lines.join('\n'));
console.log('→ ' + outDir + '/verify_086r.log');
