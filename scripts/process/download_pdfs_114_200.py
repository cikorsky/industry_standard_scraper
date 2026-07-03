"""
下载 SL 水利标准 PDF (序号 114-200) — 使用 JS 提取验证码
"""
import sys, os
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
import base64
project_dir = str(PROJECT_ROOT)

import pandas as pd
from scraper import IndustryStandardScraper
from config import PDF_DIR
from utils import setup_logger, random_delay, sanitize_filename
from playwright.sync_api import Page

logger = setup_logger("pdf_download2")

def make_custom_filename(std_code, std_name):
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

# 修补 extract_captcha_image — 优先用 JS
import captcha_solver as cs_mod

_original_extract = cs_mod.CaptchaSolver.extract_captcha_image

def _patched_extract(self, page: Page):
    # 先用 JS 方式 (绕过稳定性检查)
    img_bytes = None
    try:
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
        if b64:
            img_bytes = base64.b64decode(b64)
    except Exception:
        pass

    if img_bytes:
        return img_bytes

    # JS 方式失败，尝试用 src 获取
    try:
        captcha_img = page.query_selector("#validate-code")
        if captcha_img:
            src = captcha_img.get_attribute("src")
            if src and src.startswith("data:image"):
                b64 = src.split(",")[1]
                return base64.b64decode(b64)
            elif src:
                b64 = page.evaluate(f"""
                    async () => {{
                        try {{
                            const r = await fetch('{src}');
                            const b = await r.blob();
                            return await new Promise(r => {{ const f = new FileReader(); f.onload = () => r(f.result.split(',')[1]); f.readAsDataURL(b); }});
                        }} catch(e) {{ return null; }}
                    }}
                """)
                if b64:
                    return base64.b64decode(b64)
    except Exception:
        pass

    # 兜底：原方法
    return _original_extract(self, page)

cs_mod.CaptchaSolver.extract_captcha_image = _patched_extract

# 开始下载
csv_path = os.path.join(project_dir, "output", "standards.csv")
df = pd.read_csv(csv_path)
target = df.iloc[113:200]
total = len(target)
logger.info(f"共 {total} 项待下载 (序号 114-200)")

results = []
scraper = IndustryStandardScraper()
scraper.start_browser()

try:
    for idx, (_, row) in enumerate(target.iterrows(), 114):
        std_code = str(row["标准号"]).strip()
        std_name = str(row["标准名称"]).strip()
        hash_id = str(row["hash_id"]).strip()

        new_name = make_custom_filename(std_code, std_name)
        new_path = Path(PDF_DIR) / new_name

        if new_path.exists():
            logger.info(f"[{idx}/200] 已存在: {new_name}")
            results.append((std_code, "success", "exists"))
            continue

        logger.info(f"[{idx}/200] 下载: {std_code} - {std_name}")
        pdf_path, note = scraper.download_pdf(hash_id, std_code, std_name)

        if pdf_path:
            orig = Path(pdf_path)
            if orig.exists():
                orig.rename(new_path)
            logger.info(f"  ✓ {new_name}")
            results.append((std_code, "success", ""))
        else:
            logger.warning(f"  ✗ {note}")
            results.append((std_code, "failed", note or ""))

        if idx < 200:
            random_delay((3, 5))
except:
    pass
finally:
    scraper.close_browser()

success = sum(1 for r in results if r[1] == "success")
failed = sum(1 for r in results if r[1] == "failed")
logger.info(f"完成: 成功 {success}, 失败 {failed}, 总计 {total}")
