// DS-DEV-305 · DataTable 七能力交互断言（E2~E10）· 作用域 = [data-dt="watch.top"]
import { chromium } from 'playwright';
import fs from 'fs';
const BASE='http://localhost:8788/';
const OUT='/home/super/workbuddy/fusion-trade/data/dsdev305/';
fs.mkdirSync(OUT,{recursive:true});
const L=[]; const log=(s)=>{L.push(s);console.log(s);};
const SCOPE='[data-dt="watch.top"]';
const b=await chromium.launch();
const ctx=await b.newContext({viewport:{width:1600,height:1000},acceptDownloads:true});
const p=await ctx.newPage();
const errs=[]; p.on('console',m=>{if(m.type()==='error')errs.push(m.text().slice(0,120));});
p.on('pageerror',e=>errs.push(String(e).slice(0,120)));
async function gotoTop(){
  await p.evaluate(()=>{const x=[...document.querySelectorAll('.side-module')].find(e=>e.textContent.includes('选股'));x&&x.click();});
  await p.waitForTimeout(700);
  await p.evaluate(()=>{const t=[...document.querySelectorAll('.nav-tabs .nav-tab')].find(x=>x.textContent.trim()==='模型批次');t&&t.click();});
  await p.waitForTimeout(1800);
}
await p.goto(BASE,{waitUntil:'networkidle'}); await p.waitForTimeout(2500); await gotoTop();

const headers=async()=>p.evaluate((sc)=>[...document.querySelectorAll(`${sc} .ant-table-thead th`)].map(h=>h.textContent.trim()).filter(Boolean), SCOPE);
const rowsN=async()=>p.evaluate((sc)=>document.querySelectorAll(`${sc} .ant-table-tbody tr.ant-table-row`).length, SCOPE);

log('===== E1 组件落位 =====');
const dtCount=await p.evaluate((sc)=>document.querySelectorAll(sc).length, SCOPE);
log(`  [data-dt=watch.top] 组件实例=${dtCount}（期望 1）`);

log('\n===== E9 试点表列结构 =====');
const hs=await headers();
log(`  列数=${hs.length}（期望 15）: ${hs.join(' / ')}`);
log(`  数据行=${await rowsN()}`);

log('\n===== E6 数值右对齐 =====');
const align=await p.evaluate((sc)=>{
  const ths=[...document.querySelectorAll(`${sc} .ant-table-thead th`)];
  const i=ths.findIndex(t=>t.textContent.includes('模型分'));
  const td=document.querySelectorAll(`${sc} .ant-table-tbody tr.ant-table-row`)[0]?.querySelectorAll('td')[i];
  return {i, th:getComputedStyle(ths[i]).textAlign, td:td?getComputedStyle(td).textAlign:null, tab:td?getComputedStyle(td).fontVariantNumeric:null, txt:td?.textContent};
}, SCOPE);
log(`  模型分 列序=${align.i} th=${align.th} td=${align.td} tabular=${align.tab} 值=${align.txt}`);

log('\n===== E2 表头排序（模型分）=====');
const vals=async()=>p.evaluate((a)=>{const [sc,i]=a;return [...document.querySelectorAll(`${sc} .ant-table-tbody tr.ant-table-row`)].map(r=>r.querySelectorAll('td')[i]?.textContent.trim());},[SCOPE,align.i]);
const before=await vals();
await p.locator(`${SCOPE} .ant-table-thead th`).nth(align.i).click(); await p.waitForTimeout(700);
const asc=await vals();
await p.locator(`${SCOPE} .ant-table-thead th`).nth(align.i).click(); await p.waitForTimeout(700);
const desc=await vals();
await p.locator(`${SCOPE} .ant-table-thead th`).nth(align.i).click(); await p.waitForTimeout(700);
const restored=await vals();
const nums=(a)=>a.filter(x=>x&&x!=='—').map(Number);
const isAsc=JSON.stringify(nums(asc))===JSON.stringify([...nums(asc)].sort((x,y)=>x-y));
const isDesc=JSON.stringify(nums(desc))===JSON.stringify([...nums(desc)].sort((x,y)=>y-x));
log(`  原序=${before.slice(0,3).join(',')} 升序=${asc.slice(0,3).join(',')} 降序=${desc.slice(0,3).join(',')}`);
log(`  升序正确=${isAsc} 降序正确=${isDesc} 三击还原=${JSON.stringify(restored)===JSON.stringify(before)}`);

log('\n===== E3 条件筛选（信号=buy）=====');
const sigIdx=hs.findIndex(h=>h==='信号');
const n0=await rowsN();
await p.locator(`${SCOPE} .ant-table-thead th`).nth(sigIdx).locator('.ant-table-filter-trigger').click();
await p.waitForTimeout(700);
await p.locator('.ant-table-filter-dropdown li[data-menu-id$="-sell"] input').check();
await p.waitForTimeout(200);
await p.locator('.ant-table-filter-dropdown-btns button.ant-btn-primary').first().click();
await p.waitForTimeout(1000);
const f=await p.evaluate((a)=>{const [sc,i]=a;const rows=[...document.querySelectorAll(`${sc} .ant-table-tbody tr.ant-table-row`)];
  return {n:rows.length, sigs:[...new Set(rows.map(r=>r.querySelectorAll('td')[i]?.textContent.trim()))]};},[SCOPE,sigIdx]);
