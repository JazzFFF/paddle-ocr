"""Extract and aggregate monetary amounts from OCR text."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Literal

DocCategory = Literal["transfer", "invoice", "other"]
AmountKind = Literal["income", "expense", "neutral"]


@dataclass
class AmountItem:
    value: Decimal
    raw: str
    kind: AmountKind
    source_line: str
    confidence: float = 1.0


@dataclass
class DocumentAmountSummary:
    task_id: int | None
    file_name: str
    category: DocCategory
    items: list[AmountItem] = field(default_factory=list)

    @property
    def total_neutral(self) -> Decimal:
        return sum((i.value for i in self.items), Decimal("0"))

    @property
    def total_income(self) -> Decimal:
        return sum((i.value for i in self.items if i.kind == "income"), Decimal("0"))

    @property
    def total_expense(self) -> Decimal:
        return sum((i.value for i in self.items if i.kind == "expense"), Decimal("0"))

    @property
    def net(self) -> Decimal:
        return self.total_income - self.total_expense


@dataclass
class BatchAmountSummary:
    documents: list[DocumentAmountSummary] = field(default_factory=list)

    @property
    def doc_count(self) -> int:
        return len(self.documents)

    @property
    def amount_count(self) -> int:
        return sum(len(d.items) for d in self.documents)

    @property
    def sum_all(self) -> Decimal:
        return sum((d.total_neutral for d in self.documents), Decimal("0"))

    @property
    def sum_income(self) -> Decimal:
        return sum((d.total_income for d in self.documents), Decimal("0"))

    @property
    def sum_expense(self) -> Decimal:
        return sum((d.total_expense for d in self.documents), Decimal("0"))

    @property
    def net(self) -> Decimal:
        return self.sum_income - self.sum_expense

    def by_category(self) -> dict[DocCategory, Decimal]:
        totals: dict[DocCategory, Decimal] = {
            "transfer": Decimal("0"),
            "invoice": Decimal("0"),
            "other": Decimal("0"),
        }
        for doc in self.documents:
            totals[doc.category] += doc.total_neutral
        return totals


_CURRENCY_LINE = re.compile(
    r"[¥￥]|元|金额|合计|总计|价税|实付|应付|收款|付款|转账|收入|支出|发票|税额|小写",
    re.I,
)
_DATE_LIKE = re.compile(
    r"\d{4}[-/年]\d{1,2}([-/月]\d{1,2})?日?|\d{1,2}:\d{2}(:\d{2})?"
)
_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"[+-]?\s*[¥￥]\s*([\d,]+(?:\.\d{1,2})?)"), "symbol"),
    (re.compile(r"[+-]\s*([\d,]+(?:\.\d{1,2})?)(?!\d)"), "signed"),
    (
        re.compile(
            r"(?:金额|合计|总计|价税合计|价税合计\(小写\)|实付|应付|收款|付款|转账金额|收入|支出)"
            r"[：:\s]*[¥￥]?\s*([\d,]+(?:\.\d{1,2})?)",
            re.I,
        ),
        "keyword",
    ),
    (re.compile(r"([\d,]+(?:\.\d{1,2})?)\s*元"), "yuan"),
    (re.compile(r"[¥￥]\s*([\d,]+(?:\.\d{1,2})?)\s*元"), "symbol_yuan"),
]


def _parse_number(raw: str) -> Decimal | None:
    cleaned = raw.replace(",", "").strip()
    if not cleaned:
        return None
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None
    if value <= 0:
        return None
    if value > Decimal("999999999"):
        return None
    return value


def _classify_line_kind(line: str, raw_match: str) -> AmountKind:
    text = line.strip()
    if re.search(r"收入|收款|转入|到账|收到", text):
        return "income"
    if re.search(r"支出|付款|转出|转账给|支付给|消费", text):
        return "expense"
    if raw_match.strip().startswith("+") or text.startswith("+"):
        return "income"
    if raw_match.strip().startswith("-") or text.startswith("-"):
        return "expense"
    return "neutral"


def detect_category(file_name: str, text: str) -> DocCategory:
    combined = f"{file_name}\n{text}".lower()
    invoice_keys = ("发票", "税号", "价税", "税率", "购买方", "销售方", "invoice")
    transfer_keys = ("转账", "微信支付", "收款方", "付款方", "零钱", "账单", "转账记录")
    inv_score = sum(1 for k in invoice_keys if k in combined)
    tr_score = sum(1 for k in transfer_keys if k in combined)
    if re.search(r"转账金额|微信支付.*转账|转账给", combined):
        return "transfer"
    if inv_score >= 2 or ("发票" in combined and ("价税" in combined or "税号" in combined)):
        return "invoice"
    if "税额" in combined and inv_score >= 1 and tr_score == 0:
        return "invoice"
    if tr_score >= 1:
        return "transfer"
    return "other"


def extract_amounts_from_text(text: str) -> list[AmountItem]:
    if not text or not text.strip():
        return []

    seen: set[tuple[str, str]] = set()
    items: list[AmountItem] = []

    for line in text.splitlines():
        line = line.strip()
        if not line or len(line) < 2:
            continue
        if _DATE_LIKE.search(line) and not _CURRENCY_LINE.search(line):
            continue

        has_currency_hint = bool(_CURRENCY_LINE.search(line))
        for pattern, _tag in _PATTERNS:
            for match in pattern.finditer(line):
                raw_num = match.group(1)
                value = _parse_number(raw_num)
                if value is None:
                    continue
                if not has_currency_hint and _tag in ("signed", "symbol"):
                    if value < Decimal("0.01") or value > Decimal("500000"):
                        continue
                if not has_currency_hint and _tag == "yuan":
                    continue

                key = (str(value), line)
                if key in seen:
                    continue
                seen.add(key)

                kind = _classify_line_kind(line, match.group(0))
                items.append(
                    AmountItem(
                        value=value,
                        raw=match.group(0).strip(),
                        kind=kind,
                        source_line=line,
                    )
                )
    return items


def _refine_items(category: DocCategory, items: list[AmountItem]) -> list[AmountItem]:
    if not items:
        return items

    if category == "transfer":
        primary = [
            i
            for i in items
            if re.search(r"转账金额|实付|支付金额", i.source_line, re.I)
        ]
        if primary:
            return [max(primary, key=lambda x: x.value)]

    if category == "invoice":
        total_lines = [
            i
            for i in items
            if re.search(r"价税合计|合计|总计|小写", i.source_line, re.I)
        ]
        if total_lines:
            main = max(total_lines, key=lambda x: x.value)
            return [main]
        # drop tax-only lines when separate 金额 exists
        non_tax = [i for i in items if "税额" not in i.source_line]
        if non_tax:
            return non_tax

    return items


def summarize_document(
    file_name: str,
    text: str,
    *,
    task_id: int | None = None,
) -> DocumentAmountSummary:
    category = detect_category(file_name, text)
    items = _refine_items(category, extract_amounts_from_text(text))
    return DocumentAmountSummary(
        task_id=task_id,
        file_name=file_name,
        category=category,
        items=items,
    )


def summarize_batch(
    entries: list[tuple[int | None, str, str]],
) -> BatchAmountSummary:
    docs = [
        summarize_document(name, text, task_id=tid) for tid, name, text in entries
    ]
    return BatchAmountSummary(documents=docs)


def format_money(value: Decimal) -> str:
    return f"¥{value:,.2f}"
