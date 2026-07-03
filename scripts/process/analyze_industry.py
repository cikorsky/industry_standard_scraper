"""
行业标准清单爬取 + PDF可获取性分析工具

用法:
    python scripts/process/analyze_industry.py <行业代码> <行业名称>

示例:
    python scripts/process/analyze_industry.py DL 电力
    python scripts/process/analyze_industry.py NB 能源

流程:
    1. 爬取指定行业的完整标准清单 (复用 scraper 列表页逻辑)
    2. 遍历访问在线预览页，检测 PDF 状态: 未公开 / 可下载(需验证码)
    3. 含断点续检支持，不实际下载 PDF
    4. 输出: output/{code}_standards.xlsx + {code}_standards.csv

输出列说明:
    - 基础信息: 序号, 标准号, 标准名称, 行业领域, 状态, hash_id
    - PDF状态: 未公开(原因) / 可下载(需验证码) / 需人工确认 / 检查失败
    - 建议命名: 按水利行业规则预生成的文件名 (供后续下载参考)

命名规则 (参考水利 SL):
    (1) 标准号中的 / 省略, 如 DL/T → DLT
    (2) 代码与编号之间 1 位半角空格
    (3) 标准号与名称之间 1 位半角空格
    (4) 名称后紧跟 [S]，无空格
"""
import sys
import os
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT))
import re
import json
import time
from pathlib import Path
from typing import Optional, Tuple

project_dir = str(PROJECT_ROOT)

# ============================================================
# 第一阶段: 参数解析 & 动态配置
# ============================================================
INDUSTRY_CODE = (sys.argv[1] if len(sys.argv) > 1 else "DL").upper()
INDUSTRY_NAME = sys.argv[2] if len(sys.argv) > 2 else "电力"
CSV_FILE = f"{INDUSTRY_CODE.lower()}_standards.csv"
XLSX_FILE = f"{INDUSTRY_CODE.lower()}_standards.xlsx"

# 动态修补 config (必须在导入其他模块之前)
import config
config.FILTER_CONFIG["industry_code"] = INDUSTRY_CODE
config.FILTER_CONFIG["department"] = None
config.FILTER_CONFIG["status"] = None

# 使用 py313 虚拟环境 (含 ddddocr)
VENV_PYTHON = os.path.join(project_dir, "venv_py313", "bin", "python")

# 现在可以安全导入其他模块
from scraper import IndustryStandardScraper
from utils import setup_logger, random_delay, sanitize_filename
from config import (
    PDF_DIR, OUTPUT_DIR, ONLINE_URL_TEMPLATE,
    DELAY_CONFIG, BROWSER_CONFIG, LIST_URL
)

logger = setup_logger(f"{INDUSTRY_CODE.lower()}_analyzer")


# ============================================================
# 文件名生成 (参考水利行业命名规则)
# ============================================================
def make_custom_filename(std_code: str, std_name: str) -> str:
    """
    生成规范化文件名:
      DL/T 847-2025 → DLT 847-2025 标准名称[S].pdf
      NB/T 12345-2022 → NBT 12345-2022 标准名称[S].pdf
    规则:
      (1) / 省略
      (2) 代码与编号间 1 位空格
      (3) 编号与名称间 1 位空格
      (4) 名称后紧跟 [S]
    """
    s = std_code.replace('/', '')
    s = s.replace('—', '-').replace('－', '-')
    s = re.sub(r'^([A-Z]+)(\d)', r'\1 \2', s)
    name = std_name.replace('/', '_').replace('"', "'")
    raw = f"{s.strip()} {name}[S]"
    safe = sanitize_filename(raw)
    return f"{safe}.pdf"


