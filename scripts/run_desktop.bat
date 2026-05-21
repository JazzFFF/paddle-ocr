@echo off
REM Launch PaddleOCR desktop GUI (reads paddleocr.local.yaml automatically).
setlocal EnableExtensions

cd /d "%~dp0.."
set "PROJECT_ROOT=%CD%"

set "PYTHON=%PROJECT_ROOT%\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    set "PYTHON=python"
)

cd /d "%PROJECT_ROOT%"
"%PYTHON%" -m app.main
set "EXIT_CODE=%ERRORLEVEL%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo [错误] 程序退出，代码: %EXIT_CODE%
    pause
)

endlocal & exit /b %EXIT_CODE%
