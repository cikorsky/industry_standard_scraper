"""
下载 CH 测绘行业标准 PDF (全量 1-198)
命名规则同水利:
  (1) 标准号中的 / 省略: CH/T → CHT
  (2) 代码与编号之间 1 位半角空格
  (3) 标准号与名称之间 1 位半角空格
  (4) 名称后紧跟 [S]，无空格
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

# CH-specific PDF directory
CH_PDF_DIR = os.path.join(os.path.dirname(PDF_DIR), "ch_pdfs")
os.makedirs(CH_PDF_DIR, exist_ok=True)

logger = setup_logger("ch_pdf_download")

def make_custom_filename(std_code, std_name):
    """规范化文件名: CHT 1054-2022 标准名称[S].pdf"""
    s = std_code.replace('/', '')
    s = s.replace('—', '-').replace('－', '-')
    s = re.sub(r'^(CH[ZT]?)(\d)', r'\1 \2', s)
    name = std_name.replace(' ', '_')
    m = re.match(r'^(CH[ZT]?)\s*(.*)$', s)
    if m:
        raw = f"{m.group(1).replace(' ', '')} {m.group(2).strip()} {name}[S]"
    else:
        raw = f"{s.strip()} {name}[S]"
    return f"{sanitize_filename(raw)}.pdf"

# Monkey-patch captcha_solver to use JS-based canvas extraction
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

# Read CH standards list
csv_path = os.path.join(project_dir, "output", "ch_standards.csv")
df = pd.read_csv(csv_path)
total = len(df)
logger.info(f"共 {total} 项 (1-{total})")

results = []
scraper = IndustryStandardScraper()
scraper.start_browser()

try:
    for idx, (_, row) in enumerate(df.iterrows(), 1):
        code = str(row["标准号"]).strip()
        name = str(row["标准名称"]).strip()
        hash_id = str(row["hash_id"]).strip()
        fname = make_custom_filename(code, name)
        fpath = Path(CH_PDF_DIR) / fname

        if fpath.exists():
            logger.info(f"[{idx}/{total}] 已存在: {fname}")
            results.append((code, "success"))
            continue

        logger.info(f"[{idx}/{total}] {code} - {name}")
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

        if idx < total:
            random_delay((2, 4))

except KeyboardInterrupt:
    logger.warning("用户中断")
except Exception as e:
    logger.error(f"异常: {e}", exc_info=True)
finally:
    scraper.close_browser()

s = sum(1 for r in results if r[1] == "success")
f = sum(1 for r in results if r[1] == "failed")
logger.info(f"完成: 成功 {s}, 失败 {f}, 总计 {total}")

# ====== 更新 Excel ======
logger.info("正在更新 Excel 清单...")
xlsx_path = os.path.join(project_dir, "output", "ch_standards.xlsx")
try:
    import openpyxl
    wb = openpyxl.load_workbook(xlsx_path)
    ws = wb.active
    headers = [cell.value for cell in ws[1]]
    local_col = None
    for i, h in enumerate(headers, 1):
        if h == '本地PDF路径':
            local_col = i
            break
    if not local_col:
        local_col = len(headers) + 1
        ws.cell(row=1, column=local_col, value='本地PDF路径')

    pdf_fn_col = None
    for i, h in enumerate(headers, 1):
        if h == 'PDF文件名':
            pdf_fn_col = i
            break

    matched = 0
    not_found = 0
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        code = str(row[1].value).strip() if row[1].value else ''
        key = code.replace('/', '').replace('—', '-').replace('–', '-')
        key = re.sub(r'\s+', ' ', key)
        key = re.sub(r'^(CH[ZT]?)(\d)', r'\1 \2', key)

        found = None
        for f in os.listdir(CH_PDF_DIR):
            if not f.endswith('.pdf'):
                continue
            f_key = f.replace('—', '-').replace('–', '-').replace('/', '')
            f_key = re.sub(r'\s+', ' ', f_key)
            if key.replace(' ', '') in f_key.replace(' ', ''):
                found = f
                break

        if found:
            full_path = os.path.join(CH_PDF_DIR, found)
            row[local_col - 1].value = full_path
            if pdf_fn_col:
                row[pdf_fn_col - 1].value = found
            matched += 1
        else:
            row[local_col - 1].value = '未公开'
            not_found += 1

    wb.save(xlsx_path)
    logger.info(f"Excel 更新完成: 匹配 {matched}, 未公开 {not_found}")
except Exception as e:
    logger.error(f"更新 Excel 失败: {e}")
