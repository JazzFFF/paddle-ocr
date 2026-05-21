"""Group OCR boxes into visual rows matching image layout."""

from __future__ import annotations

from dataclasses import dataclass
from statistics import median

from app.core.ocr_service import OcrLine


@dataclass
class BoxBounds:
    xmin: float
    ymin: float
    xmax: float
    ymax: float

    @property
    def center_y(self) -> float:
        return (self.ymin + self.ymax) / 2

    @property
    def center_x(self) -> float:
        return (self.xmin + self.xmax) / 2

    @property
    def height(self) -> float:
        return max(self.ymax - self.ymin, 1.0)

    @property
    def width(self) -> float:
        return max(self.xmax - self.xmin, 1.0)


def bounds_from_box(box: list | None) -> BoxBounds | None:
    if not box:
        return None
    try:
        if len(box) >= 4 and isinstance(box[0], (int, float)):
            if len(box) == 4 and not isinstance(box[0], (list, tuple)):
                xmin, ymin, xmax, ymax = map(float, box[:4])
                return BoxBounds(xmin, ymin, xmax, ymax)
        xs = [float(p[0]) for p in box]
        ys = [float(p[1]) for p in box]
        return BoxBounds(min(xs), min(ys), max(xs), max(ys))
    except (TypeError, ValueError, IndexError):
        return None


def infer_image_size(lines: list[OcrLine], fallback: tuple[int, int] = (1, 1)) -> tuple[int, int]:
    xmax = ymax = 0.0
    for line in lines:
        b = bounds_from_box(line.box)
        if b:
            xmax = max(xmax, b.xmax)
            ymax = max(ymax, b.ymax)
    if xmax <= 0 or ymax <= 0:
        return fallback
    return max(int(xmax) + 1, 1), max(int(ymax) + 1, 1)


def group_lines_into_rows(
    lines: list[OcrLine],
    *,
    y_merge_ratio: float = 0.6,
    min_y_gap: float = 6.0,
) -> tuple[list[list[OcrLine]], list[OcrLine]]:
    """
    Cluster text boxes by vertical position; sort each row left-to-right.

    Returns (layout_rows, orphan_lines without valid boxes).
    """
    boxed: list[tuple[OcrLine, BoxBounds]] = []
    orphans: list[OcrLine] = []
    for line in lines:
        b = bounds_from_box(line.box)
        if b is None:
            orphans.append(line)
        else:
            boxed.append((line, b))

    if not boxed:
        return ([[ln] for ln in lines] if lines else []), []

    heights = [b.height for _, b in boxed]
    ref_h = median(heights) if heights else 20.0
    y_threshold = max(ref_h * y_merge_ratio, min_y_gap)

    boxed.sort(key=lambda item: (item[1].center_y, item[1].xmin))

    rows: list[list[tuple[OcrLine, BoxBounds]]] = []
    current: list[tuple[OcrLine, BoxBounds]] = []
    row_cy: float | None = None

    for line, bounds in boxed:
        cy = bounds.center_y
        if row_cy is None or abs(cy - row_cy) <= y_threshold:
            current.append((line, bounds))
            row_cy = cy if row_cy is None else (row_cy + cy) * 0.5
        else:
            rows.append(current)
            current = [(line, bounds)]
            row_cy = cy
    if current:
        rows.append(current)

    layout_rows: list[list[OcrLine]] = []
    for row in rows:
        row.sort(key=lambda item: item[1].xmin)
        layout_rows.append([line for line, _ in row])

    return layout_rows, orphans


def build_layout_full_text(
    layout_rows: list[list[OcrLine]],
    orphans: list[OcrLine] | None = None,
    *,
    column_gap: str = "\t",
) -> str:
    """Plain text with one output line per visual row."""
    parts: list[str] = []
    for row in layout_rows:
        parts.append(column_gap.join(cell.text for cell in row if cell.text))
    if orphans:
        for line in orphans:
            parts.append(line.text)
    return "\n".join(p for p in parts if p)


def attach_layout(result) -> None:
    """Populate layout_rows, image_size, layout_full_text on OcrResultData."""
    from app.core.ocr_service import OcrResultData

    if not isinstance(result, OcrResultData):
        return
    layout_rows, orphans = group_lines_into_rows(result.lines)
    result.layout_rows = layout_rows
    result.orphan_lines = orphans
    result.image_size = infer_image_size(result.lines)
    result.layout_full_text = build_layout_full_text(layout_rows, orphans)
