// DS-DE-287 · siglib 子页 Playwright 实测（截图 + 文案快照）
// 前置：uvicorn web.server:app 已启动于 127.0.0.1:8788
// 用法：node scripts/dsde287/siglib_shot.mjs
import { chromium } from '../../web/node_modules/playwright/index.mjs';
import { writeFileSync } from 'node:fs';

const OUT = new URL('../../data/dsde287/', import.meta.url).pathname;

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', (e) => errors.push(String(e)));

await page.goto('http://127.0.0.1:8789/', { waitUntil: 'networkidle' });
// 进回测模块 → siglib 子页
await page.click('.side-module:has-text("回测")', { timeout: 15000 }).catch(() => {});
await page.click('text=信号库', { timeout: 15000 });
await page.waitForTimeout(2500);

const text = await page.evaluate(() => document.body.innerText);
writeFileSync(OUT + 'siglib_text.txt', text, 'utf-8');
await page.screenshot({ path: OUT + 'siglib.png', fullPage: false });
console.log('console errors:', errors.length ? errors : '0');
console.log('siglib 文案含命中率KPI:', ['5日命中率', '平均5日收益', '卖出正确率', '卖飞率'].every((k) => text.includes(k)));
console.log('siglib 文案含台账实算列:', ['信号价', '现价', '5日收益', '数据不足'].every((k) => text.includes(k)));
console.log('R-C1 禁字段未露:', !text.includes('confidence') && !text.includes('trigger_factor'));
await browser.close();
