"""
下载 SL 水利标准 PDF (序号 201-300) — JS 提取验证码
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

logger = setup_logger("pdf_download3")

def make_custom_filename(std_code, std_name):
    import re
    # 规则(1): 省略 /
    s = std_code.replace('/', '')
    # 规则(2): 全角—替换为半角-
    s = s.replace('—', '-').replace('－', '-')
    # 规则(3): 标准名称中的空格替换为下划线
    name = std_name.replace(' ', '_')
    # 分离代码(SL/SLT)与编号
    m = re.match(r'^(SLT?)\s*(.*)$', s)
    if m:
        code_part = m.group(1).replace(' ', '')
        num_part = m.group(2).strip()
        raw = f"{code_part} {num_part} {name}[S]"
    else:
        raw = f"{s.strip()} {name}[S]"
    safe = sanitize_filename(raw)
    return f"{safe}.pdf"

# Monkey-patch captcha_solver to use JS extraction
import captcha_solver as cs_mod
_original_extract = cs_mod.CaptchaSolver.extract_captcha_image

def _patched_extract(self, page: Page):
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
    try:
        captcha_img = page.query_selector("#validate-code")
        if captcha_img:
            src = captcha_img.get_attribute("src")
            if src and src.startswith("data:image"):
                return base64.b64decode(src.split(",")[1])
    except Exception:
        pass
    return _original_extract(self, page)

cs_mod.CaptchaSolver.extract_captcha_image = _patched_extract

csv_path = os.path.join(project_dir, "output", "standards.csv")
df = pd.read_csv(csv_path)
target = df.iloc[200:300]
total = len(target)
logger.info(f"共 {total} 项待下载 (序号 201-300)")

results = []
scraper = IndustryStandardScraper()
scraper.start_browser()

try:
    for idx, (_, row) in enumerate(target.iterrows(), 201):
        std_code = str(row["标准号"]).strip()
        std_name = str(row["标准名称"]).strip()
        hash_id = str(row["hash_id"]).strip()

        new_name = make_custom_filename(std_code, std_name)
        new_path = Path(PDF_DIR) / new_name

        if new_path.exists():
            logger.info(f"[{idx}/300] 已存在: {new_name}")
            results.append((std_code, "success", "exists"))
            continue

        logger.info(f"[{idx}/300] 下载: {std_code} - {std_name}")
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

        if idx < 300:
            random_delay((3, 5))
except:
    pass
finally:
    scraper.close_browser()

success = sum(1 for r in results if r[1] == "success")
failed = sum(1 for r in results if r[1] == "failed")
logger.info(f"完成: 成功 {success}, 失败 {failed}, 总计 {total}")
