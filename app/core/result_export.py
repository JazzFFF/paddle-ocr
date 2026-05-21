"""Export OCR results to CSV / PDF / DOC / Markdown."""

from __future__ import annotations

import csv
import html
import json
from pathlib import Path
from app.core.ocr_service import OcrResultData
from app.core.result_editor import (
    ExportMode,
    ExportPayload,
    LayoutExportPayload,
    build_export_payload,
    build_layout_export_payload,
)

ExportFormat = str  # "csv" | "pdf" | "doc" | "md"

_FORMAT_FILTERS: dict[str, str] = {
    "csv": "CSV (*.csv)",
    "pdf": "PDF (*.pdf)",
    "doc": "Word 文档 (*.docx)",
    "md": "Markdown (*.md)",
}


def format_filter(fmt: ExportFormat) -> str:
    return _FORMAT_FILTERS.get(fmt, "所有文件 (*.*)")


def default_extension(fmt: ExportFormat) -> str:
    return {
        "csv": ".csv",
        "pdf": ".pdf",
        "doc": ".docx",
        "md": ".md",
    }.get(fmt, ".txt")


def export_result(
    result: OcrResultData,
    path: Path,
    fmt: ExportFormat,
    *,
    export_mode: ExportMode = "list",
    title: str = "",
    source_name: str = "",
    line_indices: set[int] | None = None,
) -> None:
    """
    Export *result*.

    *export_mode*:
      - ``layout``: 排版视图 — 按视觉行、制表符排版导出
      - ``list``: 列表视图 — 按 OCR 文字块明细导出
    """
    path = Path(path)
    if export_mode == "layout":
        payload = build_layout_export_payload(result, line_indices)
        if not payload.rows:
            raise ValueError("没有可导出的行")
        writers = {
            "csv": _export_layout_csv,
            "md": _export_layout_md,
            "doc": _export_layout_doc,
            "pdf": _export_layout_pdf,
        }
    else:
        payload = build_export_payload(result, line_indices)
        if not payload.lines:
            raise ValueError("没有可导出的行")
        writers = {
            "csv": _export_list_csv,
            "md": _export_list_md,
            "doc": _export_list_doc,
            "pdf": _export_list_pdf,
        }
    writer = writers.get(fmt)
    if writer is None:
        raise ValueError(f"Unsupported format: {fmt}")
    writer(payload, path, title=title, source_name=source_name)


# --- List mode (OCR line detail) ---


def _export_list_csv(
    payload: ExportPayload,
    path: Path,
    *,
    title: str = "",
    source_name: str = "",
) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["序号", "文本", "置信度", "坐标框"])
        for i, ln in enumerate(payload.lines, start=1):
            box = json.dumps(ln.box, ensure_ascii=False) if ln.box else ""
            score = f"{ln.score:.4f}" if ln.score is not None else ""
            writer.writerow([i, ln.text, score, box])


def _export_list_md(
    payload: ExportPayload,
    path: Path,
    *,
    title: str = "",
    source_name: str = "",
) -> None:
    name = source_name or Path(payload.source_path).name
    heading = title or f"OCR 识别结果（列表） — {name}"
    lines_out = [
        f"# {heading}",
        "",
        f"- **来源**: `{name}`",
        f"- **文字块数**: {len(payload.lines)}",
        "",
        "| 序号 | 文本 | 置信度 |",
        "| ---: | --- | ---: |",
    ]
    for i, ln in enumerate(payload.lines, start=1):
        score = f"{ln.score:.4f}" if ln.score is not None else ""
        text = ln.text.replace("|", "\\|")
        lines_out.append(f"| {i} | {text} | {score} |")
    path.write_text("\n".join(lines_out), encoding="utf-8")


def _build_list_html(
    payload: ExportPayload,
    *,
    title: str = "",
    source_name: str = "",
) -> str:
    name = html.escape(source_name or Path(payload.source_path).name)
    heading = html.escape(title or f"OCR 识别结果（列表） — {name}")
    rows_html = []
    for i, ln in enumerate(payload.lines, start=1):
        score = f"{ln.score:.4f}" if ln.score is not None else ""
        rows_html.append(
            "<tr>"
            f"<td>{i}</td>"
            f"<td>{html.escape(ln.text)}</td>"
            f"<td>{score}</td>"
            "</tr>"
        )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"/><title>{heading}</title>
