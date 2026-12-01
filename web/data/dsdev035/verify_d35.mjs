import { chromium } from 'playwright';

const EXE = '/root/.cache/ms-playwright/chromium_headless_shell-1255/chrome-headless-shell-linux64/chrome-headless-shell';
const OUT = '/home/super/workbuddy/fusion-trade/web/data/dsdev037';
const BASE = 'http://127.0.0.1:5173';

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

(async () => {
  const browser = await chromium.launch({ executablePath: EXE, headless: true });
  const page = await browser.newPage({ viewport: { width: 1500, height: 900 } });
  page.on('pageerror', (e) => console.log('[pageerror]', String(e).slice(0, 200)));
  page.on('console', (m) => { if (m.type() === 'error') console.log('[console.error]', m.text().slice(0, 200)); });

  await page.goto(BASE, { waitUntil: 'domcontentloaded', timeout: 30000 });
  await page.waitForSelector('.ant-menu', { timeout: 20000 });
  await sleep(1500);

  // 1. 开启开发者模式 (Ctrl+Shift+D)
  console.log('=== 开启开发者模式 ===');
  await page.keyboard.down('Control');
  await page.keyboard.down('Shift');
  await page.keyboard.press('D');
  await page.keyboard.up('Shift');
  await page.keyboard.up('Control');
  await sleep(1000);

  // 截图：侧边栏是否出现 dev 项
  const menuItems = await page.locator('.ant-menu-item').allTextContents();
  console.log('[侧边栏菜单项]', menuItems);
  await page.screenshot({ path: `${OUT}/dev_mode_enabled.png`, fullPage: false });

  // 2. 点击「盯盘」
  console.log('\n=== 点击「盯盘」菜单项 ===');
  const watchItem = page.getByRole('menuitem', { name: '盯盘' });
  await watchItem.waitFor({ timeout: 8000 });
  await watchItem.click();
  await sleep(3000); // 等接口数据渲染

  // 3. 截图并检查页面内容
  await page.screenshot({ path: `${OUT}/watch_tab_dev_mode.png`, fullPage: false });

  const bodyText = (await page.evaluate(() => document.body.innerText)).replace(/\s+/g, ' ');

  // 检查滞后提示
  const has滞后提示 = bodyText.includes('最近一次选股：11-04、距今 17 个交易日');
  console.log(`\n[滞后提示] 是否显示「最近一次选股：11-04、距今 17 个交易日」: ${has滞后提示}`);

  // 检查「今日」字样（排除豁免项 breadWidthPrevLimitPerf 的「昨日涨停今日表现」）
  const todayCount = (bodyText.match(/今日/g) || []).length;
  const today除豁免 = bodyText.replace(/昨日涨停今日表现/g, '').match(/今日/g) || [];
  console.log(`[今日计数] 总计: ${todayCount}, 排除「昨日涨停今日表现」后: ${today除豁免.length}`);

  // N1: lag=17 时全页搜索「今日」命中 0 次（豁免项除外）
  if (today除豁免.length === 0) {
    console.log('[N1 PASS] 全页搜索「今日」命中 0 次（豁免项除外）');
  } else {
    console.log(`[N1 FAIL] 全页搜索「今日」命中 ${today除豁免.length} 次`);
    const matches = bodyText.match(/.*今日.*/g);
    console.log('[今日相关文本]', matches);
  }

  // N2: 滞后提示在位
  if (has滞后提示) {
    console.log('[N2 PASS] 选股页顶部显示滞后提示');
  } else {
    console.log('[N2 FAIL] 选股页顶部未显示滞后提示');
  }

  // N3 需要 data_date_lag=0 的情况，这里无法直接测试（后端返回固定数据）
  console.log(`\n[N3 INFO] 无法在当前数据下测试 lag=0 情况（需要后端返回 data_date_lag=0）`);

  await browser.close();
  console.log('\nDONE');
})().catch((e) => { console.error('FATAL', e); process.exit(1); });
