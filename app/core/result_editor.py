"""Edit OCR result lines (remove, reindex, rebuild layout text)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.core.layout_utils import attach_layout, build_layout_full_text
from app.core.ocr_service import OcrLine, OcrResultData

ExportMode = Literal["layout", "list"]


def remove_lines_by_index(
    result: OcrResultData, line_indices: set[int]
) -> OcrResultData:
    """Remove lines whose ``line_index`` is in *line_indices*; rebuild layout."""
    if not line_indices:
        return result

    kept = [ln for ln in result.lines if ln.line_index not in line_indices]
    for i, ln in enumerate(kept):
        ln.line_index = i

    result.lines = kept
    result.layout_rows = []
    result.orphan_lines = []
    result.layout_full_text = ""
    attach_layout(result)
    result.full_text = "\n".join(ln.text for ln in kept if ln.text)

    scores = [ln.score for ln in kept if ln.score is not None]
    result.avg_score = sum(scores) / len(scores) if scores else None
    return result


@dataclass
class ExportPayload:
    """Subset of OCR result used for file export."""

    source_path: str
    lines: list[OcrLine]
    display_text: str


def build_export_payload(
    result: OcrResultData, line_indices: set[int] | None = None
) -> ExportPayload:
    """Build export data; *line_indices* ``None`` means all lines."""
    if line_indices is None:
        lines = list(result.lines)
        text = result.display_text()
    else:
        lines = sorted(
            (ln for ln in result.lines if ln.line_index in line_indices),
            key=lambda ln: ln.line_index,
        )
        if not lines:
            return ExportPayload(
                source_path=result.source_path, lines=[], display_text=""
            )
        temp = OcrResultData(
            source_path=result.source_path,
            status=result.status,
            lines=lines,
        )
        attach_layout(temp)
        text = temp.display_text() or "\n".join(ln.text for ln in lines if ln.text)
    return ExportPayload(
        source_path=result.source_path,
        lines=lines,
        display_text=text,
    )


@dataclass
class LayoutExportRow:
    """One visual row in layout export."""

    row_number: int
    cells: list[OcrLine]
    text: str  # tab-joined cell texts (layout format)


@dataclass
class LayoutExportPayload:
    """Layout-oriented export: one entry per visual row."""

    source_path: str
    rows: list[LayoutExportRow]
    display_text: str


def _layout_row_text(row: list[OcrLine]) -> str:
    return "\t".join(cell.text for cell in row if cell.text)


def _collect_visual_rows(result: OcrResultData) -> list[list[OcrLine]]:
    if not result.layout_rows:
        attach_layout(result)
    rows = [list(r) for r in result.layout_rows]
    for line in result.orphan_lines:
        rows.append([line])
    return rows


def _visual_row_selected(row: list[OcrLine], checked_line_indices: set[int]) -> bool:
    indices = {ln.line_index for ln in row}
    return bool(indices & checked_line_indices)


def build_layout_export_payload(
    result: OcrResultData, checked_line_indices: set[int] | None = None
) -> LayoutExportPayload:
    """Export by visual layout rows; *checked_line_indices* filters selected rows."""
    all_rows = _collect_visual_rows(result)
    if checked_line_indices is not None:
        selected = [
            row
            for row in all_rows
            if _visual_row_selected(row, checked_line_indices)
        ]
    else:
        selected = all_rows

    export_rows: list[LayoutExportRow] = []
    for i, row in enumerate(selected, start=1):
        export_rows.append(
            LayoutExportRow(row_number=i, cells=row, text=_layout_row_text(row))
        )

    layout_part: list[list[OcrLine]] = []
    orphan_part: list[OcrLine] = []
    for row in (r.cells for r in export_rows):
        if len(row) == 1 and not row[0].box:
            orphan_part.append(row[0])
        else:
            layout_part.append(row)

    display_text = build_layout_full_text(layout_part, orphan_part or None)

    return LayoutExportPayload(
        source_path=result.source_path,
        rows=export_rows,
        display_text=display_text,
    )


def iter_display_rows(result: OcrResultData) -> list[OcrLine]:
    """Flatten layout rows + orphans in display order."""
    if result.layout_rows:
        rows: list[OcrLine] = []
        for row in result.layout_rows:
            rows.extend(row)
        rows.extend(result.orphan_lines)
        return rows
    return list(result.lines)
