# 本地 PaddleX 资源目录

将 `PADDLE_PDX_CACHE_HOME` 指向本目录后，模型与字体都会保存在项目内，便于打包进独立程序。

## 目录结构

```
paddlex_models/
├── official_models/     # 推理模型（按模型名分子目录）
│   ├── PP-OCRv5_server_det/
│   └── PP-OCRv5_server_rec/
└── fonts/
    └── simfang.ttf      # 可视化标注用字体
```

## 配置方式（推荐）

在项目根目录的 **`paddleocr.local.yaml`** 中设置：

```yaml
paddlex:
  cache_home: paddlex_models
  disable_model_source_check: true
```

`import paddleocr` 或运行 `paddleocr` CLI 时会自动加载，无需设置环境变量。

## 初始化（从用户目录复制）

已在本机 `~/.paddlex` 下载过模型时：

```powershell
.\scripts\setup_local_models.ps1
```

## 打包说明

将 **`paddleocr.local.yaml`** 与 **`paddlex_models/`** 放在可执行文件同级目录：

```python
import paddleocr  # 自动读取同目录下的 paddleocr.local.yaml
```

或使用 `scripts/paddlex_bootstrap.py` 在自定义入口中提前加载配置。

## 启动桌面应用

- Windows：双击 `run_desktop.bat` 或运行 `scripts\run_desktop.bat`
- Linux/macOS：`./scripts/run_desktop.sh`
