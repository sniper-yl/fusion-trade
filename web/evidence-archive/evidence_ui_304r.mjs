// DS-DEV-304 返工（PM-1340 打回 · R7 更正注记）：8 组口径断言
import { chromium } from 'playwright';
import fs from 'fs';
const OUT='/home/super/workbuddy/fusion-trade/data/dsdev304r/';
fs.mkdirSync(OUT,{recursive:true});
const L=[]; const log=(s)=>{L.push(s);console.log(s);};
const b=await chromium.launch(); const p=await b.newPage({viewport:{width:1600,height:1100}});
const errs=[]; p.on('console',m=>{if(m.type()==='error')errs.push(m.text().slice(0,120));});
p.on('pageerror',e=>errs.push(String(e).slice(0,120)));
await p.goto('http://localhost:8788/',{waitUntil:'networkidle'}); await p.waitForTimeout(1800);
const goto=async(mod,tab)=>{
  await p.evaluate((m)=>{const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.trim().startsWith(m));x&&x.click();},mod);
  await p.waitForTimeout(800);
  await p.evaluate((t)=>{const x=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(e=>e.textContent.trim()===t);x&&x.click();},tab);
  await p.waitForTimeout(2500);
};
const codes=()=>p.evaluate(()=>{const m={};document.querySelectorAll('[data-blank-reason]').forEach(e=>{const c=e.getAttribute('data-blank-reason');m[c]=(m[c]||0)+1;});return m;});

log('===== 源码口径 =====');
const src=fs.readFileSync('src/components/WatchView.tsx','utf8')+fs.readFileSync('src/components/DashboardView.tsx','utf8');
log(`  baseline-3.2 出现次数=${(src.match(/baseline-3\.2/g)||[]).length}（期望 0）· R-C1=${(src.match(/R-C1/g)||[]).length}（期望 0）`);

log('\n===== 8 组逐页断言 =====');
await goto('看板','市场总览'); log(`  看板/市场总览: ${JSON.stringify(await codes())}`);
await goto('看板','连板梯队'); log(`  看板/连板梯队: ${JSON.stringify(await codes())}`);
await goto('选股','批次对比与因子'); const cmp=await codes(); log(`  选股/批次对比与因子: ${JSON.stringify(cmp)}`);
await goto('实盘','盈亏与风险'); log(`  实盘/盈亏与风险: ${JSON.stringify(await codes())}`);
await goto('实盘','交易与监控'); log(`  实盘/交易与监控: ${JSON.stringify(await codes())}`);

log('\n===== #6 已移出（IC 三列显示真值，无原因说明）=====');
await goto('选股','批次对比与因子');
const ic=await p.evaluate(()=>{
  const card=[...document.querySelectorAll('.ant-card')].find(c=>c.querySelector('.ant-card-head-title')?.innerText.trim()==='因子表现');
  if(!card) return null;
  const rows=[...card.querySelectorAll('.ant-table-tbody tr.ant-table-row')].map(tr=>[...tr.querySelectorAll('td')].map(td=>({t:td.innerText.trim(), reason:!!td.querySelector('[data-blank-reason]')})));
  return {n:rows.length, first:rows[0]};
});
log(`  因子表现行数=${ic?.n} · 首行=${JSON.stringify(ic?.first)}`);
log(`  IC 三列含原因说明=${ic?.first? ic.first.slice(2,5).some(c=>c.reason) : 'n/a'}（期望 false）`);

log('\n===== #7 因子相关性：新文案 + 新原因码 =====');
const corr=await p.evaluate(()=>{
  const spans=[...document.querySelectorAll('[data-blank-reason="no_source:factor_corr"]')];
  return {n:spans.length, texts:[...new Set(spans.map(s=>s.textContent.trim()))]};
});
log(`  no_source:factor_corr 实例=${corr.n}（3 行×2 列=6）· 值=${JSON.stringify(corr.texts)}`);
const tips=[];
for(let i=0;i<Math.min(2,corr.n);i++){
  const box=await p.evaluate((i)=>{const r=document.querySelectorAll('[data-blank-reason="no_source:factor_corr"]')[i].getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};},i);
  await p.mouse.move(box.x,box.y); await p.waitForTimeout(700);
  tips.push(await p.evaluate(()=>document.querySelector('.ant-tooltip-inner')?.innerText.trim()||null));
  await p.mouse.move(5,5); await p.waitForTimeout(400);
}
log(`  hover/focus 浮层文本=${JSON.stringify(tips)}`);
const pageTxt=await p.evaluate(()=>document.body.innerText);
log(`  页面「R-C1 禁上前台」命中=${pageTxt.includes('R-C1 禁上前台')}（期望 false）· 「无数据源（库内无因子相关性矩阵）」Note 在位=${pageTxt.includes('因子相关性矩阵：无数据源（库内无因子相关性矩阵）')}`);
log(`  console errors=${errs.length} ${errs.length?'❌':'✅'}`);
await p.screenshot({path:OUT+'cmp_304r.png'});
await b.close();
fs.writeFileSync(OUT+'assert_304r.txt',L.join('\n'));
console.log('\n取证完成');
