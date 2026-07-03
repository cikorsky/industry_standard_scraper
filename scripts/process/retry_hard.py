"""
重试最后2项 — 用JS提取验证码绕过Playwright稳定性检查
"""
import sys, os
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
import base64
import io
from pathlib import Path

project_dir = str(PROJECT_ROOT)

from PIL import Image
# Fix ddddocr compatibility with Pillow 10+
if not hasattr(Image, 'ANTIALIAS'):
    Image.ANTIALIAS = Image.LANCZOS

from playwright.sync_api import sync_playwright
from config import (
    BROWSER_CONFIG, CAPTCHA_CONFIG, ONLINE_URL_TEMPLATE, PDF_DIR, OUTPUT_DIR
)
from utils import setup_logger, sanitize_filename, random_delay
import ddddocr

logger = setup_logger("pdf_retry3")
ocr = ddddocr.DdddOcr()

def make_custom_filename(std_code, std_name):
    code = std_code
    number = ""
    if std_code.startswith("SL/T") and len(std_code) > 4:
        code = "SL/T"
        number = std_code[4:].lstrip()
    elif std_code.startswith("SL") and len(std_code) > 2:
        code = "SL"
        number = std_code[2:].lstrip()
    code_clean = code.replace("/", "")
    raw = f"{code_clean} {number} {std_name}[S]"
    safe = sanitize_filename(raw)
    return f"{safe}.pdf"

def extract_captcha_via_js(page):
    """用JS提取验证码图片，绕过Playwright稳定性检查"""
    b64 = page.evaluate("""
        () => {
            const img = document.querySelector('#validate-code');
            if (!img) return null;
            try {
                const canvas = document.createElement('canvas');
                canvas.width = img.naturalWidth || img.width || 200;
                canvas.height = img.naturalHeight || img.height || 60;
                const ctx = canvas.getContext('2d');
                ctx.drawImage(img, 0, 0);
                return canvas.toDataURL('image/png').split(',')[1];
            } catch(e) {
                return null;
            }
        }
    """)
    if b64:
        return base64.b64decode(b64)
    return None

def download_one(hash_id, std_code, std_name):
    new_name = make_custom_filename(std_code, std_name)
    new_path = Path(PDF_DIR) / new_name
    if new_path.exists():
        new_path.unlink()

    pw = sync_playwright().start()
    browser = pw.chromium.launch(headless=BROWSER_CONFIG["headless"])
    context = browser.new_context(viewport=BROWSER_CONFIG["viewport"])
    page = context.new_page()
    page.set_default_timeout(30000)  # 30s超时避免卡死

    try:
        online_url = ONLINE_URL_TEMPLATE.format(hash_id=hash_id)
        logger.info(f"访问: {online_url}")
        page.goto(online_url)
        page.wait_for_timeout(3000)

        # 截图留证 (加超时避免卡住)
        try:
            debug_path = Path(OUTPUT_DIR) / f"debug_{std_code}.png"
            page.screenshot(path=str(debug_path), timeout=10000)
            logger.info(f"页面截图: {debug_path}")
        except Exception:
            logger.warning("页面截图超时，继续")

        # 检查是否不可下载
        tip = page.query_selector(".tip h3")
        if tip:
            reason = tip.inner_text()
            logger.warning(f"无法下载: {reason}")
            return False, f"页面提示: {reason}"

        # 尝试JS方式提取验证码
        for attempt in range(CAPTCHA_CONFIG["retry"]):
            logger.info(f"验证码尝试 {attempt+1}/{CAPTCHA_CONFIG['retry']}")
            page.wait_for_timeout(1000)

            img_bytes = extract_captcha_via_js(page)
            if not img_bytes:
                logger.warning("JS提取验证码失败，尝试screenshot方式")
                captcha_img = page.query_selector("#validate-code")
                if captcha_img:
                    try:
                        img_bytes = captcha_img.screenshot(timeout=5000)
                    except:
                        logger.warning("screenshot也失败")
                        # 尝试从src获取
                        src = captcha_img.get_attribute("src")
                        if src and src.startswith("data:image"):
                            b64 = src.split(",")[1]
                            img_bytes = base64.b64decode(b64)
                        elif src:
                            logger.info(f"验证码图片URL: {src}")
                            # 尝试fetch
                            b64 = page.evaluate(f"""
                                async () => {{
                                    try {{
                                        const resp = await fetch('{src}');
                                        const blob = await resp.blob();
                                        return new Promise((resolve) => {{
                                            const reader = new FileReader();
                                            reader.onload = () => resolve(reader.result.split(',')[1]);
                                            reader.readAsDataURL(blob);
                                        }});
                                    }} catch(e) {{ return null; }}
                                }}
                            """)
                            if b64:
                                img_bytes = base64.b64decode(b64)

            if not img_bytes:
                logger.error("无法获取验证码图片")
                # 尝试刷新
                refresh_btn = page.query_selector(".fa-refresh")
                if refresh_btn:
                    refresh_btn.click()
                    page.wait_for_timeout(1000)
                continue

            # ddddocr识别
            result = ocr.classification(img_bytes)
            result = result.strip().replace(" ", "")
            logger.info(f"ddddocr识别: {result}")

            if not result:
                logger.warning("识别为空，刷新重试")
                refresh_btn = page.query_selector(".fa-refresh")
                if refresh_btn:
                    refresh_btn.click()
                    page.wait_for_timeout(1000)
                continue

            # 输入验证码
            captcha_input = page.query_selector("#captcha-input")
            if not captcha_input:
                logger.error("未找到验证码输入框")
                continue

            captcha_input.fill(result)
            page.wait_for_timeout(500)

            # 点下载
            download_btn = page.query_selector("#download-btn")
            if not download_btn:
                logger.error("未找到下载按钮")
                continue

            with page.expect_download(timeout=60000) as download_info:
                download_btn.click()

            download = download_info.value
            fname = download.suggested_filename
            download.save_as(str(new_path))

            size = new_path.stat().st_size
            if size < 1024:
                new_path.unlink(missing_ok=True)
                logger.warning(f"文件过小({size}B)，可能无效")
                continue

            # 验证PDF头
            with open(new_path, 'rb') as f:
                if f.read(4) != b'%PDF':
                    new_path.unlink(missing_ok=True)
                    logger.warning("非PDF文件")
                    continue

            logger.info(f"✓ 成功: {new_name} ({size/1024:.0f} KB)")
            return True, new_name

        return False, "重试耗尽"

    except Exception as e:
        logger.error(f"异常: {e}", exc_info=True)
        return False, str(e)
    finally:
        browser.close()
        pw.stop()

# 重试2项
failed = [
    ("82ae601e81d9fd47435a39c6b8ed0d403ac5804d0dce3d783aa4438da6681be3", "SL/T 840-2025", "水库防洪抢险技术导则"),
    ("04f787038c5708e7ebddf358b6f8cafea56c05e4fd130842a983cd557d0e8cdd", "SL/T 75—2024", "水闸技术管理规程"),
]

for i, (hash_id, code, name) in enumerate(failed, 1):
    logger.info(f"[{i}/2] {code} - {name}")
    ok, msg = download_one(hash_id, code, name)
    if ok:
        logger.info(f"  ✓ 成功: {msg}")
    else:
        logger.warning(f"  ✗ 失败: {msg}")

    if i < 2:
        random_delay((3, 5))

logger.info("全部完成")
