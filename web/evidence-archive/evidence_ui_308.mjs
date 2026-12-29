// DS-DEV-308 · 因子表现表返工断言（E2~E5、E7）
import { chromium } from 'playwright';
import fs from 'fs';
const OUT='/home/super/workbuddy/fusion-trade/data/dsdev308/';
fs.mkdirSync(OUT,{recursive:true});
const L=[]; const log=(s)=>{L.push(s);console.log(s);};
const b=await chromium.launch();
const ctx=await b.newContext({viewport:{width:1600,height:1100}});   // 全新上下文：localStorage 为空
const p=await ctx.newPage();
const errs=[]; const reqs=[];
p.on('console',m=>{if(m.type()==='error')errs.push(m.text().slice(0,140));});
p.on('pageerror',e=>errs.push(String(e).slice(0,140)));
p.on('request',r=>{ if(r.url().includes('/api/factors/performance')||r.url().includes('/api/panorama')) reqs.push(r.url()); });

await p.goto('http://localhost:8788/',{waitUntil:'networkidle'}); await p.waitForTimeout(2000);
// 逐个一级模块找含「批次对比与因子」的模块
const mods = await p.evaluate(()=>[...document.querySelectorAll('.side-module')].map(x=>x.innerText.trim().split('\n')[0]));
log(`一级模块=${JSON.stringify(mods)}`);
let found=false;
for(let i=0;i<mods.length && !found;i++){
  await p.evaluate((i)=>{document.querySelectorAll('.side-module')[i].click();},i);
  await p.waitForTimeout(900);
  const has = await p.evaluate(()=>[...document.querySelectorAll('.nav-tabs .nav-tab')].some(x=>x.textContent.trim()==='批次对比与因子'));
  if(has){ found=true; log(`模块=${mods[i]} 含「批次对比与因子」`); }
}
await p.evaluate(()=>{const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(x=>x.textContent.trim()==='批次对比与因子');t&&t.click();});
await p.waitForTimeout(3500);
await p.evaluate(()=>{const c=[...document.querySelectorAll('.ant-card')].find(el=>el.querySelector('.ant-card-head-title')?.innerText.trim()==='因子表现'); if(c) c.setAttribute('data-probe','facperf');});
const CARD='[data-probe="facperf"]';
const api = await p.evaluate(async()=>{const r=await fetch('/api/factors/performance');return r.json();});

log('\n===== E2 全新加载非空（无选中标的 / 自选为空）=====');
const sel = await p.evaluate(()=>localStorage.getItem('ft.selectedCode')||'(空)');
const snap = await p.evaluate((sel2)=>{
  const c=document.querySelector(sel2); if(!c) return null;
  return {extra:c.querySelector('.ant-card-extra')?.innerText?.trim()||'',
    heads:[...c.querySelectorAll('.ant-table-thead th')].map(th=>th.innerText.trim()),
    rows:[...c.querySelectorAll('.ant-table-tbody tr.ant-table-row')].map(tr=>[...tr.querySelectorAll('td')].map(td=>td.innerText.trim())),
    empty:c.querySelector('.ant-empty-description')?.innerText?.trim()||null};
}, CARD);
log(`  新上下文 selectedCode=${sel} · 渲染行数=${snap?.rows.length} · 接口 count=${api.count} · 一致=${snap?.rows.length===api.count}`);
log(`  请求日志含新端点=${reqs.filter(u=>u.includes('/api/factors/performance')).length} 次`);
log(`  卡 extra=「${snap?.extra}」`);
fs.writeFileSync(OUT+'page_rows.json', JSON.stringify({extra:snap?.extra,heads:snap?.heads,rows:snap?.rows},null,1));

log('\n===== E4 口径如实 =====');
log(`  表头（8 列）=${JSON.stringify(snap?.heads)}`);
const txt=await p.evaluate(()=>document.body.innerText);
const srcHas=(s)=>fs.readFileSync('src/components/WatchView.tsx','utf8').includes(s);
const cardTxt=await p.evaluate((sel)=>document.querySelector(sel)?.innerText||'', CARD);
const stale=['滚动 60 日','R-C1','不上前台'].map(s=>({s,card:cardTxt.includes(s),page:txt.includes(s),src:srcHas(s)}));
log(`  失实文案（因子表现卡内/页面全局/源码）：${JSON.stringify(stale)}`);
const hits=fs.readFileSync('src/components/WatchView.tsx','utf8').split('\n').map((l,i)=>({line:i+1,t:l.trim()})).filter(o=>/R-C1|不上前台/.test(o.t));
log(`  源码命中位置：${JSON.stringify(hits)}`);
log(`  extra 含接口 as_of「${api.as_of}」=${String(snap?.extra||'').includes(String(api.as_of))}`);
log(`  研究视图 Note 在位=${txt.includes('研究视图，仅供研究参考，不构成交易建议')}`);
log(`  端点含 caliber_note=${!!api.caliber_note} · verification_status=「${api.verification_status}」`);

