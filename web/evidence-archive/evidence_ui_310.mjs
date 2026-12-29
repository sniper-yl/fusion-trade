// DS-DEV-310 · 板块资金流 TOP 接线与失实文案更正（E2~E6）
import { chromium } from 'playwright';
import fs from 'fs';
const OUT='/home/super/workbuddy/fusion-trade/data/dsdev310/';
fs.mkdirSync(OUT,{recursive:true});
const L=[]; const log=(s)=>{L.push(s);console.log(s);};
const b=await chromium.launch();
const CARD='[data-probe="sftop"]';

async function open(intercept){
  const ctx=await b.newContext({viewport:{width:1600,height:1100}});
  const p=await ctx.newPage();
  const errs=[]; p.on('console',m=>{if(m.type()==='error')errs.push(m.text().slice(0,120));});
  p.on('pageerror',e=>errs.push(String(e).slice(0,120)));
  if(intercept) await p.route('**/api/v2/sectorflow*', intercept);
  await p.goto('http://localhost:8788/',{waitUntil:'networkidle'}); await p.waitForTimeout(1800);
  await p.evaluate(()=>{const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.trim().startsWith('看板'));x&&x.click();});
  await p.waitForTimeout(800);
  await p.evaluate(()=>{const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(x=>x.textContent.trim()==='板块与自选');t&&t.click();});
  await p.waitForTimeout(3500);
  await p.evaluate(()=>{const c=[...document.querySelectorAll('.ant-card')].find(el=>el.querySelector('.ant-card-head-title')?.innerText.trim()==='板块资金流 TOP'); if(c) c.setAttribute('data-probe','sftop');});
  return {p,errs};
}
const read = (p) => p.evaluate((sel)=>{
  const c=document.querySelector(sel); if(!c) return null;
  const rows=[...c.querySelectorAll('div')].filter(d=>d.children.length===2 && [...d.children].every(x=>x.tagName==='SPAN')).map(d=>{
    const s=[...d.children].map(x=>x); return {name:s[0].innerText.trim(), val:s[1].innerText.trim(), color:getComputedStyle(s[1]).color, align:getComputedStyle(s[1]).fontVariantNumeric};
  });
  const bodyLines=(c.querySelector('.ant-card-body')?.innerText||'').split(String.fromCharCode(10)).filter(Boolean);
  return {extra:c.querySelector('.ant-card-extra')?.innerText?.trim()||'', note:bodyLines.slice(-1)[0]||'', rows};
}, CARD);

log('===== E2 数值一致（卡 6 行 vs 接口 vs 同页板块资金流视图）=====');
const A=await open(null);
const api=await A.p.evaluate(async()=>{const r=await fetch('/api/v2/sectorflow?limit=6');return r.json();});
const card=await read(A.p);
log(`  卡 extra=「${card?.extra}」 · 接口 asof=${api.asof} · 一致=${String(card?.extra||'').includes(String(api.asof))}`);
log(`  卡 Note=「${card?.note}」`);
let ok=0; const bad=[];
for(const r of card.rows){
  const it=api.items.find(k=>k.industry===r.name);
  const exp=it?`${it.ni_yi>=0?'+':''}${it.ni_yi.toFixed(2)}`:'MISSING';
  if(it && r.val===exp) ok++; else bad.push({r,exp});
}
log(`  逐行一致=${ok}/${card.rows.length} ${bad.length?'❌'+JSON.stringify(bad):''}`);
log(`  行明细=${JSON.stringify(card.rows.map(r=>[r.name,r.val,r.color,r.align]))}`);
// 同页「板块资金流」视图（SectorFlowSection Tags）
const tags=await A.p.evaluate(()=>[...document.querySelectorAll('.ant-tag')].map(t=>t.innerText.trim()).filter(t=>/亿\(\d+↑/.test(t)));
log(`  同页板块资金流视图 Tags=${JSON.stringify(tags.slice(0,6))}`);
let same=0;
for(const t of tags.slice(0,6)){ const m=t.match(/^(.+?):\s*(-?\d+\.\d+)亿/); if(!m) continue; const it=api.items.find(k=>k.industry===m[1]); if(it && Number(m[2])===it.ni_yi) same++; }
log(`  与同页视图同行业数字一致=${same}/${Math.min(6,tags.length)}`);

log('\n===== E3 文案更正 =====');
const txt=await A.p.evaluate(()=>document.body.innerText);
log(`  页面「库内无表」命中=${txt.includes('库内无表')}（期望 false）· 源码命中=${fs.readFileSync('src/components/DashboardView.tsx','utf8').includes('库内无表')}`);
log(`  Note 含接口 source「${api.source}」=${String(card?.note||'').includes(api.source)} · 含接口 vs「${api.vs}」=${String(card?.note||'').includes(api.vs)}`);
log(`  extra 含 asof=${String(card?.extra||'').includes(String(api.asof))}`);

log('\n===== E4 涨跌色 =====');
log(`  正净流入行色=${JSON.stringify([...new Set(card.rows.map(r=>r.color))])}（期望 rgb(229,72,77)=--color-red #e5484d）· 全为正=${card.rows.every(r=>r.val.startsWith('+'))}`);
// 注入一条负值（仅测试期路由拦截，不入代码）验证绿色路径
const N=await open(async(route)=>{ const r=await route.fetch(); const j=await r.json(); j.items=[{industry:'测试负值行业', net_inflow:-1234567890, ni_yi:-12.35, ns:10, up_count:0, down_count:0}, ...j.items.slice(0,5)]; await route.fulfill({response:r, body:JSON.stringify(j)}); });
const ncard=await read(N.p);
const negRow=ncard.rows.find(r=>r.name==='测试负值行业');
log(`  注入负值行=${JSON.stringify(negRow)}（期望 color=rgb(24,160,88)=--color-green #18a058）`);

log('\n===== E5 空态（接口空响应）=====');
const E=await open(async(route)=>{ const r=await route.fetch(); const j=await r.json(); j.items=[]; j.count=0; await route.fulfill({response:r, body:JSON.stringify(j)}); });
const ecard=await read(E.p);
const etxt=await E.p.evaluate(()=>document.body.innerText);
log(`  空态 Note 在位=${etxt.includes('板块资金流接口无数据——如实空态（禁 mock）；不填 0')} · 渲染行数=${ecard.rows.length} · 未捕获错误=${E.errs.length}`);

log('\n===== E6 不回归 =====');
const counts=await A.p.evaluate(()=>({cards:document.querySelectorAll('.ant-card').length,tables:document.querySelectorAll('.ant-table').length,canvas:document.querySelectorAll('canvas').length}));
log(`  同页 cards/tables/canvas=${JSON.stringify(counts)}（309 基线 11/7/2）· console errors A=${A.errs.length} N=${N.errs.length} E=${E.errs.length}`);
await A.p.screenshot({path:OUT+'sectorflow_top.png'});
await b.close();
fs.writeFileSync(OUT+'assert_310.txt',L.join('\n'));
console.log('\n取证完成');
