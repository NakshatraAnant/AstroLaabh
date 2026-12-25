"""Turns an uploaded knowledge document into reviewable content: passages, products and checkable facts.

Nothing extracted here is used for checking conversations until a person approves the version.
"""
from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from urllib.parse import urlparse

from ..domain import glossary as g
from ..domain import slots
from .extraction import ExtractionError, check_office_file

FORMATS = {".csv", ".xlsx", ".pdf", ".txt", ".md", ".docx"}
CATEGORIES = {
    "catalogue": "Gemstone and product catalogue", "wearing_guide": "Approved wearing instructions", "claims_policy": "Approved product claims and wording",
    "customer_policy": "Delivery, returns and payment policies", "remedies": "Approved rituals and remedies", "faq": "Frequently asked questions",
    "reference": "Expert-approved references", "evaluation": "Internal evaluation guidelines", "training": "Training material",
}
_COLUMNS = {
    "sku": ["sku", "product code", "code", "item code"], "name": ["name", "product", "product name", "title"], "gemstone": ["gemstone", "stone", "gem", "ratna"],
    "price": ["price", "price inr", "price (inr)", "mrp", "rate", "amount"], "unit": ["unit", "price unit", "per", "price per"], "availability": ["availability", "stock", "in stock", "status"],
    "url": ["url", "link", "product link", "product url"], "origin": ["origin", "source country"], "treatment": ["treatment", "enhancement"], "certification": ["certification", "certificate", "lab"],
    "weight_range": ["weight range", "carat range"], "weight_ratti": ["weight (ratti)", "weight ratti", "ratti", "weight"], "colour": ["colour", "color"], "planet": ["planet", "graha"], "finger": ["finger", "ungli"], "hand": ["hand"],
    "metal": ["metal", "setting", "dhatu"], "day": ["day", "wearing day"], "time": ["time", "wearing time"], "min_weight_ratti": ["min weight ratti", "minimum weight ratti", "minimum weight (ratti)", "minimum ratti", "min ratti"],
    "mantra": ["mantra"], "count": ["mantra count", "count", "repetitions", "jaap"], "caution": ["caution", "avoid", "not with", "restrictions"],
}
_HEADER = {alias: key for key, aliases in _COLUMNS.items() for alias in aliases}
_POLICY = [
    ("delivery", "days", re.compile(r"deliver|shipping|dispatch", re.I)), ("returns", "days", re.compile(r"return|refund|exchange", re.I)),
]
_BANNED = [
    ("guaranteed_result", re.compile(r"(?:never|do not|don't|must not|avoid)[^.\n]{0,60}(?:guarantee|promise)", re.I)),
    ("health_claim", re.compile(r"(?:never|do not|don't|must not|avoid)[^.\n]{0,80}(?:cure|medical|health|treat)", re.I)),
    ("financial_promise", re.compile(r"(?:never|do not|don't|must not|avoid)[^.\n]{0,80}(?:financial|money|profit|loan)", re.I)),
    ("no_side_effects", re.compile(r"(?:never|do not|don't|must not|avoid)[^.\n]{0,80}(?:no risk|side effect|no harm)", re.I)),
    ("fear_pressure", re.compile(r"(?:never|do not|don't|must not|avoid)[^.\n]{0,80}(?:fear|urgency|pressure)", re.I)),
    ("personal_payment", re.compile(r"(?:never|do not|don't|must not|avoid)[^.\n]{0,80}(?:personal account|personal phone|personal number)", re.I)),
]


@dataclass
class Passage:
    text: str
    heading: str | None = None
    location: str | None = None


@dataclass
class FactRow:
    subject: str
    attribute: str
    values: list
    source_text: str
    location: str | None = None


@dataclass
class ProductRow:
    sku: str
    name: str
    gemstone: str | None
    price_inr: float | None
    price_unit: str | None
    availability: str | None
    url: str | None
    attributes: dict


@dataclass
class Ingested:
    passages: list[Passage] = field(default_factory=list)
    products: list[ProductRow] = field(default_factory=list)
    facts: list[FactRow] = field(default_factory=list)
    issues: list[dict] = field(default_factory=list)

    def issue(self, severity: str, message: str, location: str | None = None) -> None:
        if len(self.issues) < 200:
            self.issues.append({"severity": severity, "message": message, "location": location})


