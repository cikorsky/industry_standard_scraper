"""
测试新版行业代码筛选 + 数据表格结构
"""
import sys
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))

import time
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(
        headless=True,
        args=["--no-sandbox", "--disable-blink-features=AutomationControlled"]
    )
    page = browser.new_page(viewport={"width": 1920, "height": 1080})
    page.goto("https://hbba.sacinfo.org.cn/stdList")
    page.wait_for_load_state("networkidle")
    time.sleep(2)

    # Step 1: 点击字母 D
    page.click('#codes-div span.code[val="D"]')
    time.sleep(1)

    # Step 2: 找到 DL 电力 并点击
    dl_div = page.query_selector('.trade-div[title*="DL"]')
    if dl_div:
        print("找到 DL 电力，点击...")
        dl_div.click()
        time.sleep(3)

        # 检查数据表格
        print("\n=== 表格ID ===")
        tables = page.evaluate("""() => {
            return Array.from(document.querySelectorAll('table')).map(t => ({
                id: t.id,
                class: t.className,
                rows: t.rows ? t.rows.length : 'N/A'
            }));
        }""")
        for t in tables:
            print(f"  table id={t['id']} class={t['class'][:60]} rows={t['rows']}")

        # 查看页面表格内容（前几条）
        text = page.inner_text("body")[:2000]
        print("\n=== 页面文本 (前2000字) ===")
        print(text)

        # 检查是否有分页
        pagination = page.query_selector(".pagination, .page-list, [class*=page]")
        if pagination:
            print("\n=== 分页信息 ===")
            print(pagination.inner_text()[:300])

        # 检查数据行数
        rows = page.query_selector_all("table tr, .row-data, [class*=row]")
        print(f"\n=== 数据行: {len(rows)} ===")
    else:
        print("未找到 DL 电力")

    browser.close()
