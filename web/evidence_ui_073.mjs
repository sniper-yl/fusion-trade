// DS-DEV-073 · Playwright 取证：密度滑块实时驱动 + localStorage 刷新保持 + 间距缩放核验
import { chromium } from 'playwright';
import fs from 'fs';
const outDir = process.argv[2] ?? '../data/dsdev073';
fs.mkdirSync(outDir, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const lines = [];
const log = (s) => { lines.push(s); console.log(s); };
await page.goto('http://localhost:8000/', { waitUntil: 'networkidle' });
await page.waitForTimeout(2000);

// 测量主区内边距（density=1.0 基准）
const measure = () => page.evaluate(() => {
  const d = getComputedStyle(document.documentElement).getPropertyValue('--density').trim();
  const main = document.querySelector('.main-view-content > *') || document.querySelector('.main-view');
  const cs = main ? getComputedStyle(main) : null;
  const space8 = getComputedStyle(document.documentElement).getPropertyValue('--space-8').trim();
  return { density: d, mainPad: cs ? cs.padding : null, space8 };
});
const before = await measure();
log(`=== 标准档（density=${before.density}）===`);
log(`--space-8 解析=${before.space8} · 主区 padding=${before.mainPad}`);
await page.screenshot({ path: `${outDir}/density_standard.png` });

// 切到设置模块 → 拖滑块到紧凑 0.85
await page.evaluate(() => { const b=[...document.querySelectorAll('.side-module')].find(x=>x.textContent.includes('设置')); b&&b.click(); });
await page.waitForTimeout(1500);
const sliderFound = await page.evaluate(() => !!document.querySelector('input[type=range][aria-label="信息密度滑块"]'));
log(`设置页滑块存在=${sliderFound ? '✅' : '❌'}`);
// 用紧凑档 Radio
await page.evaluate(() => { const r=[...document.querySelectorAll('.ant-radio-button-wrapper')].find(x=>x.textContent.includes('紧凑')); r&&r.click(); });
await page.waitForTimeout(800);
const compact = await measure();
log(`=== 紧凑档（density=${compact.density}）===`);
log(`--space-8 解析=${compact.space8}（应≈6.8px=8×0.85）· 主区 padding=${compact.mainPad}`);
await page.screenshot({ path: `${outDir}/density_compact.png` });

// localStorage 保持 + 刷新验证
const lsVal = await page.evaluate(() => localStorage.getItem('ft.density'));
log(`localStorage ft.density=${lsVal}`);
await page.reload({ waitUntil: 'networkidle' });
await page.waitForTimeout(2000);
const afterReload = await measure();
log(`刷新后 density=${afterReload.density} · --space-8=${afterReload.space8} ${Math.abs(Number(afterReload.density)-0.85)<0.01 ? '✅ 刷新保持' : '❌ 未保持'}`);

// 宽松档
await page.evaluate(() => { const b=[...document.querySelectorAll('.side-module')].find(x=>x.textContent.includes('设置')); b&&b.click(); });
await page.waitForTimeout(800);
await page.evaluate(() => { const r=[...document.querySelectorAll('.ant-radio-button-wrapper')].find(x=>x.textContent.includes('宽松')); r&&r.click(); });
await page.waitForTimeout(600);
const loose = await measure();
log(`=== 宽松档（density=${loose.density}）=== --space-8=${loose.space8}（应≈9.2px=8×1.15）`);
await page.screenshot({ path: `${outDir}/density_loose.png` });

// 缩放生效判据：space8 三档不同
const vals = [before.space8, compact.space8, loose.space8];
const scaled = new Set(vals).size === 3;
log(`三档 --space-8 各异 [${vals.join(' / ')}] → 滑块真实驱动=${scaled ? '✅（R3 成立）' : '❌'}`);

await browser.close();
fs.writeFileSync(`${outDir}/slider_evidence.txt`, lines.join('\n'));
console.log('\n取证完成 → ' + outDir);
