// DS-DEV-309 · 三个二级页签空页修复断言（E2~E5）
import { chromium } from 'playwright';
import fs from 'fs';
const OUT='/home/super/workbuddy/fusion-trade/data/dsdev309/';
fs.mkdirSync(OUT,{recursive:true});
const L=[]; const log=(s)=>{L.push(s);console.log(s);};
const MODS=[['看板',['市场总览','连板梯队','板块与自选','强势池','次新榜','板块资金流']],
            ['选股',['模型批次','批次对比与因子']],['实盘',['持仓','盈亏与风险','交易与监控']],
            ['回测验证',['回测绩效与参数','信号库','模拟盘']],['数据全景',['总览与调度','质检与新鲜度']],
            ['设置',['数据与质检','交易与风控','显示与交互']]];
const b=await chromium.launch();

const counts = (p) => p.evaluate(()=>({
  cards:document.querySelectorAll('.ant-card').length,
  tables:document.querySelectorAll('.ant-table').length,
  canvas:document.querySelectorAll('canvas').length,
  tabs:[...document.querySelectorAll('.nav-tabs .nav-tab')].map(x=>({t:x.textContent.trim(),active:x.getAttribute('aria-selected')==='true'})),
}));
const clickModule=async(p,name)=>{ await p.evaluate((n)=>{const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.trim().startsWith(n));x&&x.click();},name); await p.waitForTimeout(900); };
const clickTab=async(p,label)=>{ await p.evaluate((l)=>{const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(x=>x.textContent.trim()===l);t&&t.click();},label); await p.waitForTimeout(1500); };
// 高亮时序采样用：点击后不等满 1.5s（高亮 1.2s 会过期）
const clickTabFast=async(p,label)=>{ await p.evaluate((l)=>{const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(x=>x.textContent.trim()===l);t&&t.click();},label); await p.waitForTimeout(180); };

async function runPage(stripMetadata){
  const ctx=await b.newContext({viewport:{width:1600,height:1100}});
  const p=await ctx.newPage();
  const errs=[]; p.on('console',m=>{if(m.type()==='error')errs.push(m.text().slice(0,120));});
  p.on('pageerror',e=>errs.push(String(e).slice(0,120)));
  if(stripMetadata){
    await p.route('**/api/nav/modules', async (route)=>{
      const r=await route.fetch(); const j=await r.json();
      j.modules.forEach(m=>m.subs.forEach(s=>{delete s.anchor_sub; delete s.anchor_target;}));
      await route.fulfill({response:r, body:JSON.stringify(j)});
    });
  }
  await p.goto('http://localhost:8788/',{waitUntil:'networkidle'}); await p.waitForTimeout(1800);
  const res={};
  for(const [mod,subs] of MODS){
    await clickModule(p,mod);
    for(const s of subs){
      await clickTab(p,s);
      res[`${mod}/${s}`]=await counts(p);
    }
  }
  return {res, errs, ctx, p};
}

log('===== A：当前实现（后端注册表带定位元数据）=====');
const A=await runPage(false);
for(const [k,v] of Object.entries(A.res)) log(`  ${k}: cards=${v.cards} tables=${v.tables} canvas=${v.canvas} active=${v.tabs.filter(t=>t.active).map(t=>t.t).join(',')||'(无)'}`);

log('\n===== B：拦截去掉 anchor 元数据（=修复前行为对照）=====');
const B=await runPage(true);
for(const [k,v] of Object.entries(B.res)) log(`  ${k}: cards=${v.cards} tables=${v.tables} canvas=${v.canvas} active=${v.tabs.filter(t=>t.active).map(t=>t.t).join(',')||'(无)'}`);