def ingest(data: bytes, suffix: str, ocr=None) -> Ingested:
    result = Ingested()
    if suffix == ".csv":
        text = data.decode("utf-8-sig", errors="replace")
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")
        except csv.Error:
            dialect = csv.excel
        _table(list(csv.reader(io.StringIO(text), dialect)), "", result)
    elif suffix == ".xlsx":
        for name, rows in _xlsx(data):
            _table(rows, f"{name}, ", result)
    elif suffix == ".docx":
        paragraphs, tables = _docx(data)
        _prose(paragraphs, result)
        for i, rows in enumerate(tables, 1):
            _table(rows, f"table {i}, ", result)
    elif suffix == ".pdf":
        _prose(_pdf(data, result, ocr), result)
    elif suffix in (".txt", ".md"):
        _prose([(line, None, None) for line in data.decode("utf-8-sig", errors="replace").splitlines()], result)
    else:
        raise ExtractionError("unsupported_format", f"Supported knowledge files: {', '.join(sorted(FORMATS))}.")
    if not (result.passages or result.products or result.facts):
        raise ExtractionError("empty_document", "No readable text was found in this document.")
    _cross_check(result)
    return result


def _xlsx(data: bytes):
    import defusedxml
    from openpyxl import load_workbook

    check_office_file(data)
    defusedxml.defuse_stdlib()  # reject XML entity attacks before openpyxl parses the file
    try:
        book = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:
        raise ExtractionError("bad_spreadsheet", "This spreadsheet could not be opened.") from exc
    for sheet in book.worksheets[:20]:
        yield sheet.title, [["" if c is None else str(c) for c in row] for row in sheet.iter_rows(max_row=5000, max_col=40, values_only=True)]


def _docx(data: bytes):
    from docx import Document

    check_office_file(data)
    try:
        doc = Document(io.BytesIO(data))
    except Exception as exc:
        raise ExtractionError("bad_document", "This Word document could not be opened.") from exc
    paragraphs = [(p.text, "heading" if (p.style.name or "").lower().startswith(("heading", "title")) else None, None) for p in doc.paragraphs]
    return paragraphs, [[[c.text for c in row.cells] for row in t.rows] for t in doc.tables]


def _pdf(data: bytes, result: Ingested, ocr):
    import pypdfium2 as pdfium

    from .ocr import page_scale

    try:
        pdf = pdfium.PdfDocument(data)
    except Exception as exc:
        raise ExtractionError("bad_pdf", "This PDF could not be opened. It may be damaged or password-protected.") from exc
    lines = []
    try:
        for number in range(min(len(pdf), 200)):
            page = pdf[number]
            text = page.get_textpage().get_text_range()
            if len(text.strip()) < 20:
                if ocr is None:
                    result.issue("warning", "This page has no selectable text and was not read.", f"page {number + 1}")
                    continue
                text = ocr(page.render(scale=page_scale(page, 2)).to_numpy())
                result.issue("warning", "This page is a scan. Its text was read by OCR; check it carefully.", f"page {number + 1}")
            lines += [(line, None, f"page {number + 1}") for line in text.splitlines()]
    finally:
        pdf.close()
    return lines


def _number(text: str) -> float | None:
    m = re.search(r"\d[\d,]*(?:\.\d+)?", text)
    return float(m.group().replace(",", "")) if m else None


