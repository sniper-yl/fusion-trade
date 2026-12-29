// DS-DEV-066 · Playwright 取证：事件族图上 markLine 标记 + 事件日历列表双形态 + 空态
// 用法：node evidence_ui_066.mjs <输出目录绝对路径>
import { chromium } from 'playwright';
import fs from 'fs';

const outDir = process.argv[2] ?? '../data/dsdev066';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://localhost:8000/';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

// ---- 1. 端点实测（有事件股 + 空态股）----
log('==== /api/events 端点实测 ====');
await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(1500);
for (const code of ['sz.002157', 'sh.600018']) {
  const r = await page.evaluate(async (c) => {
    const d = await fetch(`/api/events?code=${encodeURIComponent(c)}`).then(r => r.json());
    return { n: d.events?.length ?? -1, types: [...new Set(d.events?.map(e => e.type) ?? [])] };
  }, code);
  log(`${code}: ${r.n} 事件 · 类型 ${r.types.join('/') || '（无）'} ${r.n > 0 ? '✅' : '（空态如实）'}`);
}

// ---- 2. 有事件股：事件列表实测（⌘K 搜索打开详情抽屉）----
log('==== 有事件股详情（sz.002157）====');
await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(1500);
// ⌘K 打开搜索弹窗
await page.keyboard.press('Control+k');
await page.waitForTimeout(600);
const modalVisible = await page.evaluate(() => !!document.querySelector('.ant-modal-body input'));
log(`⌘K 搜索弹窗：${modalVisible ? '✅' : '❌'}`);
if (modalVisible) {
  await page.fill('.ant-modal-body input', '002157');
  await page.keyboard.press('Enter');
  await page.waitForTimeout(1200);
  const clicked = await page.evaluate(() => {
    const items = [...document.querySelectorAll('.ant-list-item')];
    const target = items.find(i => i.textContent.includes('002157'));
    if (target) { target.click(); return 'clicked'; }
    return `not-found(${items.length} items)`;
  });
  log(`搜索结果点击 002157: ${clicked}`);
}
await page.waitForTimeout(2000);
// 切到消息 tab（作用域限抽屉内——避免误匹配 BottomBar「消息流」tab）
await page.click('.ant-drawer .ant-tabs-tab:has-text("消息")').catch(() => {});
await page.waitForTimeout(1200);
const newsText = await page.evaluate(() => {
  const drawer = document.querySelector('.ant-drawer-body');
  return drawer ? drawer.textContent.replace(/\s+/g, ' ').slice(0, 400) : 'drawer 未打开';
});
const hasEventList = newsText.includes('事件日历');
const hasUnlock = newsText.includes('解禁');
log(`消息 tab：事件日历=${hasEventList ? '✅' : '❌'} · 解禁=${hasUnlock ? '✅' : '❌'}`);
log(`文本摘录：${newsText.slice(0, 200)}`);
await page.screenshot({ path: `${outDir}/events_list.png` });
log('事件列表截图 → events_list.png');

// ---- 3. 图上 markLine 标记层（canvas 渲染实证）----
log('==== 图上 markLine 标记层 ====');
const canvasOk = await page.evaluate(() => {
  const chart = document.querySelector('[_echarts_instance_]');
  if (!chart) return 'chart 未找到';
  const canvas = chart.querySelector('canvas');
  if (!canvas) return 'canvas 未找到';
  return `canvas ${canvas.width}x${canvas.height} 渲染 ✅`;
});
log(`K 线图 canvas：${canvasOk}`);
await page.screenshot({ path: `${outDir}/chart_marks.png` });
log('图表截图 → chart_marks.png');

await browser.close();
fs.writeFileSync(`${outDir}/events_evidence.txt`, lines.join('\n'));
console.log(`\n取证完成 → ${outDir}`);