<style>
body {{ font-family: "Microsoft YaHei", sans-serif; margin: 24px; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border: 1px solid #ddd; padding: 6px 10px; }}
th {{ background: #f0f0f0; }}
</style></head>
<body>
<h1>{heading}</h1>
<p>来源：{name} · 共 {len(payload.lines)} 个文字块</p>
<table>
<thead><tr><th>序号</th><th>文本</th><th>置信度</th></tr></thead>
<tbody>{"".join(rows_html)}</tbody>
</table>
</body></html>"""


def _export_list_pdf(
    payload: ExportPayload,
    path: Path,
    *,
    title: str = "",
    source_name: str = "",
) -> None:
    _print_html_to_pdf(
        _build_list_html(payload, title=title, source_name=source_name), path
    )


def _export_list_doc(
    payload: ExportPayload,
    path: Path,
    *,
    title: str = "",
    source_name: str = "",
) -> None:
    document = _new_document()
    name = source_name or Path(payload.source_path).name
    heading = title or f"OCR 识别结果（列表） — {name}"
    document.add_heading(heading, level=0)
    document.add_paragraph(f"来源：{name}    文字块数：{len(payload.lines)}")
    document.add_heading("明细", level=1)
    table = document.add_table(rows=1, cols=3)
    table.style = "Table Grid"
    hdr = table.rows[0].cells
    hdr[0].text, hdr[1].text, hdr[2].text = "序号", "文本", "置信度"
    for i, ln in enumerate(payload.lines, start=1):
        row = table.add_row().cells
        row[0].text = str(i)
        row[1].text = ln.text
        row[2].text = f"{ln.score:.4f}" if ln.score is not None else ""
    document.save(str(path))


# --- Layout mode (visual row / tab-separated) ---


def _export_layout_csv(
    payload: LayoutExportPayload,
    path: Path,
    *,
    title: str = "",
    source_name: str = "",
) -> None:
    max_cols = max((len(r.cells) for r in payload.rows), default=0)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        headers = ["视觉行"] + [f"列{i}" for i in range(1, max_cols + 1)] + ["排版文本"]
        writer.writerow(headers)
        for row in payload.rows:
            cells = [c.text for c in row.cells]
            padded = cells + [""] * (max_cols - len(cells))
            writer.writerow([row.row_number, *padded, row.text])


def _export_layout_md(
    payload: LayoutExportPayload,
    path: Path,
    *,
    title: str = "",
    source_name: str = "",
) -> None:
    name = source_name or Path(payload.source_path).name
    heading = title or f"OCR 识别结果（排版） — {name}"
    lines_out = [
        f"# {heading}",
        "",
        f"- **来源**: `{name}`",
        f"- **视觉行数**: {len(payload.rows)}",
        "",
        "## 排版文本",
        "",
        "```",
        payload.display_text,
        "```",
        "",
        "## 按行明细（制表符分隔同列）",
        "",
        "| 视觉行 | 排版文本 |",
        "| ---: | --- |",
    ]
    for row in payload.rows:
        text = row.text.replace("|", "\\|")
        lines_out.append(f"| {row.row_number} | {text} |")
    path.write_text("\n".join(lines_out), encoding="utf-8")


def _build_layout_html(
    payload: LayoutExportPayload,
    *,
    title: str = "",
    source_name: str = "",
) -> str:
    name = html.escape(source_name or Path(payload.source_path).name)
    heading = html.escape(title or f"OCR 识别结果（排版） — {name}")
    layout_block = html.escape(payload.display_text).replace("\n", "<br>\n")
    rows_html = []
    for row in payload.rows:
        rows_html.append(
            "<tr>"
            f"<td>{row.row_number}</td>"
            f"<td style='white-space:pre-wrap'>{html.escape(row.text)}</td>"
            "</tr>"
        )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head><meta charset="utf-8"/><title>{heading}</title>
<style>
body {{ font-family: "Microsoft YaHei", sans-serif; margin: 24px; color: #222; }}
.layout {{ background: #fafafa; border: 1px solid #e0e0e0; padding: 12px; border-radius: 6px;
  line-height: 1.8; white-space: pre-wrap; font-family: Consolas, "Microsoft YaHei", monospace; }}
table {{ border-collapse: collapse; width: 100%; margin-top: 16px; }}
th, td {{ border: 1px solid #ddd; padding: 8px 10px; }}
th {{ background: #f0f0f0; }}
</style></head>
<body>
<h1>{heading}</h1>
<p>来源：{name} · 共 {len(payload.rows)} 个视觉行</p>
<h2>排版文本</h2>
<div class="layout">{layout_block}</div>
<h2>按行明细</h2>
<table>
<thead><tr><th>视觉行</th><th>排版文本</th></tr></thead>
<tbody>{"".join(rows_html)}</tbody>
</table>
</body></html>"""


def _export_layout_pdf(
    payload: LayoutExportPayload,
    path: Path,
    *,
    title: str = "",
    source_name: str = "",
) -> None:
    _print_html_to_pdf(
        _build_layout_html(payload, title=title, source_name=source_name), path
    )


def _export_layout_doc(
    payload: LayoutExportPayload,
    path: Path,
    *,
    title: str = "",
    source_name: str = "",
) -> None:
    document = _new_document()
    name = source_name or Path(payload.source_path).name
    heading = title or f"OCR 识别结果（排版） — {name}"
    document.add_heading(heading, level=0)
    document.add_paragraph(f"来源：{name}    视觉行数：{len(payload.rows)}")

    document.add_heading("排版文本", level=1)
    for line in payload.display_text.splitlines() or [""]:
        p = document.add_paragraph(line)
        p.paragraph_format.left_indent = None

    document.add_heading("按行明细", level=1)
    table = document.add_table(rows=1, cols=2)
    table.style = "Table Grid"
    table.rows[0].cells[0].text = "视觉行"
    table.rows[0].cells[1].text = "排版文本"
    for row in payload.rows:
        cells = table.add_row().cells
        cells[0].text = str(row.row_number)
        cells[1].text = row.text

    document.save(str(path))


def _new_document():
    try:
        from docx import Document
    except ImportError as exc:
        raise ImportError(
            "导出 Word 需要 python-docx，请执行: pip install python-docx"
        ) from exc
    return Document()


def _print_html_to_pdf(html_body: str, path: Path) -> None:
    from PySide6.QtGui import QTextDocument
    from PySide6.QtPrintSupport import QPrinter

    doc = QTextDocument()
    doc.setHtml(html_body)
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(path))
    doc.print_(printer)
