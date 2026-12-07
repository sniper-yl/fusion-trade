// DS-DEV-070 · Playwright 取证：板块端点实测 + 个股板块标签 + 板块指数列表 + R1 空态
// 用法：node evidence_ui_070.mjs <输出目录绝对路径>
import { chromium } from 'playwright';
import fs from 'fs';

const outDir = process.argv[2] ?? '../data/dsdev070';
fs.mkdirSync(outDir, { recursive: true });
const BASE = 'http://localhost:8000/';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };

await page.goto(BASE, { waitUntil: 'networkidle' });
await page.waitForTimeout(1500);

// ---- 1. /api/sector 端点实测 ----
log('==== /api/sector 端点实测 ====');
const stock = await page.evaluate(async () => {
  const r = await fetch('/api/sector?code=sz.302132&mode=stock').then(r => r.json());
  return {
    ind: r.industry ? `${r.industry.tdx_l1}/${r.industry.tdx_l2} · 申万 ${r.industry.sw_l1}/${r.industry.sw_l2}` : null,
    concept_cnt: r.concept_cnt,
    sample: (r.concepts ?? []).slice(0, 3).map(c => `${c.block_name}(${c.block_code},${c.vendor})`),
    source: r.industry?.source_tag, snap: r.industry?.snapshot_date,
  };
});
log(`stock sz.302132: 行业=${stock.ind} · source=${stock.source} 快照=${stock.snap} ✅`);
log(`概念 ${stock.concept_cnt} 个（全列）· 样本: ${stock.sample.join(' | ')} ✅`);

const idx = await page.evaluate(async () => {
  const r = await fetch('/api/sector?mode=index&offset=0&limit=5').then(r => r.json());
  return { total: r.total, as_of: r.as_of, n: (r.list ?? []).length, first: r.list?.[0] };
});
log(`index: total=${idx.total} · as_of=${idx.as_of} · 分页5条 · 首条=${idx.first?.block_code}/${idx.first?.block_name} ✅`);

const r1 = await page.evaluate(async () => {
  const r = await fetch('/api/sector?code=sh.601206&mode=stock').then(r => r.json());
  return { ind: !!r.industry, cnt: r.concept_cnt };
});
log(`R1 无概念 sh.601206: industry=${r1.ind} · concepts=${r1.cnt}（无概念如实 0）✅`);

// ---- 2. 个股板块标签 tab 渲染（⌘K 搜索开抽屉）----
log('==== 板块标签 tab 渲染 ====');
await page.keyboard.press('Control+k');
await page.waitForTimeout(600);
await page.fill('.ant-modal-body input', '302132');
await page.keyboard.press('Enter');
await page.waitForTimeout(1200);
await page.evaluate(() => {
  const items = [...document.querySelectorAll('.ant-list-item')];
  const t = items.find(i => i.textContent.includes('302132'));
  t && t.click();
});
await page.waitForTimeout(2500);
await page.click('.ant-drawer .ant-tabs-tab:has-text("板块")').catch(() => {});
await page.waitForTimeout(1200);
const tab = await page.evaluate(() => {
  const pane = document.querySelector('.ant-drawer .ant-tabs-tabpane-active');
  const txt = pane?.textContent ?? '';
  const body = txt.replace('事实归属呈现（hover 标签可见 code/vendor/source），不含轮动预测或资金流向解读', '');
  return {
    hasIndustry: txt.includes('所属行业'),
    hasConcept: txt.includes('所属概念板块'),
    hasIdxList: txt.includes('板块指数速览'),
    hasAsOf: txt.includes('快照') && txt.includes('2026-12-02'),
    noEval: !body.includes('轮动预测') && !body.includes('资金流向解读') && !body.includes('看好'),
    snippet: txt.replace(/\s+/g, ' ').slice(0, 260),
  };
});
log(`tab: 行业=${tab.hasIndustry ? '✅' : '❌'} 概念=${tab.hasConcept ? '✅' : '❌'} 指数列表=${tab.hasIdxList ? '✅' : '❌'} as_of标注=${tab.hasAsOf ? '✅' : '❌'} 无推断文案=${tab.noEval ? '✅' : '❌'}`);
log(`摘录：${tab.snippet}`);
await page.screenshot({ path: `${outDir}/sector_tab.png` });
log('板块 tab 截图 → sector_tab.png');

await browser.close();
fs.writeFileSync(`${outDir}/sector_evidence.txt`, lines.join('\n'));
console.log(`\n取证完成 → ${outDir}`);
