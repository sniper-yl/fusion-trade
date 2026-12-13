// DS-DEV-305 返工（PM-1340 打回）：虚拟模式横向滚动 + 两模式可用性
import { chromium } from 'playwright';
import fs from 'fs';
const OUT='/home/super/workbuddy/fusion-trade/data/dsdev305r/';
fs.mkdirSync(OUT,{recursive:true});
const L=[]; const log=(s)=>{L.push(s);console.log(s);};
const b=await chromium.launch();
async function open(width, expand){
  const ctx=await b.newContext({viewport:{width,height:900}});
  const p=await ctx.newPage();
  const errs=[]; p.on('console',m=>{if(m.type()==='error')errs.push(m.text().slice(0,120));});
  p.on('pageerror',e=>errs.push(String(e).slice(0,120)));
  if(expand) await p.route('**/api/selection/results*', async(route)=>{
    const r=await route.fetch(); const j=await r.json(); const base=j.items||[]; const out=[];
    for(let k=0;k<220;k++){ const s=base[k%Math.max(1,base.length)]||{}; out.push({...s,id:`v${k}`,code:`${s.code??'x'}-${k}`,rank:k+1}); }
    j.items=out; j.count=220; await route.fulfill({response:r, body:JSON.stringify(j)});
  });
  await p.goto('http://localhost:8788/',{waitUntil:'networkidle'}); await p.waitForTimeout(1800);
  await p.evaluate(()=>{const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.trim().startsWith('选股'));x&&x.click();});
  await p.waitForTimeout(800);
  await p.evaluate(()=>{const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(e=>e.textContent.trim()==='模型批次');t&&t.click();});
  await p.waitForTimeout(3500);
  return {p,errs};
}
const state=(p)=>p.evaluate(()=>{
  const root=document.querySelector('[data-dt="watch.top"]'); if(!root) return null;
  const wrap=root.querySelector('[data-dt-scroll]');
  const content=root.querySelector('.ant-table-body')||root.querySelector('.ant-table-content');
  const body=root.querySelector('.ant-table-body');
  const tbl=root.querySelector('.ant-table table');
  return {
    containerW:wrap?wrap.clientWidth:null,
    tableW:tbl?getComputedStyle(tbl).width:null,
    virtual:root.querySelectorAll('.ant-table-tbody-virtual').length>0,
    pagination:!!root.querySelector('.ant-pagination'),
    rows:root.querySelectorAll('.ant-table-row').length,
    hScrollable:content?content.scrollWidth>content.clientWidth+5:null,
    bodyScrollable:body?body.scrollHeight>body.clientHeight+5:null,
  };
});

log('===== 窄视口 1000（表宽 > 容器宽）=====');
const N=await open(1000,true);
const n0=await state(N.p);
log(`  容器宽=${n0?.containerW} · 表宽=${n0?.tableW} · 虚拟=${n0?.virtual}（期望 false：表宽超容器）· 分页=${n0?.pagination}（期望 true）· 行数=${n0?.rows}`);
const nh=await N.p.evaluate(()=>{
  const root=document.querySelector('[data-dt="watch.top"]');
  const c=root.querySelector('.ant-table-body')||root.querySelector('.ant-table-content'); if(!c) return null;
  const before=c.scrollLeft; c.scrollLeft=200; return {before, after:c.scrollLeft, sw:c.scrollWidth, cw:c.clientWidth};
});
log(`  横向滚动 scrollLeft ${nh?.before} → ${nh?.after}（期望 >0；sw=${nh?.sw} cw=${nh?.cw}）`);
log(`  console errors=${N.errs.length} ${N.errs.length?'❌':''}`);
await N.p.screenshot({path:OUT+'narrow_hscroll.png'});

log('\n===== 宽视口 1600（表宽 ≤ 容器宽）=====');
const W=await open(1600,true);
const w0=await state(W.p);
log(`  容器宽=${w0?.containerW} · 表宽=${w0?.tableW} · 虚拟=${w0?.virtual}（期望 true）· 分页=${w0?.pagination}（期望 false）· 渲染行数=${w0?.rows}（虚拟仅视口行）`);
const vh=await W.p.evaluate(()=>{
  const holder=document.querySelector('[data-dt="watch.top"] .ant-table-tbody-virtual-holder');
  if(!holder) return null; const before=holder.scrollTop; holder.scrollTop=400; return {before, after:holder.scrollTop, sh:holder.scrollHeight, ch:holder.clientHeight};
});
log(`  虚拟纵向滚动 scrollTop ${vh?.before} → ${vh?.after}（sh=${vh?.sh} ch=${vh?.ch}）`);
log(`  console errors=${W.errs.length} ${W.errs.length?'❌':''}`);
await W.p.screenshot({path:OUT+'wide_virtual.png'});

log('\n===== 默认 30 行（未达阈值，两视口分页不变）=====');
for(const wd of [1000,1600]){
  const D=await open(wd,false); const d0=await state(D.p);
  log(`  ${wd}px：虚拟=${d0?.virtual} 分页=${d0?.pagination} 行数=${d0?.rows} console=${D.errs.length}`);
}
await b.close();
fs.writeFileSync(OUT+'assert_305r.txt',L.join('\n'));
console.log('\n取证完成');
