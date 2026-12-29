// DS-DEV-305R 回归：PM 在 v1 亲跑的 12 项交互（改动 scroll.x/wrapper 后复验）
import { chromium } from 'playwright';
import fs from 'fs';
const OUT='/home/super/workbuddy/fusion-trade/data/dsdev305r/';
fs.mkdirSync(OUT,{recursive:true});
const L=[]; const log=(s)=>{L.push(s);console.log(s);};
const b=await chromium.launch();
const ctx=await b.newContext({viewport:{width:1600,height:1100},acceptDownloads:true});
const p=await ctx.newPage();
const errs=[]; p.on('console',m=>{if(m.type()==='error')errs.push(m.text().slice(0,120));});
p.on('pageerror',e=>errs.push(String(e).slice(0,120)));
await p.goto('http://localhost:8788/',{waitUntil:'networkidle'}); await p.waitForTimeout(1800);
await p.evaluate(()=>{const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.trim().startsWith('选股'));x&&x.click();});
await p.waitForTimeout(800);
await p.evaluate(()=>{const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(e=>e.textContent.trim()==='模型批次');t&&t.click();});
await p.waitForTimeout(3500);
const R=()=>p.evaluate(()=>{const r=document.querySelector('[data-dt="watch.top"]');return{
  heads:[...r.querySelectorAll('.ant-table-thead th')].map(t=>t.innerText.trim()).filter(Boolean),
  rows:[...r.querySelectorAll('.ant-table-tbody tr.ant-table-row')].map(tr=>[...tr.querySelectorAll('td')].map(td=>td.innerText.trim())),
  cols:r.querySelectorAll('.ant-table-thead th').length, pagination:!!r.querySelector('.ant-pagination'),
};});
const head=(name)=>p.evaluate((n)=>{const th=[...document.querySelectorAll('[data-dt="watch.top"] .ant-table-thead th')].find(t=>t.innerText.includes(n)); th.querySelector('.ant-table-column-sorters')?.click();},name);
const v0=await R();
log(`① 列数=${v0.cols} · 列名=${JSON.stringify(v0.heads)}（15 列，列名列序不变）`);
log(`② 分页在位=${v0.pagination} · 首屏行数=${v0.rows.length}`);

log('\n③ 排序（模型分）');
const score=(rows)=>rows.map(r=>r[6]);
const orig=score(v0.rows);
await head('模型分'); await p.waitForTimeout(600); const asc=score((await R()).rows);
await head('模型分'); await p.waitForTimeout(600); const desc=score((await R()).rows);
await head('模型分'); await p.waitForTimeout(600); const back=score((await R()).rows);
const num=s=>Number(String(s).replace(/[^\d.\-]/g,''));
const ascOk=asc.map(num).every((v,i,a)=>i===0||a[i-1]<=v);
const descOk=desc.map(num).every((v,i,a)=>i===0||a[i-1]>=v);
log(`  升序单调=${ascOk} 降序单调=${descOk} 三击还原=${JSON.stringify(back)===JSON.stringify(orig)} · 首3升=${JSON.stringify(asc.slice(0,3))}`);

log('\n④ 筛选（信号=卖出 → 0 行 → 取消恢复）');
await p.evaluate(()=>{const th=[...document.querySelectorAll('[data-dt="watch.top"] .ant-table-thead th')].find(t=>t.innerText.includes('信号')); th.querySelector('.ant-table-filter-trigger').click();});
await p.waitForTimeout(500);
await p.evaluate(()=>{const li=[...document.querySelectorAll('li.ant-dropdown-menu-item')].find(x=>x.innerText.trim()==='卖出'); li?.querySelector('input')?.click();});
await p.waitForTimeout(300);
await p.evaluate(()=>{document.querySelector('.ant-table-filter-dropdown-btns button.ant-btn-primary').click();});
await p.waitForTimeout(700);
const filtered=(await R()).rows.length;
await p.evaluate(()=>{const th=[...document.querySelectorAll('[data-dt="watch.top"] .ant-table-thead th')].find(t=>t.innerText.includes('信号')); th.querySelector('.ant-table-filter-trigger').click();});
await p.waitForTimeout(400);
await p.evaluate(()=>{const li=[...document.querySelectorAll('li.ant-dropdown-menu-item')].find(x=>x.innerText.trim()==='卖出'); li?.querySelector('input')?.click(); document.querySelector('.ant-table-filter-dropdown-btns button.ant-btn-primary').click();});
await p.waitForTimeout(700);
const restored=(await R()).rows.length;
log(`  选「卖出」后行数=${filtered}（当前全买入→0）· 取消后行数=${restored}（=20）`);

