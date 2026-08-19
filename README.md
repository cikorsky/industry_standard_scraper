

# 行业标准信息爬虫 (Industry Standard Scraper) 

![GUI Screenshot](assets/gui_screenshot.png)

## 📌 项目简介

这是一个面向学习研究和资料归档场景的行业标准信息整理工具，可从 [行业标准信息服务平台](https://hbba.sacinfo.org.cn/) 查询标准列表、详情，并在符合目标网站规则和用户权限的前提下辅助保存公开资料。

v2.1 版本集成了 **PySide6 可视化界面** 和可选的 **ddddocr / EasyOCR / 人工输入** 验证码处理方式，便于在本地环境中低频、可控地整理标准信息。

## ✨ 核心功能

*   **GUI 可视化操作**：提供现代化的 Qt 界面，支持实时日志监控、进度显示和一键打开结果目录。
*   **验证码处理**：
    *   **ddddocr (推荐)**: 内置深度学习模型，无需配置（需 Python < 3.14 或使用打包版）。
    *   **EasyOCR**: 强大的备选方案，兼容性好，支持多种环境。
    *   **人工模式**: 当自动识别失败或不希望使用 OCR 时的兜底方案。
*   **精准筛选**：支持按**部委**（如应急管理部）、**行业代码**（如 AQ, HG）、**标准状态**（现行/废止）进行组合筛选。
*   **PDF 保存辅助**：在目标页面允许下载时，辅助保存 PDF 并自动重命名（格式：`标准号-标准名.pdf`）。
*   **检查点保存**：运行过程中会定期保存检查点，降低中断导致的数据丢失风险。
*   **访问节流**：内置随机延迟等基础节流设置，请根据目标网站规则合理配置访问频率。

---

## 🚀 快速开始

### 方式一：源码运行 (推荐)

由于不同系统环境差异，推荐直接通过源码运行，方便配置和更新。

#### 1. 环境准备

推荐使用 Python 3.10 - 3.13 版本 (Python 3.14 暂未完全兼容 ddddocr)。

```bash
# 1. 克隆项目
git clone https://github.com/cikorsky/industry_standard_scraper.git
cd industry_standard_scraper

# 2. 创建并激活虚拟环境 (强烈推荐)
python3.13 -m venv venv
source venv/bin/activate  # MacOS/Linux
# venv\Scripts\activate   # Windows

# 3. 安装运行依赖
pip install -r requirements.txt
playwright install chromium

# 可选: 开发/构建依赖
pip install -r requirements-dev.txt
pip install -r requirements-build.txt
```

#### 2. 启动程序

**启动可视化界面 (GUI):**
```bash
python gui_app.py
# 或使用脚本
./run_gui.sh
```

> `./run_gui.sh` 需要项目根目录下存在已安装依赖的 `venv_py313` 虚拟环境。

**启动命令行模式 (CLI):**
```bash
# 仅爬取清单 (极快)
python scraper_list_only.py --industry-code CH --status 现行

# 完整爬取 (含详情与 PDF 保存辅助)
python scraper.py --industry-code CH --status 现行 --show-browser

# 环境检查
python scripts/doctor.py
```

常用参数：`--department`、`--industry-code`、`--status`、`--headless`、`--show-browser`、`--ocr-engine`、`--page-size`、`--list-delay MIN MAX`、`--download-delay MIN MAX`。

---

## 📁 目录结构

```text
.
├── gui_app.py                 # GUI 主入口
├── scraper.py                 # 完整爬取入口
├── scraper_list_only.py       # 仅清单爬取入口
├── cli_options.py              # CLI 参数解析与运行配置覆盖
├── captcha_solver.py          # 验证码处理模块
├── data_processor.py          # 导出与检查点处理
├── config.py                  # 本地运行配置
├── scripts/
│   ├── doctor.py              # 本地环境检查
│   ├── process/               # 历史批处理、重试、行业专项分析脚本
│   ├── manual_tests/          # 需要联网/浏览器的手动冒烟测试
│   └── demo.sh                # 交互式本地演示脚本
├── assets/                    # README 与 GUI 使用的静态资源
└── local_artifacts/           # 本地输出、日志、构建产物归档；不作为源码发布面
```

核心公开入口保留在根目录；`scripts/process/` 中的脚本主要用于项目过程记录和特定批次处理，通常不是新用户的首选入口。程序运行时仍会按 `config.py` 在根目录下生成新的 `output/` 和 `logs/`，这些目录已被 `.gitignore` 忽略。

### 方式二：自行构建安装包

如果您需要生成独立的可执行文件（.app / .exe / .dmg）分发给其他机器使用，可以使用项目内置的构建脚本。

1.  **前提**: 确保已按照上述"源码运行"步骤安装好所有依赖环境。
2.  **构建**:
    *   **MacOS**: 运行 `python build_mac.py`，构建产物位于 `dist/` 目录 (包含 App 和 DMG)。
    *   **Windows**: 运行 `python build_win.py`，构建产物位于 `dist/` 目录。
3.  **注意**: 构建后的应用在首次运行时，如果提示找不到浏览器，请按照 FAQ Q4 处理。



---

## ⚙️ 配置指南

绝大部分配置可通过 GUI 界面的 **"高级选项"** 直接设置。如使用命令行或需深度定制，请修改 `config.py`。

### 1. 验证码与 OCR

在 `config.py` 中 `CAPTCHA_CONFIG` 控制 OCR 行为：

```python
CAPTCHA_CONFIG = {
    "ocr_engine": "ddddocr",   # 选项: 'ddddocr', 'easyocr', 'tesseract', 'manual'
    "retry": 3,                # 自动重试次数
    "easyocr_langs": ['en'],   # EasyOCR 语言
    "confidence_threshold": 0.6 # 置信度阈值
}
```

*   **ddddocr**: 速度快，适合作为首选 OCR 引擎。
*   **EasyOCR**: 需要下载模型（首次运行自动下载），准确率不错。
*   **Manual**: 终端弹出图片，人工输入。

### 2. 爬虫策略

```python
DELAY_CONFIG = {
    "list_page": (1, 2),      # 列表翻页随机延迟 (秒)
    "download": (3, 5),       # 下载间隔随机延迟 (秒)
}

BROWSER_CONFIG = {
    "headless": False,        # True=后台运行, False=显示浏览器窗口(便于调试)
    "timeout": 30000,
}
```

---

## ❓ 常见问题 (FAQ)

### Q1: 运行报错 `No module named ddddocr` 或安装失败？
**A**: `ddddocr` 目前对 Python 3.14+ 支持不佳。
*   **解决**: 请使用 Python 3.13 或更低版本创建虚拟环境。
*   **替代**: 在配置中切换为 `ocr_engine: "easyocr"`。

### Q2: PDF 下载失败或验证码一直错误？
**A**: 
1. 网站可能更新了验证码机制，请在 GUI 开启 "显示浏览器窗口" 观察情况。
2. 尝试增加 `DELAY_CONFIG` 中的延迟时间。
3. 切换 OCR 引擎或暂时使用 "Manual" 人工模式。

### Q3: 程序运行一半中断了怎么办？
**A**: 程序会定期保存进度到 `output/checkpoint.xlsx`。当前版本以保存检查点和最终导出为主，重新运行前建议先确认 `output/` 目录中的检查点和导出文件；自动恢复/跳过逻辑仍在持续完善中。

### Q4: 报错 `Executable doesn't exist` 或 `BrowserType.launch: ...`？
**A**: 这是因为 Playwright 找不到浏览器内核（Chromium）。
*   如果您使用的是安装包，请在终端（Terminal）运行：
    ```bash
    pip install playwright
    playwright install chromium
    ```
*   如果您是源码运行，请确保执行了 `playwright install chromium`。

---

## 📂 输出文件

所有结果保存在 `output/` 目录：
*   **Excel 清单**: 默认 `output/ch_standards.xlsx` (包含标准号、名称、状态、起草单位等详细信息)
*   **CSV 清单**: 默认 `output/ch_standards.csv`
*   **PDF 原文**: `output/pdfs/` (自动重命名的标准文件)
*   **运行日志**: 默认 `logs/ch_scraper.log`

---

## ❤️ 致谢

本项目使用了以下优秀的开源库：
*   [ddddocr](https://github.com/sml2h3/ddddocr): 极其优秀的通用验证码识别库。
*   [Playwright](https://playwright.dev/): 稳定高效的新一代浏览器自动化工具。
*   [PySide6](https://doc.qt.io/qtforpython/): 用于构建漂亮的跨平台 GUI。
*   [EasyOCR](https://github.com/JaidedAI/EasyOCR): 强大的多语言 OCR 库。
*   [Pandas](https://pandas.pydata.org/): 强大的数据分析和处理库。
*   [OpenCV](https://opencv.org/): 计算机视觉库，用于验证码图像预处理。
*   [Pillow](https://python-pillow.org/): Python 图像处理库。
*   [NumPy](https://numpy.org/): 科学计算基础库。

## 🤝 贡献

欢迎提交 issue 和 PR。开发前请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)，并避免提交日志、导出文件、PDF、截图、虚拟环境或构建产物。

## ⚠️ 免责声明

本工具仅供技术学习、科研归档和个人资料整理使用。使用者应自行确认目标网站的服务条款、`robots.txt`、版权要求和下载权限，合理控制访问频率，避免对目标服务器造成压力。请勿将本工具用于商业用途、批量滥用、绕过访问限制或任何非法用途。

## 📄 许可证

[MIT License](LICENSE)
