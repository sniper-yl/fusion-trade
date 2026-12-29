// DS-DEV-306 · pheat 接线断言（E1~E7）——以 tooltip 逐格读真实渲染值对拍接口
import { chromium } from 'playwright';
import fs from 'fs';
const BASE='http://localhost:8788/';
const OUT='/home/super/workbuddy/fusion-trade/data/dsdev306/';
fs.mkdirSync(OUT,{recursive:true});
const L=[]; const log=(s)=>{L.push(s);console.log(s);};
const b=await chromium.launch();
const p=await b.newPage({viewport:{width:1600,height:1100}});
const errs=[]; const reqs=[]; const resps=[];
p.on('console',m=>{if(m.type()==='error')errs.push(m.text().slice(0,140));});
p.on('pageerror',e=>errs.push(String(e).slice(0,140)));
p.on('request',r=>{ if(r.url().includes('parameter-grid')) reqs.push(r.url()); });
p.on('response',r=>{ if(r.url().includes('parameter-grid')) resps.push(r.status()); });

await p.goto(BASE,{waitUntil:'networkidle'}); await p.waitForTimeout(2000);
await p.evaluate(()=>{const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.includes('验证'));x&&x.click();});
await p.waitForTimeout(800);
await p.evaluate(()=>{const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(x=>/绩效/.test(x.textContent));t&&t.click();});
await p.waitForTimeout(4000);
await p.evaluate(()=>{const el=document.querySelector('[data-key="bt:perf:pheat"]'); el&&el.scrollIntoView({block:'center'});});
await p.waitForTimeout(1200);

const api = await p.evaluate(async()=>{ const r=await fetch('/api/backtest/parameter-grid'); return r.json(); });
const box = await p.locator('[data-key="bt:perf:pheat"]').boundingBox();

// 读当前 tooltip 文本（可见且形如「15 -4%：-15.7%」）
const tip = async () => p.evaluate(()=>{
  const el=document.querySelector('[data-key="bt:perf:pheat"]');
  const cand=[...el.querySelectorAll('div')].filter(d=>/^\s*-?\d+\s+-?\d+%\s*：/.test(d.innerText||'') && d.style.display!=='none');
  return cand.length?cand[0].innerText.trim():null;
});
// 先移到图外等 tooltip 收起（hideDelay=100ms），再采样，避免读到上一格残留文本
const PARK = { x: box.x - 40, y: box.y - 40 };
const sample = async (x, y) => { await p.mouse.move(PARK.x, PARK.y); await p.waitForTimeout(150); await p.mouse.move(x, y); await p.waitForTimeout(260); return await tip(); };
const hasTip = async (x, y) => !!(await sample(x, y));

log('===== E1 接线 =====');
log(`  请求 /api/backtest/parameter-grid: ${reqs.length} 次 · 响应码=${JSON.stringify(resps)} · available=${api.available} count=${api.count}`);

log('\n===== E2/E3 绘图区定位 + 逐格对拍 =====');
// 横向扫描定绘图区左右
const yMid = box.y + box.height*0.5;
let Lx=null,Rx=null;
for(let x=box.x+4; x<=box.x+box.width-4; x+=8){ if(await hasTip(x,yMid)){ if(Lx==null)Lx=x; Rx=x; } }
const xMid = (Lx+Rx)/2;
let Ty=null,By=null;
for(let y=box.y+4; y<=box.y+box.height-4; y+=6){ if(await hasTip(xMid,y)){ if(Ty==null)Ty=y; By=y; } }
log(`  绘图区 x∈[${Lx.toFixed(0)},${Rx.toFixed(0)}] y∈[${Ty.toFixed(0)},${By.toFixed(0)}]`);

const stops = api.x_axis_labels; const topNs = (api.y_axis||[]).map(String);
const cw=(Rx-Lx)/stops.length, ch=(By-Ty)/topNs.length;
let ok=0, bad=[], seen=[];
for(let j=0;j<topNs.length;j++){           // j: 自顶向下
  const y = Ty + (j+0.5)*ch;
  for(let i=0;i<stops.length;i++){         // i: 自左向右
    const x = Lx + (i+0.5)*cw;
    const t = await sample(x, y);
    seen.push({i,j,t});
    if(!t){ bad.push({i,j,t:null}); continue; }
    const m = t.match(/^\s*(-?\d+)\s+(-?\d+)%\s*：\s*(-?[\d.]+)%/);
    const it = api.items.find((k)=>String(k.top_n)===m?.[1] && `${k.stop_loss_pct}%`===`${m?.[2]}%`);
    if(it && Math.abs(Number(it.annual_return_pct)-Number(m[3]))<1e-6) ok++; else bad.push({i,j,t});
  }
}
log(`  格数=${seen.filter(s=>s.t).length}/${api.count} · 逐格与接口一致=${ok}/${api.count} ${bad.length?'不一致='+JSON.stringify(bad.slice(0,4)):''}`);
const lab=(s)=>{const m=s?.t?.match(/^\s*(-?\d+)\s+(-?\d+)%/);return m?{topN:m[1],stop:m[2]+'%'}:null;};
const bl=seen.find(s=>s.j===topNs.length-1&&s.i===0), br=seen.find(s=>s.j===topNs.length-1&&s.i===stops.length-1);
const tl=seen.find(s=>s.j===0&&s.i===0), tr=seen.find(s=>s.j===0&&s.i===stops.length-1);
const eq=(a,b)=>!!a&&!!b&&a.topN===b.topN&&a.stop===b.stop;
const okBL=eq(lab(bl),{topN:topNs[0],stop:stops[0]}), okBR=eq(lab(br),{topN:topNs[0],stop:stops[stops.length-1]});
const okTL=eq(lab(tl),{topN:topNs[topNs.length-1],stop:stops[0]}), okTR=eq(lab(tr),{topN:topNs[topNs.length-1],stop:stops[stops.length-1]});
log(`  四角映射：左下=${JSON.stringify(lab(bl))} 期望{topN:${topNs[0]},stop:${stops[0]}} ${okBL?'✅':'❌'} · 右下=${JSON.stringify(lab(br))} 期望{topN:${topNs[0]},stop:${stops[stops.length-1]}} ${okBR?'✅':'❌'}`);
log(`  四角映射：左上=${JSON.stringify(lab(tl))} 期望{topN:${topNs[topNs.length-1]},stop:${stops[0]}} ${okTL?'✅':'❌'} · 右上=${JSON.stringify(lab(tr))} 期望{topN:${topNs[topNs.length-1]},stop:${stops[stops.length-1]}} ${okTR?'✅':'❌'}`);
log(`  x 轴=止损线 自左向右 ${JSON.stringify(stops)}（接口 ${JSON.stringify(api.x_axis_labels)}）· y 轴=topN 自下向上 ${JSON.stringify(topNs)}（接口 ${JSON.stringify((api.y_axis||[]).map(String))}）`);

