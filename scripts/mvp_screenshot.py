"""系统线第一批盘后 MVP · 页面截图 + 渲染后文案快照（可复跑）。

前置：uvicorn 服务已启动；playwright + chromium 已安装。
用法：
    python scripts/mvp_screenshot.py
产物：data/mvp_evidence/screenshots/{01..05}_{view}.png / .txt
"""
import asyncio
import os
from playwright.async_api import async_playwright

BASE = "http://127.0.0.1:8765/"
OUT = "data/mvp_evidence/screenshots"
# 本机自带 Chromium（EdgeCore），可绕开 playwright 浏览器下载；可用 EDGE_EXE 覆盖
EDGE_EXE = os.environ.get(
    "EDGE_EXE",
    r"C:\Program Files (x86)\Microsoft\EdgeCore\157.0.4341.42\msedge.exe",
)
VIEWS = [
    ("01_universe", "成分股列表"),
    ("02_postclose", "盘后选股 / 盯盘"),
    ("03_advice", "操作建议（研究参考占位）"),
    ("04_sim", "模拟成交回填"),
    ("05_review", "复盘盈亏"),
    ("06_s14", "S14 自动模拟"),
]


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        launch = {"headless": True, "args": ["--no-sandbox"]}
        if os.path.exists(EDGE_EXE):
            launch["executable_path"] = EDGE_EXE
            print("browser executable:", EDGE_EXE)
        else:
            print("browser executable: playwright bundled chromium")
        browser = await p.chromium.launch(**launch)
        page = await browser.new_page(viewport={"width": 1440, "height": 960},
                                      device_scale_factor=1)
        await page.goto(BASE, wait_until="networkidle", timeout=60000)
        await page.wait_for_timeout(1500)

        for fname, label in VIEWS:
            try:
                await page.get_by_role("menuitem", name=label).click(timeout=8000)
            except Exception:
                await page.get_by_text(label, exact=True).first.click(timeout=8000)
            await page.wait_for_timeout(1200)
            if fname == "02_postclose":
                # 真实点击「运行一次盘后计算」，截图须呈现运行结果而非空态
                await page.get_by_role("button", name="运行一次盘后计算").click()
                await page.wait_for_function(
                    "document.body.innerText.includes('运行标识')", timeout=90000)
                await page.wait_for_timeout(1200)
                try:
                    await page.locator(".ant-table-tbody tr").first.click(timeout=6000)
                    await page.wait_for_timeout(1500)
                except Exception:
                    pass
            if fname == "06_s14":
                # 真实点击「触发一次自动运行」，截图须呈现三态结果与留证表
                await page.get_by_role("button", name="触发一次自动运行").click()
                await page.wait_for_function(
                    "document.body.innerText.includes('模拟成交三态')", timeout=90000)
                await page.wait_for_timeout(1500)
            png = os.path.join(OUT, fname + ".png")
            txt = os.path.join(OUT, fname + ".txt")
            await page.screenshot(path=png, full_page=False)
            body = await page.evaluate("document.body.innerText")
            with open(txt, "w", encoding="utf-8") as f:
                f.write(body)
            print("%-18s png=%6d bytes | visible_text_lines=%d | 标签出现次数=%d" %
                  (fname, os.path.getsize(png), len(body.splitlines()),
                   body.count("未验证 · 仅供研究参考")))
        await browser.close()
    print("saved to:", OUT)


if __name__ == "__main__":
    asyncio.run(main())