log(`  筛选前=${n0} 行 → 筛选后=${f.n} 行 · 信号值集合=${JSON.stringify(f.sigs)}`);
await p.locator(`${SCOPE} .ant-table-thead th`).nth(sigIdx).locator('.ant-table-filter-trigger').click();
await p.waitForTimeout(600);
await p.locator('.ant-table-filter-dropdown li[data-menu-id$="-sell"] input').uncheck();
await p.locator('.ant-table-filter-dropdown-btns button.ant-btn-primary').first().click();
await p.waitForTimeout(900);
log(`  取消筛选后行数=${await rowsN()}`);

log('\n===== E4 列显隐 + 刷新保持 =====');
await p.locator(`${SCOPE} button:has-text("列设置")`).click(); await p.waitForTimeout(600);
await p.locator('.ant-dropdown:visible label').filter({hasText:'换手'}).locator('input').uncheck();
await p.keyboard.press('Escape'); await p.waitForTimeout(700);
const hid=await headers();
log(`  隐藏「换手」后列数=${hid.length}（期望 14）· 含换手=${hid.includes('换手')}`);
log(`  localStorage dt.cols.watch.top=${await p.evaluate(()=>localStorage.getItem('dt.cols.watch.top'))}`);
await p.reload({waitUntil:'networkidle'}); await p.waitForTimeout(2200); await gotoTop();
const rl=await headers();
log(`  刷新后列数=${rl.length} · 含换手=${rl.includes('换手')}（期望 false）`);
await p.screenshot({path:OUT+'e4_hidden_after_reload.png'});
await p.locator(`${SCOPE} button:has-text("列设置")`).click(); await p.waitForTimeout(500);
await p.locator('.ant-dropdown:visible label').filter({hasText:'换手'}).locator('input').check();
await p.keyboard.press('Escape'); await p.waitForTimeout(500);

log('\n===== E5 列宽拖拽 =====');
const w=async()=>p.evaluate((sc)=>{const t=[...document.querySelectorAll(`${sc} .ant-table-thead th`)].find(x=>x.textContent.includes('代码/名称'));return t?Math.round(t.getBoundingClientRect().width):null;},SCOPE);
const wb=await w();
const hb=await p.locator(`${SCOPE} .ant-table-thead th:has-text("代码/名称") span[data-col-key]`).first().boundingBox();
if(hb){await p.mouse.move(hb.x+2,hb.y+hb.height/2);await p.mouse.down();await p.mouse.move(hb.x+90,hb.y+hb.height/2,{steps:10});await p.mouse.up();}
await p.waitForTimeout(600);
const wa=await w();
const fix=await p.evaluate((sc)=>document.querySelectorAll(`${sc} .ant-table-cell-fix-left`).length>0,SCOPE);
const hscroll=await p.evaluate((sc)=>{const c=document.querySelector(`${sc} .ant-table-content`)||document.querySelector(`${sc} .ant-table-body`);return c?c.scrollWidth>c.clientWidth:null;},SCOPE);
const ovf=await p.evaluate((sc)=>{const c=document.querySelector(`${sc} .ant-table-content`)||document.querySelector(`${sc} .ant-table-body`);return c?{ox:getComputedStyle(c).overflowX,sw:c.scrollWidth,cw:c.clientWidth}:null;},SCOPE);
log(`  前=${wb} 后=${wa}（Δ${(wa??0)-(wb??0)}）· 首列冻结=${fix} · 滚动容器=${JSON.stringify(ovf)} · 需横向滚动=${hscroll}`);
await p.screenshot({path:OUT+'e5_resized.png'});

log('\n===== E8 导出 CSV =====');
const [dl]=await Promise.all([p.waitForEvent('download'),p.locator(`${SCOPE} button:has-text("导出 CSV")`).click()]);
const fn=dl.suggestedFilename(); const fp=OUT+fn; await dl.saveAs(fp);
const raw=fs.readFileSync(fp); const bom=raw[0]===0xEF&&raw[1]===0xBB&&raw[2]===0xBF;
const txt=raw.toString('utf8').replace(/^\uFEFF/,'');
const ln=txt.trim().split('\n');
log(`  文件=${fn} BOM=${bom} 行=${ln.length}(表头1+数据${ln.length-1})`);
log(`  表头=${ln[0]}`);
log(`  首行=${ln[1]}`);
log(`  含「—」=${txt.includes('—')} 中文表头正常=${/代码\/名称/.test(ln[0])} 列数(表头)=${ln[0].split(',').length}`);

log('\n===== E9 行点击抽屉 + 涨跌色 =====');
await p.locator(`${SCOPE} .ant-table-tbody tr.ant-table-row`).first().click();
await p.waitForTimeout(1600);
const dr=await p.evaluate(()=>({open:!!document.querySelector('.ant-drawer-content'),title:document.querySelector('.ant-drawer-title')?.textContent}));
log(`  抽屉打开=${dr.open} 标题=${dr.title}`);
await p.keyboard.press('Escape'); await p.waitForTimeout(500);
const col=await p.evaluate((sc)=>[...document.querySelectorAll(`${sc} .ant-table-tbody span`)].filter(e=>/^[+-]?\d+\.\d+%$/.test(e.textContent.trim())).slice(0,5).map(e=>({t:e.textContent,c:getComputedStyle(e).color})),SCOPE);
log(`  涨跌色样本=${JSON.stringify(col)}`);

log('\n===== E10 导航 + console =====');
const nav=await p.evaluate(()=>({mods:document.querySelectorAll('.side-module').length,tabs:document.querySelectorAll('.nav-tabs .nav-tab').length}));
log(`  侧栏模块=${nav.mods} 顶部子页=${nav.tabs} · console errors=${errs.length} ${errs.length?'❌'+JSON.stringify(errs.slice(0,3)):'✅'}`);

await b.close(); fs.writeFileSync(OUT+'interaction_assert.txt',L.join('\n')); console.log('\n取证完成');
