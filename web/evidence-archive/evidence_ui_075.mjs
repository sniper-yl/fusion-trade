// DS-DEV-075 · Playwright 取证：空态子页接真实数据（siglib/sec/ladder）
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev075';
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = []; const log = (s) => { lines.push(s); console.log(s); };
const errs = [];
page.on('console', m => { if (m.type() === 'error') errs.push(m.text().slice(0,120)); });
page.on('pageerror', e => errs.push(String(e).slice(0,120)));
await page.goto('http://localhost:8000/', { waitUntil: 'networkidle' });
await page.waitForTimeout(2000);

async function gotoSub(mod, sub) {
  await page.evaluate((m) => { const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.includes(m)); x&&x.click(); }, mod);
  await page.waitForTimeout(1000);
  await page.evaluate((sb) => { const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(x=>x.textContent.trim()===sb); t&&t.click(); }, sub);
  await page.waitForTimeout(1500);
}

// 1. 看板/连板梯队 → 涨停池/炸板池
await gotoSub('看板','连板梯队');
const lad = await page.evaluate(() => {
  const mc = document.querySelector('.main-view-content');
  const t = mc?.innerText ?? '';
  return {
    hasLimitUp: t.includes('涨停池') && t.includes('只）'),
    hasZhaban: t.includes('炸板池'),
    luRows: [...(mc?.querySelectorAll('.ant-table-row') ?? [])].length,
    snippet: t.replace(/\s+/g,' ').slice(0,160),
  };
});
log('看板/连板梯队: 涨停池=' + (lad.hasLimitUp?'✅':'❌') + ' 炸板池=' + (lad.hasZhaban?'✅':'❌') + ' 表格行数=' + lad.luRows);
log('  摘录: ' + lad.snippet);
await page.screenshot({ path: outDir + '/ladder_data.png' });

// 2. 看板/板块与自选 → 板块指数
await gotoSub('看板','板块与自选');
const sec = await page.evaluate(() => {
  const t = document.querySelector('.main-view-content')?.innerText ?? '';
  return { hasSector: t.includes('板块指数热力'), rows: [...(document.querySelectorAll('.main-view-content .ant-table-row') ?? [])].length, snippet: t.replace(/\s+/g,' ').slice(0,140) };
});
log('看板/板块与自选: 板块热力=' + (sec.hasSector?'✅':'❌') + ' 行数=' + sec.rows);
log('  摘录: ' + sec.snippet);
await page.screenshot({ path: outDir + '/sec_data.png' });

// 3. 验证/信号库 → 信号台账
await gotoSub('验证','信号库');
const sig = await page.evaluate(() => {
  const t = document.querySelector('.main-view-content')?.innerText ?? '';
  return { hasStat: t.includes('信号条数'), hasLedger: t.includes('信号台账'), rc1: !t.includes('仓位建议') && !t.includes('置信度') && !t.includes('position_suggestion'), rows: [...(document.querySelectorAll('.main-view-content .ant-table-row') ?? [])].length, snippet: t.replace(/\s+/g,' ').slice(0,150) };
});
log('验证/信号库: 统计区=' + (sig.hasStat?'✅':'❌') + ' 台账=' + (sig.hasLedger?'✅':'❌') + ' R-C1禁字段未露=' + (sig.rc1?'✅':'❌') + ' 行数=' + sig.rows);
log('  摘录: ' + sig.snippet);
await page.screenshot({ path: outDir + '/siglib_data.png' });

log('\nconsole errors=' + errs.length + (errs.length===0?' ✅':' ❌ '+JSON.stringify(errs.slice(0,2))));
await browser.close();
fs.writeFileSync(outDir + '/data_wiring_evidence.txt', lines.join('\n'));
console.log('\n取证完成 → ' + outDir);
