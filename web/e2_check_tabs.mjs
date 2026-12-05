// DS-DEV-057 E6 · 其他页签抽查（盯盘/数据页可渲染无新增报错）
import { chromium } from 'playwright';
import fs from 'fs';
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const errors = [];
page.on('pageerror', e => errors.push('pageerror: ' + e.message));
page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text().slice(0, 160)); });
await page.goto('http://localhost:8000/', { waitUntil: 'networkidle' });
await page.waitForTimeout(1000);
const out = [];
for (const name of ['盯盘', '数据']) {
  await page.getByRole('tab', { name: new RegExp(name) }).click();
  await page.waitForTimeout(1500);
  const bodyVisible = await page.evaluate(() => document.body.innerText.length > 50);
  out.push(`${name}页: 渲染=${bodyVisible ? 'OK' : 'EMPTY'}`);
}
fs.writeFileSync('/home/super/workbuddy/fusion-trade/data/dsdev057/e6_tabs_check.txt',
  out.join('\n') + '\n页脚错误（新增）: ' + (errors.length ? '\n' + errors.join('\n') : '无') + '\n');
console.log(out.join('\n'), '| JS错误:', errors.length ? errors.slice(0,5) : '无');
await browser.close();