log('\n===== E4 点击切片 → 明细弹窗 =====');
const ci=2, cj=1;  // 点 (i=2, j=1) 这一格，按实际 tooltip 标签反查接口 item
const cx = Lx + (ci+0.5)*cw, cy = Ty + (cj+0.5)*ch;
const expectTip = await sample(cx,cy);
const lab0 = lab({t:expectTip});
await p.mouse.click(cx,cy); await p.waitForTimeout(1500);
const modal = await p.evaluate(()=>{const m=document.querySelector('.ant-drawer-content');return m?m.innerText.replace(/\s+/g,' '):null;});
log(`  点击格 tooltip=「${expectTip}」（topN=${lab0?.topN} 止损=${lab0?.stop}）`);
log(`  抽屉内容=${modal ?? '未弹出 ❌'}`);
const exp = api.items.find(k=>String(k.top_n)===lab0?.topN && `${k.stop_loss_pct}%`===lab0?.stop);
const f2=(v)=>Number(v).toFixed(2);
const checks = exp ? [
  ['topN='+exp.top_n, modal?.includes(`topN=${exp.top_n}`)],
  ['止损 '+exp.stop_loss_pct+'%', modal?.includes(`止损线 ${exp.stop_loss_pct}%`)],
  ['年化 '+f2(exp.annual_return_pct)+'%', modal?.includes(f2(exp.annual_return_pct)+'%')],
  ['最大回撤 '+(exp.max_drawdown*100).toFixed(1)+'%', modal?.includes((exp.max_drawdown*100).toFixed(1)+'%')],
  ['夏普 '+Number(exp.sharpe).toFixed(3), modal?.includes(Number(exp.sharpe).toFixed(3))],
  ['笔数 '+exp.n_trades, modal?.includes(`笔数 ${exp.n_trades}`)],
  ['触发止损 '+exp.n_stop_loss_trades, modal?.includes(`触发止损笔数 ${exp.n_stop_loss_trades}`)],
  ['窗口 '+api.start, modal?.includes(api.start)&&modal?.includes(api.end)],
] : [];
log(`  字段对拍=${checks.map(([k,v])=>`${k}:${v?'✅':'❌'}`).join(' · ')}`);
log(`  接口该格原值=${JSON.stringify(exp)}`);
await p.screenshot({path:OUT+'pheat_click.png'});
await p.keyboard.press('Escape'); await p.waitForTimeout(400);

log('\n===== E5 如实口径 =====');
const txt = await p.evaluate(()=>document.body.innerText);
log(`  含 verification_status「${api.verification_status}」=${txt.includes(api.verification_status)}`);
log(`  含 caveat 片段「${String(api.caveat).slice(0,40)}」=${!!api.caveat && txt.includes(String(api.caveat).slice(0,40))}`);
log(`  含统计窗口 ${api.start} ~ ${api.end}=${txt.includes(api.start)&&txt.includes(api.end)} · 含格数 ${api.count}=${txt.includes(String(api.count))}`);
const proto=['样本外 2025-06','过拟合检验','最优 topN=10','14.1%','82%','2025-06'].filter(x=>txt.includes(x));
log(`  原型示意文案命中=${JSON.stringify(proto)}（期望 []）`);

log('\n===== E6 空态文案 =====');
log(`  全站「当前无端点」=${txt.includes('当前无端点')}（期望 false）· 「参数扫描数据不可用」空态文案在位=${txt.includes('参数扫描数据不可用')}（仅 available=false 时出现）`);

log('\n===== E7 不回归 =====');
const other = await p.evaluate(()=>{
  const g=(k)=>{const el=document.querySelector(`[data-key="${k}"]`);return el?{empty:el.getAttribute('data-empty'),canvas:el.querySelectorAll('canvas').length}:null;};
  return {curve:g('bt:perf:curve'), mheat:g('bt:perf:mheat'), stats:document.body.innerText.includes('年化收益')};
});
log(`  curve=${JSON.stringify(other.curve)} · mheat=${JSON.stringify(other.mheat)} · 8 统计卡（含年化收益）=${other.stats}`);
log(`  console errors=${errs.length} ${errs.length?'❌'+JSON.stringify(errs.slice(0,3)):'✅'}`);
await p.screenshot({path:OUT+'perf_page.png'});
await b.close();
fs.writeFileSync(OUT+'pheat_assert.txt',L.join('\n'));
console.log('\n取证完成');
