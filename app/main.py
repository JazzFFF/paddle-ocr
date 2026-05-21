"""Desktop application entry point."""

from __future__ import annotations

import logging
import sys


def _setup_logging() -> None:
    from app.core.paths import get_log_file, get_logs_dir

    get_logs_dir()
    log_file = get_log_file()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )


def main() -> int:
    from PySide6.QtWidgets import QApplication

    from app.core.paths import get_app_root, get_config_path

    # Apply yaml before any paddlex import
    from paddleocr._utils.local_config import apply_local_config

    config_path = get_config_path()
    if not config_path.is_file():
        print(f"警告: 未找到配置文件 {config_path}", file=sys.stderr)
    apply_local_config(config_path if config_path.is_file() else None)

    _setup_logging()
    logger = logging.getLogger("app.main")
    logger.info("App root: %s", get_app_root())

    from app.db.connection import close_database, init_database
    from app.db.repository import HistoryRepository, SettingsRepository
    from app.db.task_repository import ImageTaskRepository
    from app.ui.main_window import MainWindow

    init_database()
    settings_repo = SettingsRepository()
    history_repo = HistoryRepository()
    task_repo = ImageTaskRepository(history_repo)

    app = QApplication(sys.argv)
    app.setApplicationName("PaddleOCR Desk")
    app.setOrganizationName("PaddleOCR")

    window = MainWindow(settings_repo, history_repo, task_repo)
    window.show()

    code = app.exec()
    close_database()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