def _table(rows: list[list[str]], where: str, result: Ingested) -> None:
    rows = [r for r in rows if any(str(c).strip() for c in r)]
    if not rows:
        return
    header = [_HEADER.get(re.sub(r"[\s_]+", " ", str(c)).strip().lower()) for c in rows[0]]
    if sum(h is not None for h in header) < 2:
        _prose([(" | ".join(str(c) for c in r if str(c).strip()), None, f"{where}row {i}") for i, r in enumerate(rows, 1)], result)
        return
    titles = [str(c).strip() for c in rows[0]]
    seen: set[str] = set()
    for number, cells in enumerate(rows[1:], 2):
        location = f"{where}row {number}"
        row = {key: str(cells[i]).strip() for i, key in enumerate(header) if key and i < len(cells) and str(cells[i]).strip()}
        described = "; ".join(f"{titles[i]}: {str(cells[i]).strip()}" for i in range(min(len(titles), len(cells))) if str(cells[i]).strip())
        result.passages.append(Passage(described, row.get("name") or row.get("gemstone"), location))
        described_as = f"{row.get('gemstone', '')} {row.get('name', '')}"
        gems = g.keys("gemstone", described_as) or g.keys("service", described_as)
        if row.get("gemstone") and not gems:
            result.issue("warning", f"“{row['gemstone']}” is not in the gemstone vocabulary, so statements about it cannot be checked automatically.", location)
        gem = gems[0] if gems else None
        if "sku" in header:
            _product(row, gem, location, seen, result)
        if gem:
            _row_facts(row, gem, described, location, result)


def _product(row: dict, gem: str | None, location: str, seen: set[str], result: Ingested) -> None:
    sku, name = row.get("sku"), row.get("name")
    if not sku or not name:
        result.issue("error", "A product needs both a SKU and a name.", location)
        return
    if sku.lower() in seen:
        result.issue("error", f"SKU {sku} appears more than once.", location)
        return
    seen.add(sku.lower())
    price = _number(row.get("price", ""))
    if row.get("price") and (price is None or price <= 0):
        result.issue("error", f"The price “{row['price']}” is not a valid amount.", location)
        price = None
    elif price is None:
        result.issue("warning", f"{name} has no price, so price statements about it cannot be checked.", location)
    unit = (row.get("unit") or "").lower().replace("per ", "").strip()
    unit = {"ct": "carat", "carats": "carat", "rattis": "ratti", "pc": "piece", "each": "piece", "item": "piece"}.get(unit, unit) or None
    url = row.get("url")
    if url:
        parsed = urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            result.issue("error", f"The product link “{url[:80]}” is not a valid https address. It was not saved.", location)
            url = None
    attributes: dict = {k: row[k] for k in ("origin", "treatment", "certification", "weight_range", "colour") if row.get(k)}
    if row.get("weight_ratti") and (weight := _number(row["weight_ratti"])):
        attributes["weight_ratti"] = weight
    result.products.append(ProductRow(sku, name, gem, price, unit, row.get("availability"), url, attributes))


def _row_facts(row: dict, gem: str, described: str, location: str, result: Ingested) -> None:
    for attribute in ("finger", "metal", "day", "planet", "hand", "certification"):
        if row.get(attribute):
            values = g.keys(attribute, row[attribute] + (" finger" if attribute == "finger" else ""))
            if values:
                if attribute != "certification" or "sku" not in row:
                    result.facts.append(FactRow(gem, attribute, values, described, location))
            elif attribute != "certification":
                result.issue("warning", f"{attribute.capitalize()} “{row[attribute]}” was not recognised, so it will not be used for checks.", location)
    if row.get("origin"):
        found = g.keys("origin", row["origin"])
        if found:
            result.facts.append(FactRow(gem, "origin", found, described, location))
        else:
            result.issue("warning", f"Origin “{row['origin']}” was not recognised, so it will not be used for checks.", location)
    if row.get("treatment"):
        for s in slots.extract(row["treatment"]):
            if s.attribute in ("treatment", "nature"):
                result.facts.append(FactRow(gem, s.attribute, [s.value], described, location))
    if row.get("min_weight_ratti") and (n := _number(row["min_weight_ratti"])):
        result.facts.append(FactRow(gem, "min_weight_ratti", [n], described, location))
    if row.get("count") and (n := _number(row["count"])):
        result.facts.append(FactRow(gem, "count", [n], described, location))
    if row.get("mantra"):
        result.facts.append(FactRow(gem, "mantra", [row["mantra"]], described, location))
    if row.get("time"):
        times = [k for k, p in slots._TIME.items() if re.search(p, row["time"], re.I)]
        if times:
            result.facts.append(FactRow(gem, "time", times, described, location))


