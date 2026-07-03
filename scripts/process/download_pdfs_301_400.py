"""
下载 SL 水利标准 PDF (301-400)
"""
import sys, os
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
import base64
import re
project_dir = str(PROJECT_ROOT)

import pandas as pd
from scraper import IndustryStandardScraper
from config import PDF_DIR
from utils import setup_logger, random_delay, sanitize_filename
from playwright.sync_api import Page

logger = setup_logger("pdf_download4")

def make_custom_filename(std_code, std_name):
    s = std_code.replace('/', '')
    s = s.replace('—', '-').replace('－', '-')
    name = std_name.replace(' ', '_')
    m = re.match(r'^(SLT?)\s*(.*)$', s)
    if m:
        raw = f"{m.group(1).replace(' ', '')} {m.group(2).strip()} {name}[S]"
    else:
        raw = f"{s.strip()} {name}[S]"
    return f"{sanitize_filename(raw)}.pdf"

# Monkey-patch captcha_solver
import captcha_solver as cs_mod
_orig = cs_mod.CaptchaSolver.extract_captcha_image

def _patched(self, page):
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
            return base64.b64decode(b64)
    except:
        pass
    return _orig(self, page)

cs_mod.CaptchaSolver.extract_captcha_image = _patched

csv_path = os.path.join(project_dir, "output", "standards.csv")
df = pd.read_csv(csv_path)
target = df.iloc[300:400]
total = len(target)
logger.info(f"共 {total} 项 (301-400)")

results = []
scraper = IndustryStandardScraper()
scraper.start_browser()

try:
    for idx, (_, row) in enumerate(target.iterrows(), 301):
        code = str(row["标准号"]).strip()
        name = str(row["标准名称"]).strip()
        hash_id = str(row["hash_id"]).strip()
        fname = make_custom_filename(code, name)
        fpath = Path(PDF_DIR) / fname

        if fpath.exists():
            logger.info(f"[{idx}/400] 已存在")
            results.append((code, "success"))
            continue

        logger.info(f"[{idx}/400] {code} - {name}")
        pdf_path, note = scraper.download_pdf(hash_id, code, name)

        if pdf_path:
            orig = Path(pdf_path)
            if orig.exists():
                orig.rename(fpath)
            logger.info(f"  ✓ {fname}")
            results.append((code, "success"))
        else:
            logger.warning(f"  ✗ {note}")
            results.append((code, "failed"))

        if idx < 400:
            random_delay((2, 4))
except:
    pass
finally:
    scraper.close_browser()

s = sum(1 for r in results if r[1]=="success")
f = sum(1 for r in results if r[1]=="failed")
logger.info(f"完成: 成功 {s}, 失败 {f}, 总计 {total}")