# ============================================================
# 第二阶段: 爬取标准清单
# ============================================================
def scrape_standard_list() -> list:
    """
    爬取行业标准清单 (仅列表页, 不含详情/PDF)

    Returns:
        standards: list[dict], 每条包含序号/标准号/标准名称/hash_id 等
    """
    scraper = IndustryStandardScraper()
    all_standards = []

    try:
        logger.info("=" * 60)
        logger.info(f"开始爬取 {INDUSTRY_NAME}({INDUSTRY_CODE}) 标准清单")
        logger.info("=" * 60)

        scraper.start_browser()
        scraper.page.goto(LIST_URL)

        # 应用筛选条件 (industry_code 已在 config 中设置)
        scraper.apply_filters()

        total_pages = scraper.get_total_pages()
        logger.info(f"共 {total_pages} 页数据")

        for page_num in range(1, total_pages + 1):
            standards = scraper.scrape_list_page(page_num)
            all_standards.extend(standards)

            for std in standards:
                scraper.data_processor.add_standard(std)

            scraper.data_processor.save_checkpoint()

            if page_num < total_pages:
                random_delay(DELAY_CONFIG["list_page"])

        logger.info(f"清单爬取完成: 共 {len(all_standards)} 条标准")

        # 先保存两个 1 级文件
        csv_path = os.path.join(OUTPUT_DIR, CSV_FILE)
        xlsx_path = os.path.join(OUTPUT_DIR, XLSX_FILE)

        scraper.data_processor.export_to_excel(xlsx_path)
        scraper.data_processor.export_to_csv(csv_path)

        logger.info(f"Excel 已保存: {xlsx_path}")
        logger.info(f"CSV 已保存: {csv_path}")

    except KeyboardInterrupt:
        logger.warning("用户中断清单爬取")
    except Exception as e:
        logger.error(f"清单爬取失败: {e}", exc_info=True)
    finally:
        scraper.close_browser()

    return all_standards


