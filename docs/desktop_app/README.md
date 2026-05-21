# PaddleOCR 桌面应用 — 设计文档索引

[English user guide](../../readme/README_desktop_en.md) · [中文使用说明](../../readme/README_desktop_cn.md)

本目录为 **PySide6 桌面 OCR 工具** 的产品与技术设计文档，与上游 PaddleOCR 使用文档（`docs/version3.x/`）相互独立。
## 文档列表

| 文档 | 说明 |
|------|------|
| [01-需求功能说明.md](./01-需求功能说明.md) | 功能范围、优先级、界面草图、验收标准、版本规划 |
| [02-技术栈与实现路线.md](./02-技术栈与实现路线.md) | PySide6 + PaddleOCR + SQLite 架构、目录规划、分阶段实现与打包 |
| [03-数据库设计.md](./03-数据库设计.md) | SQLite 表结构、索引、迁移与 yaml 配置边界 |

## 当前仓库已就绪的基础能力

- `paddleocr.local.yaml.example` — 配置模板（复制为 `paddleocr.local.yaml`，勿提交本地文件）
- `paddlex_models/` — 本地模型目录（权重需自行下载，见 README）
- `paddleocr/_utils/local_config.py` — 配置加载实现
- `.venv` — 开发环境

## 运行桌面应用（v0.1 MVP）

安装 UI 依赖（首次）：

```bash
pip install -r requirements-desktop.txt
```

### Windows

```bat
REM 双击项目根目录 run_desktop.bat，或：
scripts\run_desktop.bat
```

```powershell
.\scripts\run_desktop.ps1
```

### Linux / macOS

```bash
chmod +x scripts/run_desktop.sh
./scripts/run_desktop.sh
```

### 通用（任意平台）

```bash
python -m app.main
```

## 实现状态

- [x] 阶段 1 MVP：`app/` 单图识别、历史 SQLite、导出 TXT、历史对话框
- [x] 多图上传：`data/uploads/` 本地保存 + 左侧列表管理
- [x] 异步队列：依次识别，结果按任务 ID 隔离，与图片一一对应
- [ ] 阶段 2：文件夹批量导入增强
- [ ] 阶段 3：设置页
- [ ] 阶段 4：PyInstaller 打包
