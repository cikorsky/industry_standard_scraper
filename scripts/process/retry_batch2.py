"""
重试失败的 20 项 (序号 149-167, 193) — 加长 goto 超时
"""
import sys, os
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
import base64
project_dir = str(PROJECT_ROOT)

import pandas as pd
from scraper import IndustryStandardScraper
from config import PDF_DIR, ONLINE_URL_TEMPLATE
from utils import setup_logger, random_delay, sanitize_filename
from playwright.sync_api import sync_playwright

logger = setup_logger("pdf_retry_batch2")

def make_custom_filename(std_code, std_name):
    # Same logic as before
    code = std_code
    number = ""
    if std_code.startswith("SL/"):
        code = "SL"
        rest = std_code[2:].lstrip().lstrip("/").lstrip("'").lstrip("/").lstrip()
        while rest and not (rest[0].isdigit() or rest[0] == 'T'):
            rest = rest[1:]
        number = rest
    elif std_code.startswith("SL") and len(std_code) > 2:
        code = "SL"
        if std_code[2] in ("/", "'"):
            rest = std_code[3:].lstrip().lstrip("'").lstrip("/").lstrip()
            if rest.startswith("T"):
                code = "SLT"
                rest = rest[1:].lstrip()
            number = rest
        else:
            number = std_code[2:].lstrip()
    code_clean = code.replace("/", "")
    raw = f"{code_clean} {number} {std_name}[S]"
    safe = sanitize_filename(raw)
    return f"{safe}.pdf"

def download_with_timeout(hash_id, std_code, std_name):
    new_name = make_custom_filename(std_code, std_name)
    new_path = Path(PDF_DIR) / new_name
    if new_path.exists():
        new_path.unlink()

    pw = sync_playwright().start()
    browser = pw.chromium.launch(headless=False)
    page = browser.new_page()
    page.set_default_timeout(120000)  # 120s

    try:
        online_url = ONLINE_URL_TEMPLATE.format(hash_id=hash_id)
        logger.info(f"访问: {std_code}")
        page.goto(online_url, timeout=120000)
        page.wait_for_timeout(2000)

        # 检查是否不可下载
        tip = page.query_selector(".tip h3")
        if tip:
            reason = tip.inner_text()
            logger.warning(f"无法下载: {reason}")
            return False, f"页面提示: {reason}"

        # JS提取验证码
        import ddddocr
        # Fix Pillow
        from PIL import Image
        if not hasattr(Image, 'ANTIALIAS'):
            Image.ANTIALIAS = Image.LANCZOS
        ocr = ddddocr.DdddOcr()

        from config import CAPTCHA_CONFIG
        for attempt in range(CAPTCHA_CONFIG["retry"]):
            logger.info(f"验证码尝试 {attempt+1}")
            page.wait_for_timeout(1000)

            # JS提取
            b64 = page.evaluate("""
                () => {
                    const img = document.querySelector('#validate-code');
                    if (!img) return null;
                    try {
                        const c = document.createElement('canvas');
                        c.width = img.naturalWidth || img.width || 200;
                        c.height = img.naturalHeight || img.height || 60;
                        c.getContext('2d').drawImage(img, 0, 0);
                        return c.toDataURL('image/png').split(',')[1];
                    } catch(e) { return null; }
                }
            """)
            if not b64:
                logger.warning("JS提取失败，尝试screenshot")
                captcha_img = page.query_selector("#validate-code")
                if captcha_img:
                    try:
                        img_bytes = captcha_img.screenshot(timeout=10000)
                    except:
                        img_bytes = None
                else:
                    img_bytes = None
            else:
                img_bytes = base64.b64decode(b64)

            if not img_bytes:
                logger.warning("无法获取验证码")
                r = page.query_selector(".fa-refresh")
                if r:
                    r.click()
                    page.wait_for_timeout(1000)
                continue

            result = ocr.classification(img_bytes).strip().replace(" ", "")
            logger.info(f"识别: {result}")

            if not result:
                r = page.query_selector(".fa-refresh")
                if r:
                    r.click()
                    page.wait_for_timeout(1000)
                continue

            inp = page.query_selector("#captcha-input")
            if not inp:
                logger.warning("无输入框")
                continue
            inp.fill(result)
            page.wait_for_timeout(500)

            btn = page.query_selector("#download-btn")
            if not btn:
                logger.warning("无下载按钮")
                continue

            with page.expect_download(timeout=60000) as di:
                btn.click()
            d = di.value
            d.save_as(str(new_path))

            size = new_path.stat().st_size
            if size < 1024:
                new_path.unlink(missing_ok=True)
                logger.warning(f"文件过小({size}B)")
                continue
            with open(new_path, 'rb') as f:
                if f.read(4) != b'%PDF':
                    new_path.unlink(missing_ok=True)
                    logger.warning("非PDF")
                    continue
            logger.info(f"✓ {new_name} ({size/1024:.0f}KB)")
            return True, new_name

        return False, "重试耗尽"
    except Exception as e:
        logger.error(f"异常: {e}")
        return False, str(e)
    finally:
        browser.close()
        pw.stop()

# 需重试的序号
df = pd.read_csv(os.path.join(project_dir, "output", "standards.csv"))
retry_indices = list(range(148, 167)) + [192]  # 0-indexed: 149-167, 193
# 148 = 149-1, etc.

targets = []
for idx in retry_indices:
    row = df.iloc[idx]
    targets.append({
        "标准号": str(row["标准号"]).strip(),
        "标准名称": str(row["标准名称"]).strip(),
        "hash_id": str(row["hash_id"]).strip(),
    })

logger.info(f"共 {len(targets)} 项待重试")
for i, t in enumerate(targets, 1):
    logger.info(f"[{i}/{len(targets)}] {t['标准号']} - {t['标准名称']}")
    ok, msg = download_with_timeout(t["hash_id"], t["标准号"], t["标准名称"])
    if ok:
        logger.info(f"  ✓ {msg}")
    else:
        logger.warning(f"  ✗ {msg}")
    if i < len(targets):
        random_delay((3, 5))

logger.info("重试全部完成")