# ============================================================
# 第三阶段: PDF 可获取性检查 (不下载)
# ============================================================
def load_standards_from_checkpoint() -> list:
    """从 checkpoint 恢复或从 CSV 加载标准列表"""
    checkpoint_path = os.path.join(OUTPUT_DIR, f"{INDUSTRY_CODE.lower()}_checkpoint.json")

    # 优先从 JSON checkpoint 恢复
    if os.path.exists(checkpoint_path):
        with open(checkpoint_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        logger.info(f"从 checkpoint 恢复: {len(data)} 条 (含 PDF 状态)")
        return data

    # 从 CSV 加载
    csv_path = os.path.join(OUTPUT_DIR, CSV_FILE)
    if not os.path.exists(csv_path):
        logger.error(f"CSV 文件不存在: {csv_path}")
        return []

    import pandas as pd
    df = pd.read_csv(csv_path)
    standards = df.to_dict("records")
    logger.info(f"从 CSV 加载: {len(standards)} 条标准")
    return standards


def check_pdf_status(scraper: IndustryStandardScraper, hash_id: str, std_code: str) -> Tuple[str, str]:
    """
    检查单个标准的 PDF 可获取性 (快速模式)

    Returns:
        (status, detail)
        status: "未公开" / "可下载" / "需人工确认" / "检查失败"
        detail: 具体原因或说明
    """
    online_url = ONLINE_URL_TEMPLATE.format(hash_id=hash_id)

    try:
        # 快速导航: 只等 DOM 就绪即可检查，无需等待所有资源加载
        scraper.page.goto(online_url, wait_until="domcontentloaded")
        scraper.page.wait_for_timeout(500)

        # 同时检查 未公开提示 和 验证码弹窗 (使用 JS 一次调用更快)
        result = scraper.page.evaluate("""() => {
            // 检查 未公开
            const tip = document.querySelector('.tip h3');
            if (tip) {
                const txt = tip.textContent || '';
                if (txt.includes('未公开') || txt.includes('不公开')) {
                    const p = document.querySelector('.tip p');
                    const reason = p ? p.textContent.trim() : '原因未知';
                    return { status: 'not_public', detail: reason };
                }
            }
            // 检查 验证码输入框
            const captcha = document.getElementById('captcha-input');
            if (captcha) {
                return { status: 'downloadable', detail: '需验证码' };
            }
            // 检查是否有其他不可下载提示
            const body = document.body;
            if (body && body.innerText.includes('无法访问')) {
                return { status: 'unknown', detail: '页面无法访问' };
            }
            return { status: 'unknown', detail: '无未公开提示且无验证码框' };
        }""")

        if result["status"] == "not_public":
            detail = result["detail"]
            if detail == "无":
                detail = "未公开(无原因)"
            elif "采标标准" in detail:
                detail = "未公开(采标标准)"
            else:
                detail = f"未公开({detail})" if "未公开" not in detail else detail
            logger.debug(f"  [{std_code}] {detail}")
            return "未公开", detail

        elif result["status"] == "downloadable":
            logger.debug(f"  [{std_code}] 可下载(需验证码)")
            return "可下载", "需验证码"

        else:
            logger.debug(f"  [{std_code}] 需人工确认")
            return "需人工确认", result["detail"]

    except Exception as e:
        logger.error(f"  [{std_code}] 检查失败: {e}")
        return "检查失败", str(e)


def check_all_pdfs(standards: list) -> list:
    """
    遍历所有标准检查 PDF 状态

    Returns:
        更新后的 standards (添加了 PDF状态, PDF状态说明, 建议命名 字段)
    """
    # 过滤出已有 PDF 状态且不为空的项（断点续检）
    remaining = []
    for s in standards:
        if s.get("PDF状态") and s["PDF状态"] not in ("", None):
            continue
        remaining.append(s)

    if not remaining:
        logger.info("所有标准已检查过 PDF 状态，无需重复检查")
        return standards

    total = len(standards)
    checked_count = total - len(remaining)
    logger.info(f"待检查 PDF 状态: {len(remaining)}/{total} 条")

    scraper = IndustryStandardScraper()
    checkpoint_path = os.path.join(OUTPUT_DIR, f"{INDUSTRY_CODE.lower()}_checkpoint.json")

    try:
        scraper.start_browser()

        for idx, std in enumerate(remaining, 1):
            current_num = checked_count + idx
            std_code = str(std.get("标准号", "")).strip()
            std_name = str(std.get("标准名称", "")).strip()
            hash_id = str(std.get("hash_id", "")).strip()

            logger.info(f"[{current_num}/{total}] {std_code} - {std_name}")

            if not hash_id:
                std["PDF状态"] = "检查失败"
                std["PDF状态说明"] = "无 hash_id"
                logger.warning(f"  [{std_code}] 无 hash_id，跳过")
            else:
                status, detail = check_pdf_status(scraper, hash_id, std_code)
                std["PDF状态"] = status
                std["PDF状态说明"] = detail

            # 生成建议命名
            std["建议命名"] = make_custom_filename(std_code, std_name)

            # 每 10 条保存一次 checkpoint
            if idx % 10 == 0:
                with open(checkpoint_path, "w", encoding="utf-8") as f:
                    json.dump(standards, f, ensure_ascii=False, indent=2)
                logger.info(f"  >>> checkpoint 已保存 ({current_num}/{total})")

            if idx < len(remaining):
                random_delay((1, 2))

        # 最终保存
        with open(checkpoint_path, "w", encoding="utf-8") as f:
            json.dump(standards, f, ensure_ascii=False, indent=2)
        logger.info("PDF 状态检查完成")

    except KeyboardInterrupt:
        logger.warning("用户中断 PDF 检查")
        with open(checkpoint_path, "w", encoding="utf-8") as f:
            json.dump(standards, f, ensure_ascii=False, indent=2)
        logger.info("中断前已保存 checkpoint")
    except Exception as e:
        logger.error(f"PDF 检查异常: {e}", exc_info=True)
    finally:
        scraper.close_browser()

    return standards


# ============================================================
# 第四阶段: 导出与分析报告
# ============================================================
def export_results(standards: list) -> None:
    """导出分析结果到 Excel/CSV"""
    import pandas as pd

    if not standards:
        logger.warning("无数据可导出")
        return

    # 定义列顺序
    columns = [
        "序号", "标准号", "标准名称", "行业领域", "状态",
        "PDF状态", "PDF状态说明", "建议命名", "hash_id", "详情页链接"
    ]

    df = pd.DataFrame(standards)

    # 补齐缺失列
    for col in columns:
        if col not in df.columns:
            df[col] = ""

    existing_cols = [c for c in columns if c in df.columns]
    df = df[existing_cols]

    xlsx_path = os.path.join(OUTPUT_DIR, XLSX_FILE)
    csv_path = os.path.join(OUTPUT_DIR, CSV_FILE)

    # 添加筛选列高亮 (通过额外 workaround)
    df.to_excel(xlsx_path, index=False, engine="openpyxl")
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")

    logger.info(f"Excel 已更新: {xlsx_path}")
    logger.info(f"CSV 已更新: {csv_path}")


def print_report(standards: list) -> None:
    """打印 PDF 可获取性分析报告"""
    if not standards:
        return

    total = len(standards)
    status_count = {}
    for s in standards:
        st = s.get("PDF状态", "未检查")
        status_count[st] = status_count.get(st, 0) + 1

    print("\n" + "=" * 60)
    print(f"📊 {INDUSTRY_NAME}({INDUSTRY_CODE}) 标准 PDF 可获取性分析报告")
    print("=" * 60)
    print(f"  标准总数:    {total}")
    print(f"  可下载:      {status_count.get('可下载', 0)}")
    print(f"  未公开:      {status_count.get('未公开', 0)}")
    print(f"  需人工确认:  {status_count.get('需人工确认', 0)}")
    print(f"  检查失败:    {status_count.get('检查失败', 0)}")
    print(f"  未检查:      {status_count.get('未检查', 0)}")
    print("-" * 60)
    if status_count.get("未公开", 0) > 0:
        print("  未公开明细:")
        unclassified = {}
        for s in standards:
            if s.get("PDF状态") == "未公开":
                detail = s.get("PDF状态说明", "未知")
                unclassified[detail] = unclassified.get(detail, 0) + 1
        for reason, count in sorted(unclassified.items(), key=lambda x: -x[1]):
            print(f"    - {reason}: {count}")
    print("=" * 60 + "\n")

    # 保存报告到文件
    report_path = os.path.join(OUTPUT_DIR, f"{INDUSTRY_CODE.lower()}_report.txt")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(f"{INDUSTRY_NAME}({INDUSTRY_CODE}) 标准 PDF 可获取性分析报告\n")
        f.write(f"标准总数: {total}\n")
        f.write(f"可下载:   {status_count.get('可下载', 0)}\n")
        f.write(f"未公开:   {status_count.get('未公开', 0)}\n")
        f.write(f"需人工确认: {status_count.get('需人工确认', 0)}\n")
        f.write(f"检查失败: {status_count.get('检查失败', 0)}\n\n")
        if status_count.get("未公开", 0) > 0:
            f.write("未公开明细:\n")
            for s in standards:
                if s.get("PDF状态") == "未公开":
                    f.write(f"  {s.get('标准号','')}\t{s.get('标准名称','')}\t{s.get('PDF状态说明','')}\n")
    logger.info(f"报告已保存: {report_path}")


# ============================================================
# 主流程
# ============================================================
def main():
    logger.info(f"===== {INDUSTRY_NAME}({INDUSTRY_CODE}) 标准分析开始 =====")

    # 1) 检查是否已有清单 CSV
    csv_path = os.path.join(OUTPUT_DIR, CSV_FILE)
    if not os.path.exists(csv_path):
        logger.info(f"未找到现有清单，开始爬取 {INDUSTRY_CODE} 标准列表...")
        standards = scrape_standard_list()
        if not standards:
            logger.error("清单爬取失败，退出")
            return
    else:
        logger.info(f"使用现有清单: {csv_path}")
        import pandas as pd
        df = pd.read_csv(csv_path)
        standards = df.to_dict("records")
        logger.info(f"已加载 {len(standards)} 条标准")

    # 2) 检查 PDF 可获取性
    checkpoint_path = os.path.join(OUTPUT_DIR, f"{INDUSTRY_CODE.lower()}_checkpoint.json")
    if os.path.exists(checkpoint_path):
        logger.info(f"发现已有 checkpoint，恢复进度")
        with open(checkpoint_path, "r", encoding="utf-8") as f:
            standards = json.load(f)

    standards = check_all_pdfs(standards)

    # 3) 导出结果 + 打印报告
    export_results(standards)
    print_report(standards)

    # 4) 清理临时 checkpoint (最终保存 Excel/CSV 后 checkpoint 不再是必需的)
    # 但保留以防万一

    logger.info(f"===== {INDUSTRY_NAME}({INDUSTRY_CODE}) 标准分析完成 =====")


if __name__ == "__main__":
    main()
