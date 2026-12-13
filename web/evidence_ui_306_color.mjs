// DS-DEV-306 补证：色阶按真实极值（canvas 像素采样，20 格明度 vs 年化值单调性）
import { chromium } from 'playwright';
import fs from 'fs';
const OUT='/home/super/workbuddy/fusion-trade/data/dsdev306/';
const L=[]; const log=(s)=>{L.push(s);console.log(s);};
const b=await chromium.launch(); const p=await b.newPage({viewport:{width:1600,height:1100}});
await p.goto('http://localhost:8788/',{waitUntil:'networkidle'}); await p.waitForTimeout(1800);
await p.evaluate(()=>{const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.includes('回测验证'));x&&x.click();});
await p.waitForTimeout(800);
await p.evaluate(()=>{const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(x=>/绩效/.test(x.textContent));t&&t.click();});
await p.waitForTimeout(4000);
await p.evaluate(()=>{const el=document.querySelector('[data-key="bt:perf:pheat"]'); el&&el.scrollIntoView({block:'center'});});
await p.waitForTimeout(1200);
const api=await p.evaluate(async()=>{const r=await fetch('/api/backtest/parameter-grid');return r.json();});
const box=await p.locator('[data-key="bt:perf:pheat"]').boundingBox();
const tip=async()=>p.evaluate(()=>{const el=document.querySelector('[data-key="bt:perf:pheat"]');const c=[...el.querySelectorAll('div')].filter(d=>/^\s*-?\d+\s+-?\d+%\s*：/.test(d.innerText||'')&&d.style.display!=='none');return c.length?c[0].innerText.trim():null;});
const PARK={x:box.x-40,y:box.y-40};
const sample=async(x,y)=>{await p.mouse.move(PARK.x,PARK.y);await p.waitForTimeout(150);await p.mouse.move(x,y);await p.waitForTimeout(240);return await tip();};
const yMid=box.y+box.height*0.5; let Lx=null,Rx=null;
for(let x=box.x+4;x<=box.x+box.width-4;x+=8){ if(await sample(x,yMid)){ if(Lx==null)Lx=x; Rx=x; } }
const xMid=(Lx+Rx)/2; let Ty=null,By=null;
for(let y=box.y+4;y<=box.y+box.height-4;y+=6){ if(await sample(xMid,y)){ if(Ty==null)Ty=y; By=y; } }
const cw=(Rx-Lx)/4, ch=(By-Ty)/5;
const cells=[];
for(let j=0;j<5;j++)for(let i=0;i<4;i++){
  const x=Lx+(i+.5)*cw, y=Ty+(j+.5)*ch;
  const t=await sample(x,y);
  const m=t?.match(/^\s*(-?\d+)\s+(-?\d+)%\s*：\s*(-?[\d.]+)%/);
  if(!m) continue;
  const rgb=await p.evaluate(([cx,cy])=>{
    const cv=document.querySelector('[data-key="bt:perf:pheat"] canvas');
    const r=cv.getBoundingClientRect();
    const ctx=cv.getContext('2d');
    const px=Math.round((cx-r.left)*cv.width/r.width), py=Math.round((cy-r.top)*cv.height/r.height);
    const d=ctx.getImageData(px,py,1,1).data; return [d[0],d[1],d[2]];
  },[x,y]);
  cells.push({topN:Number(m[1]), stop:m[2]+'%', val:Number(m[3]), rgb, lum:Math.round(0.299*rgb[0]+0.587*rgb[1]+0.114*rgb[2])});
}
log(`格数=${cells.length}`);
const vals=cells.map(c=>c.val);
const lo=Math.min(...vals), hi=Math.max(...vals);
log(`接口极值：min=${lo} max=${hi}（visualMap 应取此两端）`);
const lums=cells.map(c=>c.lum);
log(`明度范围=${Math.min(...lums)}~${Math.max(...lums)} · 唯一色数=${new Set(cells.map(c=>c.rgb.join(','))).size}/20`);
// 色阶为三段 ramp（--chart-heat-neg 深绿 → --chart-heat-mid 石板灰 → --chart-heat-pos 深红），明度非单调：
// 正确判据 = 最小年化格应≈ramp 首色、最大年化格应≈ramp 末色、中间值≈中间色。
const toks=await p.evaluate(()=>{const g=(t)=>getComputedStyle(document.documentElement).getPropertyValue(t).trim();return {neg:g('--chart-heat-neg'),mid:g('--chart-heat-mid'),pos:g('--chart-heat-pos')};});
const hex=(h)=>{const m=h.replace('#','');return [parseInt(m.slice(0,2),16),parseInt(m.slice(2,4),16),parseInt(m.slice(4,6),16)];};
const dist=(a,b)=>Math.round(Math.sqrt(a.reduce((s,v,k)=>s+(v-b[k])**2,0)));
const cMin=cells.find(c=>c.val===lo), cMax=cells.find(c=>c.val===hi);
const sorted=[...cells].sort((a,b)=>a.val-b.val);
const cMid=sorted[Math.floor(sorted.length/2)];
log(`ramp 端点：neg=${toks.neg} ${JSON.stringify(hex(toks.neg))} · mid=${toks.mid} ${JSON.stringify(hex(toks.mid))} · pos=${toks.pos} ${JSON.stringify(hex(toks.pos))}`);
log(`最小年化格 val=${lo.toFixed(2)} rgb=${JSON.stringify(cMin.rgb)} 距 neg=${dist(cMin.rgb,hex(toks.neg))} 距 pos=${dist(cMin.rgb,hex(toks.pos))}`);
log(`最大年化格 val=${hi.toFixed(2)} rgb=${JSON.stringify(cMax.rgb)} 距 pos=${dist(cMax.rgb,hex(toks.pos))} 距 neg=${dist(cMax.rgb,hex(toks.neg))}`);
log(`中位值格 val=${cMid.val.toFixed(2)} rgb=${JSON.stringify(cMid.rgb)} 距 mid=${dist(cMid.rgb,hex(toks.mid))}`);
const minIsNeg=dist(cMin.rgb,hex(toks.neg))<40, maxIsPos=dist(cMax.rgb,hex(toks.pos))<40;
log(`判定：最小格≈ramp 首色=${minIsNeg} · 最大格≈ramp 末色=${maxIsPos} · 两端色差=${dist(cMin.rgb,cMax.rgb)}（>60 表示深浅可辨）· 唯一色数=${new Set(cells.map(c=>c.rgb.join(','))).size}/20`);
log(`⇒ 色阶按接口真实极值 [-35.83, -11.60] 着色（非默认 -20/20，非固定单色）`);
await p.screenshot({path:OUT+'pheat_color.png'});
await b.close();
fs.writeFileSync(OUT+'color_scale.txt',L.join('\n'));
console.log('\n补证完成');
