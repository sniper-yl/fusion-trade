// DS-DEV-307 · 板块 5 日动量表落地断言（E2~E7）
import { chromium } from 'playwright';
import fs from 'fs';
const OUT='/home/super/workbuddy/fusion-trade/data/dsdev307/';
fs.mkdirSync(OUT,{recursive:true});
const L=[]; const log=(s)=>{L.push(s);console.log(s);};
const b=await chromium.launch();
const p=await b.newPage({viewport:{width:1600,height:1100}});
const errs=[]; const quadReqs=[];
p.on('console',m=>{if(m.type()==='error')errs.push(m.text().slice(0,140));});
p.on('pageerror',e=>errs.push(String(e).slice(0,140)));
p.on('request',r=>{ if(r.url().includes('/api/sector/quad')) quadReqs.push(r.url()); });

await p.goto('http://localhost:8788/',{waitUntil:'networkidle'}); await p.waitForTimeout(1800);
await p.evaluate(()=>{const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.includes('看板'));x&&x.click();});
await p.waitForTimeout(700);
const tabs = await p.evaluate(()=>[...document.querySelectorAll('.nav-tabs .nav-tab')].map(x=>x.textContent.trim()));
log(`顶部子页签=${JSON.stringify(tabs)}`);
await p.evaluate(()=>{const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(x=>x.textContent.trim()==='板块与自选');t&&t.click();});
await p.waitForTimeout(3500);

const quadReqsPage = quadReqs.length;   // 页面自身请求数（在取证脚本自己 fetch 之前快照）
const api = await p.evaluate(async()=>{const r=await fetch('/api/sector/quad');return r.json();});
// 给目标卡打探针属性（:text-is 是 Playwright 专有语法，不能进 querySelector）
await p.evaluate(()=>{const c=[...document.querySelectorAll('.ant-card')].find(el=>el.querySelector('.ant-card-head-title')?.innerText.trim()==='板块 5 日动量'); if(c) c.setAttribute('data-probe','sec5d');});
const CARD = '[data-probe="sec5d"]';
const rowsOf = () => p.evaluate((sel)=>{
  const card=document.querySelector(sel); if(!card) return null;
  const extra=card.querySelector('.ant-card-extra')?.innerText?.trim()||'';
  const heads=[...card.querySelectorAll('.ant-table-thead th')].map(th=>th.innerText.trim());
  const rows=[...card.querySelectorAll('.ant-table-tbody tr.ant-table-row')].map(tr=>{
    const tds=[...tr.querySelectorAll('td')];
    return tds.map(td=>td.innerText.trim());
  });
  const empty=card.querySelector('.ant-empty-description')?.innerText?.trim()||null;
  return {extra,heads,rows,empty};
}, CARD);

log('\n===== E2 落地 =====');
const t0 = await rowsOf();
log(`  卡 extra=「${t0?.extra}」 · 接口 count=${api.count} · 渲染行数=${t0?.rows.length} · 一致=${t0?.rows.length===api.count}`);
log(`  表头=${JSON.stringify(t0?.heads)}`);

log('\n===== E4 数值逐行断言（5日 列 vs 接口 ret_5d）=====');
const fmt=(v)=>v==null?'—':`${v>=0?'+':''}${(v*100).toFixed(2)}%`;
let ok=0; const bad=[];
for(const r of t0.rows){
  const it=api.items.find(k=>(k.industry??k.name??'').trim()===r[0]);
  const exp=it?fmt(it.ret_5d):null;
  if(it && r[1]===exp) ok++; else bad.push({row:r.slice(0,2),exp});
}
log(`  逐行一致=${ok}/${t0.rows.length} ${bad.length?'❌'+JSON.stringify(bad.slice(0,5)):''}`);
log(`  首 3 行=${JSON.stringify(t0.rows.slice(0,3).map(r=>r.slice(0,2)))}`);