log('\n===== E2/E3 逐页签：卡片数一致 + 区块与视口相交 + 高亮 =====');
const p=A.p;
const base=A.res['看板/板块与自选'];
const anchors={'强势池':'strongpool','次新榜':'newstocks','板块资金流':'sectorflow'};
const e2=[];
for(const [tab,target] of Object.entries(anchors)){
  await clickModule(p,'看板');
  // 点击前把容器滚回顶部，确保"滚动"确实发生
  await p.evaluate(()=>{const sc=[...document.querySelectorAll('div')].find(d=>d.scrollHeight>d.clientHeight+200 && d.querySelector('.ant-card')); if(sc) sc.scrollTop=0;});
  await p.waitForTimeout(300);
  await clickTabFast(p,tab);
  await p.waitForTimeout(120);
  const mid=await p.evaluate((tgt)=>{
    const el=document.querySelector(`[data-anchor="${tgt}"]`); if(!el) return null;
    const r=el.getBoundingClientRect();
    const sc=el.closest('div[style*="overflow"]');
    return {outline:getComputedStyle(el).outlineStyle+' '+getComputedStyle(el).outlineColor,
      top:Math.round(r.top), bottom:Math.round(r.bottom), vh:window.innerHeight,
      intersects:r.bottom>0 && r.top<window.innerHeight,
      cards:document.querySelectorAll('.ant-card').length,
      active:[...document.querySelectorAll('.nav-tabs .nav-tab')].filter(x=>x.getAttribute('aria-selected')==='true').map(x=>x.textContent.trim())};
  },target);
  await p.waitForTimeout(500);
  const late=await p.evaluate((tgt)=>getComputedStyle(document.querySelector(`[data-anchor="${tgt}"]`)).outlineStyle, target);
  await p.waitForTimeout(700);
  const after=await p.evaluate((tgt)=>({o:getComputedStyle(document.querySelector(`[data-anchor="${tgt}"]`)).outlineStyle, off:document.querySelector(`[data-anchor="${tgt}"]`).style.outlineOffset||''}), target);
  const ok = mid && mid.cards===base.cards && mid.intersects && mid.active.join()==='板块与自选' && mid.outline.startsWith('solid') && late==='solid' && after.o==='none';
  e2.push(ok);
  log(`  ${tab} → 目标=${target} 卡片=${mid?.cards}(基线 ${base.cards}) 相交=${mid?.intersects} (top=${mid?.top} vh=${mid?.vh})`);
  log(`      选中页签=${JSON.stringify(mid?.active)} · 高亮@0.35s=${mid?.outline} @0.95s=${late} → 1.85s 恢复 outline=${after.o} offset=${JSON.stringify(after.off)}  ⇒ ${ok?'PASS':'FAIL'}`);
}
log(`  E2+E3 三页签全部通过=${e2.every(Boolean)}`);
await p.screenshot({path:OUT+'anchor_highlight.png'});

log('\n===== E4 导航仍由注册表驱动 =====');
const nav = await p.evaluate(async()=>{const r=await fetch('/api/nav/modules');return r.json();});
const three=nav.modules.flatMap(m=>m.subs).filter(s=>['str','ns','sf'].includes(s.key));
log(`  接口三项=${JSON.stringify(three)}`);
const src=fs.readFileSync('src/components/layout/TopBar.tsx','utf8');
const hardcoded = /(str|ns|sf)\s*:\s*['"]?(strongpool|newstocks|sectorflow)/.test(src) || /(strongpool|newstocks|sectorflow)\s*:\s*['"]?(str|ns|sf)/.test(src);
log(`  TopBar 写死映射命中=${hardcoded}（期望 false）· 使用注册表字段 anchor_sub/anchor_target=${src.includes('anchor_sub')&&src.includes('anchor_target')}`);

log('\n===== E5 不回归（13 非锚子页 A/B 对照）=====');
let diff=0;
for(const k of Object.keys(A.res)){
  const label=k.split('/')[1];
  if(['强势池','次新榜','板块资金流'].includes(label)) continue;
  const a=A.res[k], bb=B.res[k];
  const same=a.cards===bb.cards&&a.tables===bb.tables&&a.canvas===bb.canvas;
  if(!same){diff++; log(`  ❌ ${k}: A=${JSON.stringify([a.cards,a.tables,a.canvas])} B=${JSON.stringify([bb.cards,bb.tables,bb.canvas])}`);}
}
log(`  13 子页 A/B 计数差异=${diff}（期望 0）`);
log(`  三锚页签修复前(B)=cards ${['强势池','次新榜','板块资金流'].map(s=>B.res['看板/'+s].cards).join('/')} → 修复后(A)=${['强势池','次新榜','板块资金流'].map(s=>A.res['看板/'+s].cards).join('/')}（基线板块与自选=${base.cards}）`);
log(`  console errors A=${A.errs.length} B=${B.errs.length}`);
await b.close();
fs.writeFileSync(OUT+'assert_309.txt',L.join('\n'));
console.log('\n取证完成');
