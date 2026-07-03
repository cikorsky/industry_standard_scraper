"""
单独重试仍失败的 5 项 — 每项重启浏览器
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

logger = setup_logger("pdf_retry2")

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

df = pd.read_csv(os.path.join(project_dir, "output", "standards.csv"))

# The 5 still-failed items (row_index based on the retry results)
failed = [
    (29,  "SL/T 609-2025", "水利水电工程鱼道设计导则"),
    (45,  "SL/T 846-2025", "水利重要数据安全保护要求"),
    (55,  "SL/T 840-2025", "水库防洪抢险技术导则"),
    (56,  "SL/T 840-2025", "水库防洪抢险技术导则"),  # wait, this was item 56 in retry but I see item 55 and 56 both have issues
    (82,  "SL/T 75—2024", "水闸技术管理规程"),
]

# Actually, let me re-check the failed list. From retry output:
# [3/7] SL/T 609-2025 -> failed, row idx 29
# [4/7] SL/T 846-2025 -> failed, row idx 45
# [6/7] SL/T 840-2025 -> failed, row idx 55
# [7/7] SL/T 75—2024 -> failed, row idx 82
# Wait, [5/7] was SL/T 808-2025 which SUCCEEDED in retry
# But what about [55/113] SL/T 808-2025 (original) and [56/113] SL/T 840-2025?
# In the retry, item 5 was SL/T 808-2025 which succeeded, and item 6 was SL/T 840-2025 which failed

# So the remaining 4 failed items (not 5, I miscounted):
# - SL/T 609-2025 (idx 29)
# - SL/T 846-2025 (idx 45)
# - SL/T 840-2025 (idx 55)
# - SL/T 75—2024 (idx 82)

# Let me re-check - the user said "5项". Let me look at the retry output again:
# [3] SL/T 609-2025 FAIL -> idx 29
# [4] SL/T 846-2025 FAIL -> idx 45
# [6] SL/T 840-2025 FAIL -> idx 55
# [7] SL/T 75—2024 FAIL -> idx 82
# That's 4 items. But the user said 5. Let me re-check...

# In the FIRST round (bdvxrhnak), total failed was 7:
# 1. [3] SL 502-2010 -> RETRY SUCCESS ✅
# 2. [23] SL/T 191-2025 -> RETRY SUCCESS ✅
# 3. [30] SL/T 609-2025 -> RETRY FAIL
# 4. [46] SL/T 846-2025 -> RETRY FAIL
# 5. [55] SL/T 808-2025 -> RETRY SUCCESS ✅
# 6. [56] SL/T 840-2025 -> retry: was this retried? Let me check...

# From retry output: [5/7] was SL/T 808-2025 (idx 54) which SUCCEEDED.
# [6/7] was SL/T 840-2025 (idx 55) which FAILED.
# [7/7] was SL/T 75—2024 (idx 82) which FAILED.

# So 4 remaining:
# 1. SL/T 609-2025 (idx 29)
# 2. SL/T 846-2025 (idx 45)
# 3. SL/T 840-2025 (idx 55)
# 4. SL/T 75—2024 (idx 82)

# The "5" might have been my miscount. Let me just use these 4.

targets_data = [
    (29, "SL/T 609-2025", "水利水电工程鱼道设计导则"),
    (45, "SL/T 846-2025", "水利重要数据安全保护要求"),
    (55, "SL/T 840-2025", "水库防洪抢险技术导则"),
    (82, "SL/T 75—2024", "水闸技术管理规程"),
]

targets = []
for idx, code, name in targets_data:
    row = df.iloc[idx]
    targets.append({
        "标准号": str(row["标准号"]).strip(),
        "标准名称": str(row["标准名称"]).strip(),
        "hash_id": str(row["hash_id"]).strip(),
    })

logger.info(f"共 {len(targets)} 项待重试(每项独立重启浏览器)")

for i, t in enumerate(targets, 1):
    code, name, hash_id = t["标准号"], t["标准名称"], t["hash_id"]
    new_name = make_custom_filename(code, name)
    new_path = Path(PDF_DIR) / new_name

    if new_path.exists():
        logger.info(f"[{i}/{len(targets)}] 已存在，删除旧文件重新下载: {new_name}")
        new_path.unlink()

    logger.info(f"[{i}/{len(targets)}] 重试: {code} - {name}")

    # 每项独立启动/关闭浏览器
    scraper = IndustryStandardScraper()
    scraper.start_browser()
    try:
        pdf_path, note = scraper.download_pdf(hash_id, code, name)
        if pdf_path:
            orig = Path(pdf_path)
            if orig.exists():
                orig.rename(new_path)
            logger.info(f"  ✓ 成功: {new_name}")
        else:
            logger.warning(f"  ✗ 仍失败: {note}")
    finally:
        scraper.close_browser()

    if i < len(targets):
        random_delay((3, 5))

logger.info(f"重试完成，共处理 {len(targets)} 项")
