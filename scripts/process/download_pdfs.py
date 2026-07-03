"""
下载 SL 水利标准 PDF (序号 1-113)
自定义命名规则：
  (1) 标准号中的 / 省略: SL/T → SLT
  (2) 代码与编号之间 1 位半角空格
  (3) 标准号与名称之间 1 位半角空格
  (4) 名称后紧跟 [S]，无空格
"""
import sys
import os
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
project_dir = str(PROJECT_ROOT)

import pandas as pd
from scraper import IndustryStandardScraper
from config import PDF_DIR
from utils import setup_logger, random_delay, sanitize_filename

logger = setup_logger("pdf_download")


def make_custom_filename(std_code: str, std_name: str) -> str:
    """
    按用户规则生成文件名:
    SL/T 847-2025 → SLT 847-2025 水利水电工程数字孪生设计导则[S].pdf
    """
    # 分离代码与编号部分
    code = std_code
    number = ""
    if std_code.startswith("SL/T") and len(std_code) > 4:
        code = "SL/T"
        rest = std_code[4:].lstrip()  # 去掉可能存在的空格
        number = rest
    elif std_code.startswith("SL") and len(std_code) > 2:
        code = "SL"
        rest = std_code[2:].lstrip()
        number = rest

    # 规则(1): 省略 /
    code_clean = code.replace("/", "")

    # 规则(2)(3)(4): 组装
    raw = f"{code_clean} {number} {std_name}[S]"
    safe = sanitize_filename(raw)
    return f"{safe}.pdf"


def main():
    csv_path = os.path.join(project_dir, "output", "standards.csv")
    df = pd.read_csv(csv_path)

    # 序号 1-113 (iloc 0:113)
    target = df.iloc[0:113]
    total = len(target)
    logger.info(f"共 {total} 项待下载")

    # 记录结果
    results = []

    scraper = IndustryStandardScraper()
    scraper.start_browser()

    try:
        for idx, (_, row) in enumerate(target.iterrows(), 1):
            std_code = str(row["标准号"]).strip()
            std_name = str(row["标准名称"]).strip()
            hash_id = str(row["hash_id"]).strip()

            new_name = make_custom_filename(std_code, std_name)
            new_path = Path(PDF_DIR) / new_name

            # 跳过已下载
            if new_path.exists():
                logger.info(f"[{idx}/{total}] 已存在，跳过: {new_name}")
                results.append((std_code, std_name, "success", "already_exists"))
                continue

            logger.info(f"[{idx}/{total}] 下载: {std_code} - {std_name}")

            pdf_path, note = scraper.download_pdf(hash_id, std_code, std_name)

            if pdf_path:
                orig = Path(pdf_path)
                if orig.exists():
                    orig.rename(new_path)
                logger.info(f"  ✓ 已保存: {new_name}")
                results.append((std_code, std_name, "success", ""))
            else:
                logger.warning(f"  ✗ 失败: {note}")
                results.append((std_code, std_name, "failed", note or ""))

            # 延迟
            if idx < total:
                random_delay((3, 5))

    except KeyboardInterrupt:
        logger.warning("用户中断")
    except Exception as e:
        logger.error(f"发生异常: {e}", exc_info=True)
    finally:
        scraper.close_browser()
        logger.info("浏览器已关闭")

    # 统计
    success = sum(1 for r in results if r[2] == "success")
    failed = sum(1 for r in results if r[2] == "failed")
    logger.info(f"下载完成: 成功 {success}, 失败 {failed}, 总计 {total}")


if __name__ == "__main__":
    main()