log('\n⑤ 列显隐 + 刷新保持');
await p.evaluate(()=>{const btns=[...document.querySelectorAll('[data-dt="watch.top"] button')]; btns.find(b=>b.innerText.includes('列设置')).click();});
await p.waitForTimeout(400);
await p.evaluate(()=>{const lab=[...document.querySelectorAll('.ant-dropdown label')].find(l=>l.innerText.trim()==='换手'); lab?.querySelector('input')?.click();});
await p.waitForTimeout(600);
const colsAfter=(await R()).cols;
const ls=await p.evaluate(()=>localStorage.getItem('dt.cols.watch.top'));
log(`  隐藏「换手」后列数=${colsAfter} · localStorage=${ls}`);
await p.reload({waitUntil:'networkidle'}); await p.waitForTimeout(1500);
await p.evaluate(()=>{const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.trim().startsWith('选股'));x&&x.click();});
await p.waitForTimeout(800);
await p.evaluate(()=>{const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(e=>e.textContent.trim()==='模型批次');t&&t.click();});
await p.waitForTimeout(3000);
const afterReload=await R();
log(`  刷新后列数=${afterReload.cols} · 含换手=${afterReload.heads.some(h=>h.includes('换手'))}（期望 false）`);
// 恢复显示
await p.evaluate(()=>{const btns=[...document.querySelectorAll('[data-dt="watch.top"] button')]; btns.find(b=>b.innerText.includes('列设置')).click();});
await p.waitForTimeout(400);
await p.evaluate(()=>{const lab=[...document.querySelectorAll('.ant-dropdown label')].find(l=>l.innerText.trim()==='换手'); lab?.querySelector('input')?.click();});
await p.waitForTimeout(500);

log('\n⑥ 列宽拖拽（代码/名称列）');
const w0=await p.evaluate(()=>{const th=[...document.querySelectorAll('[data-dt="watch.top"] .ant-table-thead th')].find(t=>t.innerText.includes('代码/名称'));return th.getBoundingClientRect().width;});
const hb=await p.evaluate(()=>{const th=[...document.querySelectorAll('[data-dt="watch.top"] .ant-table-thead th')].find(t=>t.innerText.includes('代码/名称'));const r=th.getBoundingClientRect();return {x:r.right-3,y:r.top+r.height/2};});
await p.mouse.move(hb.x,hb.y); await p.mouse.down(); await p.mouse.move(hb.x+100,hb.y,{steps:8}); await p.mouse.up();
await p.waitForTimeout(500);
const w1=await p.evaluate(()=>{const th=[...document.querySelectorAll('[data-dt="watch.top"] .ant-table-thead th')].find(t=>t.innerText.includes('代码/名称'));return th.getBoundingClientRect().width;});
log(`  列宽 ${Math.round(w0)} → ${Math.round(w1)}（期望 +≈100）`);

log('\n⑦ 数值右对齐 + 等宽数字');
const align=await p.evaluate(()=>{const th=[...document.querySelectorAll('[data-dt="watch.top"] .ant-table-thead th')].find(t=>t.innerText.includes('模型分'));const td=[...document.querySelectorAll('[data-dt="watch.top"] .ant-table-tbody tr.ant-table-row td')][6];return {th:getComputedStyle(th).textAlign, td:getComputedStyle(td).textAlign, fv:getComputedStyle(td).fontVariantNumeric};});
log(`  th=${align.th} td=${align.td} font-variant=${align.fv}`);

log('\n⑧ 导出 CSV');
const [dl]=await Promise.all([p.waitForEvent('download'), p.evaluate(()=>{[...document.querySelectorAll('[data-dt="watch.top"] button')].find(b=>b.innerText.includes('导出')).click();})]);
const path=OUT+'regress_export.csv'; await dl.saveAs(path);
const buf=fs.readFileSync(path); const txt=buf.toString('utf8');
log(`  文件=${dl.suggestedFilename()} · BOM=${buf[0]===0xEF&&buf[1]===0xBB&&buf[2]===0xBF} · 行数=${txt.trim().split('\n').length} · 含「—」=${txt.includes('—')} · 表头列数=${txt.split('\n')[0].replace(/^\uFEFF/,'').split(',').length}`);

log('\n⑨ 行点击 → 个股抽屉');
await p.evaluate(()=>{document.querySelector('[data-dt="watch.top"] .ant-table-tbody tr.ant-table-row').click();});
await p.waitForTimeout(1200);
const drawer=await p.evaluate(()=>document.querySelector('.ant-drawer-content')?.innerText.replace(/\s+/g,' ').slice(0,80)||null);
log(`  抽屉=${drawer ?? '未打开 ❌'}`);

log(`\n⑩ console errors=${errs.length} ${errs.length?'❌'+JSON.stringify(errs.slice(0,3)):'✅'}`);
await p.screenshot({path:OUT+'regress_305r.png'});
await b.close();
fs.writeFileSync(OUT+'assert_305r_regress.txt',L.join('\n'));
console.log('\n回归取证完成');
