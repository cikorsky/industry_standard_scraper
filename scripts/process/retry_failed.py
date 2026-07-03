"""
重试失败的 7 项 PDF 下载
"""
import sys, os
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
project_dir = str(PROJECT_ROOT)

import pandas as pd
from scraper import IndustryStandardScraper
from config import PDF_DIR
from utils import setup_logger, random_delay, sanitize_filename

logger = setup_logger("pdf_retry")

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

# Failed items: (row_index_in_csv, std_code, std_name, hash_id)
df = pd.read_csv(os.path.join(project_dir, "output", "standards.csv"))

failed = [
    (2,   "SL 502-2010（2025年版）", "水文测站代码编制导则"),
    (22,  "SL/T 191-2025", "水工混凝土结构设计规范"),
    (29,  "SL/T 609-2025", "水利水电工程鱼道设计导则"),
    (45,  "SL/T 846-2025", "水利重要数据安全保护要求"),
    (54,  "SL/T 808-2025", "洪水影响评价技术导则"),
    (55,  "SL/T 840-2025", "水库防洪抢险技术导则"),
    (82,  "SL/T 75—2024", "水闸技术管理规程"),
]

targets = []
for idx, code, name in failed:
    row = df.iloc[idx]
    targets.append({
        "标准号": str(row["标准号"]).strip(),
        "标准名称": str(row["标准名称"]).strip(),
        "hash_id": str(row["hash_id"]).strip(),
    })

logger.info(f"共 {len(targets)} 项待重试")
scraper = IndustryStandardScraper()
scraper.start_browser()

try:
    for i, t in enumerate(targets, 1):
        code, name, hash_id = t["标准号"], t["标准名称"], t["hash_id"]
        new_name = make_custom_filename(code, name)
        new_path = Path(PDF_DIR) / new_name

        if new_path.exists():
            logger.info(f"[{i}/{len(targets)}] 已存在: {new_name}")

        logger.info(f"[{i}/{len(targets)}] 重试: {code} - {name}")

        pdf_path, note = scraper.download_pdf(hash_id, code, name)

        if pdf_path:
            orig = Path(pdf_path)
            if orig.exists():
                orig.rename(new_path)
            logger.info(f"  ✓ 成功: {new_name}")
        else:
            logger.warning(f"  ✗ 仍失败: {note}")

        if i < len(targets):
            random_delay((5, 8))

except KeyboardInterrupt:
    logger.warning("用户中断")
except Exception as e:
    logger.error(f"异常: {e}", exc_info=True)
finally:
    scraper.close_browser()

logger.info("重试完成")