def _prose(lines: list[tuple[str, str | None, str | None]], result: Ingested) -> None:
    heading, buffer, place = None, [], None

    def flush() -> None:
        nonlocal buffer
        text = " ".join(" ".join(buffer).split())
        if text:
            result.passages.append(Passage(text, heading, place))
            _prose_facts(text, heading, place, result)
        buffer = []

    for raw, style, location in lines:
        line = raw.strip()
        is_heading = style == "heading" or line.startswith("#") or (0 < len(line) < 70 and line.endswith(":") and not buffer)
        if not line or is_heading or sum(map(len, buffer)) > 600 or (location != place and buffer):
            flush()
        if is_heading:
            heading = line.strip("#: ").strip()
        elif line:
            place = location
            buffer.append(line.lstrip("-•* ").strip() if not buffer else line)
            if re.match(r"^[-•*]\s", line):
                flush()
    flush()


def _prose_facts(text: str, heading: str | None, location: str | None, result: Ingested) -> None:
    for sentence in re.split(r"(?<=[.!?।])\s+", text):
        gems = g.keys("gemstone", sentence) or g.keys("gemstone", heading or "")
        found = slots.extract(sentence)
        if len(gems) == 1 and not re.search(r"\b(?:not|never|avoid)\b", sentence, re.I):
            for attribute in ("finger", "metal", "day", "hand", "certification", "time"):
                values = list(dict.fromkeys(s.value for s in found if s.attribute == attribute))
                if values:
                    result.facts.append(FactRow(gems[0], attribute, values, sentence, location))
            if m := re.search(r"(?:minimum|at least|min\.?|kam se kam)[^.]{0,30}", sentence, re.I):
                near = [s.value for s in slots.extract(sentence[m.start():]) if s.attribute == "weight_ratti"]
                if near:
                    result.facts.append(FactRow(gems[0], "min_weight_ratti", near[:1], sentence, location))
            for s in found:  # "Opal is linked to Venus" and similar approved wording
                if s.attribute in ("origin", "treatment", "nature"):
                    result.facts.append(FactRow(gems[0], s.attribute, [s.value], sentence, location))
            planets = g.keys("planet", sentence)
            if len(planets) == 1 and re.search(r"associated|linked|represents|stone of|ruled|ka ratna", sentence, re.I):
                result.facts.append(FactRow(gems[0], "planet", planets, sentence, location))
            result.facts += [FactRow(gems[0], "mantra", [s.value], sentence, location) for s in found if s.attribute == "mantra"]
        returns = bool(_POLICY[1][2].search(sentence))
        for subject, attribute, pattern in _POLICY:
            if pattern.search(sentence) and not (subject == "delivery" and returns):  # "returned within 7 days of delivery" is about returns
                days = [n for n, _, end in g.numbers(sentence) if re.match(r"\s*(?:-|–|to|se)?\s*(?:\d+\s*)?(?:working |business |calendar )?(?:days?|din)\b", sentence[end:], re.I) and n <= 90]
                if days:
                    result.facts.append(FactRow(subject, attribute, sorted(set(days))[:2] if len(set(days)) <= 2 else [min(days), max(days)], sentence, location))
        if not gems and re.search(r"certificat", sentence, re.I):
            labs = [s.value for s in found if s.attribute == "certification"]
            if labs:
                result.facts.append(FactRow("certification", "certification", list(dict.fromkeys(labs)), sentence, location))
        for kind, pattern in _BANNED:
            if pattern.search(sentence):
                result.facts.append(FactRow("policy", kind, ["not_allowed"], sentence, location))


def _cross_check(result: Ingested) -> None:
    """Two different approved answers would make checks meaningless, so conflicts must be fixed before approval."""
    seen: dict[tuple[str, str], FactRow] = {}
    for fact in result.facts:
        if fact.attribute in ("certification", "mantra", "not_allowed", "time", "origin", "treatment", "nature"):
            continue
        key = (fact.subject, fact.attribute)
        other = seen.setdefault(key, fact)
        if other is not fact and not (set(map(str, other.values)) & set(map(str, fact.values))):
            result.issue("error", f"Conflicting {fact.attribute.replace('_', ' ')} for {g.label('gemstone', fact.subject)}: “{', '.join(map(str, other.values))}” and “{', '.join(map(str, fact.values))}”.", fact.location)