log('\n===== E3 页面 vs 接口 逐行对拍 =====');
const fmtN=(v,d)=>v==null?'—':Number(v).toFixed(d);
const fmtP=(v)=>v==null?'—':`${(Number(v)*100).toFixed(2)}%`;
let ok=0; const bad=[];
for(const r of snap.rows){
  const it=api.items.find(k=>k.factor===r[0]);
  const exp=[it?it.factor:null, fmtN(it?.ic,4), fmtN(it?.icir,4), fmtP(it?.ic_win_rate), it?.source];
  const got=[r[0],r[2],r[3],r[4],r[7]];
  if(it && JSON.stringify(exp)===JSON.stringify(got)) ok++; else bad.push({got,exp});
}
log(`  逐行一致=${ok}/${snap.rows.length} ${bad.length?'❌'+JSON.stringify(bad.slice(0,3)):''}`);
log(`  首 3 行=${JSON.stringify(snap.rows.slice(0,3))}`);
log(`  覆盖率/延迟 全「—」=${snap.rows.every(r=>r[5]==='—'&&r[6]==='—')} · 类别全「—」=${snap.rows.every(r=>r[1]==='—')}`);

log('\n===== E5 明细抽屉 =====');
// 点第 2 行（amount_ma5，monotonicity 有真实 JSON）以验证原始块
await p.evaluate((sel)=>{const c=document.querySelector(sel); c.querySelectorAll('.ant-table-tbody tr.ant-table-row')[1].click();}, CARD);
await p.waitForTimeout(1200);
const dr = await p.evaluate(()=>{const d=document.querySelector('.ant-drawer-content');return d?d.innerText.replace(/\s+/g,' '):null;});
const it0=api.items.find(k=>k.factor==='amount_ma5');
log(`  抽屉=${dr?dr.slice(0,320):'未弹出 ❌'}`);
const drChecks=[
  ['因子', dr?.includes(it0.factor)],
  ['IC(6位)', it0.ic!=null? dr?.includes(Number(it0.ic).toFixed(6)) : dr?.includes('IC —')],
  ['ICIR(6位)', it0.icir!=null? dr?.includes(Number(it0.icir).toFixed(6)) : true],
  ['样本数', it0.n_samples!=null? dr?.includes(String(it0.n_samples)) : true],
  ['评估方法', dr?.includes(String(it0.evaluation_method))],
  ['monotonicity 原始块', it0.monotonicity!=null ? dr?.includes('monotonicity（库内原始文本）') && dr?.includes('per_period_n') : true],
];
log(`  字段对拍=${drChecks.map(([k,v])=>`${k}:${v?'✅':'❌'}`).join(' · ')}`);
log(`  接口该条=${JSON.stringify({factor:it0.factor,ic:it0.ic,icir:it0.icir,n:it0.n_samples,method:it0.evaluation_method,monoLen:(it0.monotonicity||'').length})}`);
await p.screenshot({path:OUT+'cmp_page.png'});

log('\n===== E7 不回归 =====');
const other=await p.evaluate(()=>({
  cards:[...document.querySelectorAll('.ant-card-head-title')].map(x=>x.innerText.trim()),
  quadBlank:document.body.innerText.includes('|ρ|>0.8 建议合并'),
}));
log(`  同页卡片=${JSON.stringify(other.cards)}`);
log(`  因子相关性卡在位=${other.quadBlank}`);
const pan = await p.evaluate(async()=>{const r=await fetch('/api/panorama?code=sh.688502');return r.status;});
log(`  /api/panorama 其它调用方仍 200=${pan===200}（status=${pan}）`);
log(`  console errors=${errs.length} ${errs.length?'❌'+JSON.stringify(errs.slice(0,3)):'✅'}`);
await b.close();
fs.writeFileSync(OUT+'assert_308.txt',L.join('\n'));
console.log('\n取证完成');