log('\n===== E6 不补造（趋势/相位）=====');
const blanks = t0.rows.every(r=>r[2]==='—'&&r[3]==='—');
log(`  全部行 趋势/相位=「—」=${blanks}（行数=${t0.rows.length}）· 任一行非空=${t0.rows.filter(r=>r[2]!=='—'||r[3]!=='—').length}`);

log('\n===== E3 文案 =====');
const pageTxt = await p.evaluate(()=>document.body.innerText);
const grepOld = await p.evaluate(()=>document.body.innerText.includes('板块指数无点位序列'));
const noteOk = pageTxt.includes('数据源 /api/sector/quad ret_5d') && pageTxt.includes('后端未提供的列显 —，不补造');
log(`  旧文案「板块指数无点位序列」页面命中=${grepOld}（期望 false）· 数据源 Note 在位=${noteOk} · 新空态文案源码在位（行数>0 时不显示）`);
const srcHasNew = fs.readFileSync('src/components/DashboardView.tsx','utf8').includes('暂无板块 5 日动量真实数据——如实空态（禁 mock）');
log(`  新空态文案源码在位=${srcHasNew}`);

log('\n===== E5 排序（5日 / 行业）=====');
const readCol = (idx) => p.evaluate(([sel,idx])=>[...document.querySelectorAll(sel+' .ant-table-tbody tr.ant-table-row')].map(tr=>tr.querySelectorAll('td')[idx].innerText.trim()), [CARD,idx]);
const clickHead = async (name) => {
  await p.evaluate(([sel,name])=>{const th=[...document.querySelectorAll(sel+' .ant-table-thead th')].find(t=>t.innerText.includes(name)); th&&th.querySelector('.ant-table-column-sorters')?.click();},[CARD,name]);
  await p.waitForTimeout(700);
};
const parse=(s)=>Number(s.replace('%','').replace('+',''));
const orig = await readCol(1);
await clickHead('5日'); const asc = await readCol(1);
await clickHead('5日'); const desc = await readCol(1);
await clickHead('5日'); const back = await readCol(1);
const ascOk = asc.map(parse).every((v,i,a)=>i===0||a[i-1]<=v);
const descOk = desc.map(parse).every((v,i,a)=>i===0||a[i-1]>=v);
log(`  5日 原序首末=${orig[0]}/${orig[orig.length-1]} → 升序首末=${asc[0]}/${asc[asc.length-1]} 单调升=${ascOk}`);
log(`  5日 降序首末=${desc[0]}/${desc[desc.length-1]} 单调降=${descOk} · 三击还原原序=${JSON.stringify(back)===JSON.stringify(orig)}`);
const origName = await readCol(0);
await clickHead('行业'); const nameAsc = await readCol(0);
await clickHead('行业'); const nameDesc = await readCol(0);
await clickHead('行业'); const nameBack = await readCol(0);
const coll = new Intl.Collator('zh-CN');
const nameAscOk = nameAsc.every((v,i,a)=>i===0||coll.compare(a[i-1],v)<=0);
const nameDescOk = nameDesc.every((v,i,a)=>i===0||coll.compare(a[i-1],v)>=0);
log(`  行业 升序单调=${nameAscOk}（首3=${JSON.stringify(nameAsc.slice(0,3))}）· 降序单调=${nameDescOk}（首3=${JSON.stringify(nameDesc.slice(0,3))}）· 三击还原=${JSON.stringify(nameBack)===JSON.stringify(origName)}`);
await p.screenshot({path:OUT+'sec_page.png'});

log('\n===== E7 不回归 =====');
const charts = await p.evaluate(()=>[...document.querySelectorAll('canvas')].length);
log(`  /api/sector/quad 页面请求次数=${quadReqsPage}（象限图+动量表共用同一次，期望 1；取证脚本自读 1 次不计）· 同页 canvas 数=${charts} · console errors=${errs.length} ${errs.length?'❌'+JSON.stringify(errs.slice(0,3)):'✅'}`);
await b.close();
fs.writeFileSync(OUT+'assert_307.txt',L.join('\n'));
console.log('\n取证完成');
