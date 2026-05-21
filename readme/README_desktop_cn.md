# PaddleOCR 桌面版（开源）

<p align="center">
  <strong>基于 PaddleOCR 的离线 OCR 桌面应用 · 多图队列 · 排版审核 · 金额统计 · 多格式导出</strong>
</p>

<p align="center">
  <a href="./README_desktop_en.md">English</a> ·
  <a href="../docs/desktop_app/">设计文档</a> ·
  <a href="https://gitee.com/huazesec/paddle-ocr">Gitee 仓库</a>
</p>

---

## 项目简介

**PaddleOCR Desktop** 是在 [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) 之上构建的**完全开源**桌面工具，面向 Windows / Linux / macOS，适合个人与小团队处理截图、转账记录、发票等图片的文字识别与整理。

| 属性 | 说明 |
|------|------|
| **开发语言** | Python 3.8–3.12 |
| **GUI 框架** | PySide6（Qt6，LGPL） |
| **OCR 引擎** | PaddleOCR / PaddleX（PP-OCRv4 mobile 等） |
| **本地数据库** | SQLite |
| **许可证** | Apache License 2.0（与上游 PaddleOCR 一致） |
| **仓库** | https://gitee.com/huazesec/paddle-ocr |

## 核心功能

- **多图管理**：多选上传，图片保存至本地 `data/uploads/`，任务列表展示状态（待识别 / 识别中 / 已完成 / 失败）
- **异步识别队列**：串行 OCR，不阻塞界面；支持识别全部、识别选中、停止队列
- **排版视图**：按图片视觉行展示识别结果，支持按行勾选删除
- **列表视图**：按 OCR 文字块明细展示，勾选与排版视图**独立**，互不同步
- **金额统计**：从识别文本提取金额（转账 / 发票等），可勾选计入汇总，导出 CSV
- **多格式导出**：CSV、PDF、Word（.docx）、Markdown；排版视图按制表符排版导出，列表视图按明细导出；支持仅导出勾选行
- **识别历史**：SQLite 持久化，可检索、打开、删除
- **本地配置**：`paddleocr.local.yaml` 自动加载，无需环境变量；提供 `paddleocr.local.yaml.example` 模板

## 技术栈

```
┌─────────────────────────────────────────┐
│  PySide6 桌面 UI (app/ui/)              │
├─────────────────────────────────────────┤
│  业务层 app/core/ app/workers/          │
├─────────────────────────────────────────┤
│  SQLite  app/db/                        │
├─────────────────────────────────────────┤
│  PaddleOCR Python API  paddleocr/       │
├─────────────────────────────────────────┤
│  本地模型缓存  paddlex_models/ (自备)    │
└─────────────────────────────────────────┘
```

## 快速开始

### 1. 环境要求

- Python 3.8–3.12（推荐 3.10+）
- 已安装 PaddleOCR 依赖（见上游文档）或使用本项目虚拟环境

### 2. 安装

```bash
git clone https://gitee.com/huazesec/paddle-ocr.git
cd paddle-ocr

python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate

pip install -e .
pip install -r requirements-desktop.txt
```

### 3. 本地配置（必做）

```bash
copy paddleocr.local.yaml.example paddleocr.local.yaml   # Windows
# cp paddleocr.local.yaml.example paddleocr.local.yaml   # Linux/macOS
```

按需修改 `paddleocr.local.yaml`（**勿将含个人路径的本地文件提交到 Git**）。

### 4. 准备模型

首次使用需下载或复制 OCR 模型到 `paddlex_models/official_models/`，参见 [paddlex_models/README.md](../paddlex_models/README.md)。

Windows 可从已有缓存复制：

```powershell
.\scripts\setup_local_models.ps1
```

### 5. 启动桌面应用

**Windows**：双击 `run_desktop.bat`

```bat
scripts\run_desktop.bat
```

**Linux / macOS**：

```bash
chmod +x scripts/run_desktop.sh
./scripts/run_desktop.sh
```

**通用**：

```bash
python -m app.main
```

## 目录结构（桌面相关）

| 路径 | 说明 |
|------|------|
| `app/` | 桌面应用源码 |
| `app/main.py` | 入口 |
| `app/ui/` | 界面 |
| `app/core/` | OCR 封装、导出、金额解析 |
| `app/db/` | SQLite |
| `app/workers/` | 后台队列 |
| `docs/desktop_app/` | 产品设计文档 |
| `paddleocr.local.yaml.example` | 配置模板 |
| `requirements-desktop.txt` | UI 依赖 |
| `run_desktop.bat` | Windows 启动脚本 |

**不会提交到仓库的运行时数据**（已在 `.gitignore`）：`data/`、`logs/`、`output/`、`.venv/`、`paddleocr.local.yaml`、模型权重目录等。

## 配置说明

复制 `paddleocr.local.yaml.example` 为 `paddleocr.local.yaml` 后可配置：

- `paddlex.cache_home`：模型目录
- `ocr.device`：`cpu` / `gpu`
- `ocr.text_detection_model_name` / `text_recognition_model_name`：检测与识别模型
- `ocr.text_det_limit_side_len`：长边缩放，影响速度与精度

## 常见问题

**Q：识别很慢？**  
A：在本地配置中使用 `PP-OCRv4_mobile_det/rec`，并适当降低 `text_det_limit_side_len`。

**Q：导出 Word 失败？**  
A：执行 `pip install python-docx`。

**Q：排版视图与列表视图勾选不一致？**  
A：设计如此，两视图独立；导出时以**当前标签页**的勾选为准。

## 参与贡献

欢迎 Issue 与 Pull Request。请参阅 [CONTRIBUTING.md](../CONTRIBUTING.md)。

## 许可证

本项目基于 PaddleOCR，遵循 [Apache License 2.0](../LICENSE)。

## 关键词（便于检索）

PaddleOCR、OCR 桌面版、PySide6、Qt、Python OCR、离线识别、发票识别、转账截图、金额统计、开源 OCR、Gitee、批量识别、SQLite
