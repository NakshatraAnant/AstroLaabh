"""PDF versions of the internal management report and the customer summary.

The two documents are built by separate functions from separate data, so internal scores cannot reach a customer file.
"""
from __future__ import annotations

import io
import logging
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics, ttfonts
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import BaseDocTemplate, CondPageBreak, Flowable, Frame, KeepTogether, PageTemplate, Paragraph, Spacer, Table, TableStyle

from ..core.clock import india
from ..core.config import get_settings
from ..domain.wording import short

log = logging.getLogger("astro.pdf")
INK, MUTED, TEAL, BRASS, LINE, PAPER, WASH = (HexColor(c) for c in ("#12262B", "#50646A", "#0F5257", "#7F5613", "#D5DFE0", "#FFFFFF", "#EEF3F3"))
RED, AMBER, GREEN = HexColor("#A33327"), HexColor("#7D5200"), HexColor("#25684A")
_DEVANAGARI = re.compile(r"[\u0900-\u097F\u200c\u200d]+")
WIDTH = A4[0] - 36 * mm
# Joined letters such as "ft" and "fi" look the same but are lost when somebody copies text out of the PDF ("after" becomes "aer").
ttfonts.shapeFragWord.__defaults__[0].update(liga=False, dlig=False)


@lru_cache
def _fonts() -> bool:
    """Registers the fonts. Returns whether Hindi script can be printed."""
    folder = get_settings().fonts_dir
    for name, file in (("Text", "SourceSansPro-Regular.ttf"), ("TextBold", "SourceSansPro-Semibold.ttf"), ("TextItalic", "SourceSansPro-It.ttf"), ("Title", "SourceSerifPro-Semibold.ttf")):
        pdfmetrics.registerFont(TTFont(name, str(folder / file)))
    pdfmetrics.registerFontFamily("Text", normal="Text", bold="TextBold", italic="TextItalic", boldItalic="TextBold")
    for path, index in ((folder / "NotoSansDevanagari-Regular.ttf", 0), (Path("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf"), 0), (Path("C:/Windows/Fonts/Nirmala.ttc"), 0)):
        if path.is_file():
            pdfmetrics.registerFont(TTFont("Hindi", str(path), subfontIndex=index, shapable=True))
            return True
    log.warning("no Devanagari font found; Hindi script cannot be printed in PDF reports")
    return False


def _style(name: str, **kw) -> ParagraphStyle:
    base = {"fontName": "Text", "fontSize": 10, "leading": 14.5, "textColor": INK, "shaping": 1}
    return ParagraphStyle(name, **{**base, **kw})


BODY = _style("body")
SMALL = _style("small", fontSize=8.5, leading=12, textColor=MUTED)
QUOTE = _style("quote", fontSize=9, leading=12.5, textColor=INK, leftIndent=9, borderPadding=(0, 0, 0, 0))
HEAD = _style("head", fontName="Title", fontSize=13.5, leading=17, textColor=TEAL, spaceBefore=13, spaceAfter=5)
SUB = _style("sub", fontName="TextBold", fontSize=10.5, leading=14.5, spaceBefore=5)
TITLE = _style("title", fontName="Title", fontSize=22, leading=27)
BULLET = _style("bullet", leftIndent=11, bulletIndent=1, spaceAfter=2.5)


def mark(text: str | None) -> str:
    """Escapes text for the PDF and switches font for Hindi script, so names and quotes print as written."""
    out: list[str] = []
    hindi = _fonts()
    covered = pdfmetrics.getFont("Hindi").face.charToGlyph if hindi else {}
    for token in re.split(r"(\s+)", text or ""):
        if not _DEVANAGARI.search(token):
            out.append(escape(token))
        elif not hindi:
            out.append(escape(_DEVANAGARI.sub("[Hindi text]", token)))
        elif all(ord(c) in covered or c in "\u200c\u200d" for c in token):
            out.append(f'<font name="Hindi">{escape(token)}</font>')
        else:  # one word cannot mix two shaped fonts, so the scripts are set apart
            out.append(" ".join(f'<font name="Hindi">{escape(part)}</font>' if _DEVANAGARI.search(part) else escape(part) for part in re.split(r"([\u0900-\u097F\u200c\u200d]+)", token) if part))
    return "".join(out).replace("\n", "<br/>")


def _p(text: str, style=BODY) -> Paragraph:
    return Paragraph(text, style)


def _bullet(text: str) -> Paragraph:
    return Paragraph(text, BULLET, bulletText="•")


def _date(value: str | None) -> str:
    if not value:
        return "Not known"
    at = india(datetime.fromisoformat(value))
    return f"{at.day} {at:%b %Y}, {at.hour % 12 or 12}:{at:%M %p} IST"


class Dial(Flowable):
    """The score as a graduated ring. The thin outer arc shows how much of the rubric could be assessed."""

    def __init__(self, score: float | None, coverage: float, size: float = 34 * mm):
        super().__init__()
        self.score, self.coverage, self.width, self.height = score, coverage, size, size

    def draw(self) -> None:
        c, r = self.canv, self.width / 2
        from math import cos, pi, sin
        c.setLineCap(0)
        for n in range(0, 100, 5):
            a = pi / 2 - 2 * pi * n / 100
            long = n % 25 == 0
            c.setStrokeColor(INK if long else LINE)
            c.setLineWidth(0.9 if long else 0.6)
            inner = r * (0.66 if long else 0.69)
            c.line(r + inner * cos(a), r + inner * sin(a), r + r * 0.73 * cos(a), r + r * 0.73 * sin(a))

        def ring(radius: float, width: float, share: float, colour) -> None:
            c.setLineWidth(width)
            c.setStrokeColor(LINE)
            c.circle(r, r, radius, stroke=1, fill=0)
            if share > 0:
                c.setStrokeColor(colour)
                if share >= 0.999:
                    c.circle(r, r, radius, stroke=1, fill=0)
                else:
                    c.arc(r - radius, r - radius, r + radius, r + radius, 90, -360 * share)

        ring(r * 0.82, r * 0.12, (self.score or 0) / 100, TEAL)
        ring(r * 0.96, r * 0.035, self.coverage / 100, BRASS)
        c.setFillColor(INK)
        c.setFont("Title", r * 0.5)
        c.drawCentredString(r, r * 0.88, f"{self.score:.0f}" if self.score is not None else "–")
        c.setFont("Text", r * 0.15)
        c.setFillColor(MUTED)
        c.drawCentredString(r, r * 0.66, "out of 100" if self.score is not None else "not scored")


class Bar(Flowable):
    def __init__(self, score: int | None, width: float = 26 * mm):
        super().__init__()
        self.score, self.width, self.height = score, width, 7

    def draw(self) -> None:
        gap, w = 2, (self.width - 8) / 5
        for n in range(5):
            self.canv.setFillColor(TEAL if self.score and n < self.score else LINE)
            self.canv.rect(n * (w + gap), 1, w, 4.6, stroke=0, fill=1)


def _build(story: list, title: str, subject: str, footer: str, banner: str | None, banner_colour=BRASS) -> bytes:
    out = io.BytesIO()

    def frame(c, doc) -> None:
        c.saveState()
        top = A4[1] - 14 * mm
        c.setFillColor(TEAL)
        c.setFont("Title", 11)
        c.drawString(18 * mm, top, "AstroLaabh")
        if banner:
            c.setFillColor(banner_colour)
            c.setFont("TextBold", 8.5)
            c.drawRightString(A4[0] - 18 * mm, top, banner)
        c.setStrokeColor(BRASS)
        c.setLineWidth(0.8)
        c.line(18 * mm, top - 3.2 * mm, A4[0] - 18 * mm, top - 3.2 * mm)
        c.setFillColor(MUTED)
        c.setFont("Text", 8)
        c.drawString(18 * mm, 11 * mm, footer)
        c.drawRightString(A4[0] - 18 * mm, 11 * mm, f"Page {doc.page}")
        c.restoreState()

    doc = BaseDocTemplate(out, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=24 * mm, bottomMargin=19 * mm, title=title, subject=subject, author="AstroLaabh", creator="AstroLaabh Intelligence")
    doc.addPageTemplates(PageTemplate(id="page", frames=[Frame(18 * mm, 19 * mm, WIDTH, A4[1] - 43 * mm, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)], onPage=frame))
    doc.build(story)
    return out.getvalue()


# ---------------------------------------------------------------- internal report

def _cite(evidence: list[dict], most: int = 4) -> list:
    out = []
    for e in evidence[:most]:
        when = f", {e['time']}" if e.get("time") else ""
        who = {"team": "AstroLaabh", "customer": "Customer"}.get(e.get("role") or "", "Speaker unknown")
        out.append(_p(f'<font color="#7F5613"><b>{e["ref"]}</b></font> <font color="#50646A">{who}{when}</font>  “{mark(short(e["quote"], 260))}”', QUOTE))
    return out


def _refs(refs: list[str], times: list[str] | None = None) -> str:
    if not refs:
        return ""
    when = f", {', '.join(times)}" if times else ""
    return f' <font color="#7F5613" size="8.5">[{", ".join(refs)}{when}]</font>'


def _grid(rows: list[list], widths: list[float], head: bool = True) -> Table:
    t = Table(rows, colWidths=widths, repeatRows=1 if head else 0)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]
                          + ([("LINEBELOW", (0, 0), (-1, 0), 1, TEAL)] if head else [])))
    return t


SEVERITY = {"high": "High risk", "medium": "Medium risk", "low": "Low risk"}


def _why(x: dict) -> str:
    """The reason for a score. A changed score must not stand next to an explanation that belongs to another number."""
    if not x["corrected"]:
        return mark(x["explanation"])
    before = f"{x['ai_score']} of 5" if x["ai_score"] else "no score"
    return f"<b>Changed by a reviewer.</b> {mark(x.get('correction_reason') or '')} The AI had given {before}: {mark(x['explanation'])}"


def _tone(value: str) -> str:
    return {"high": "#A33327", "contradicted": "#A33327", "medium": "#7D5200", "requires_expert_review": "#7D5200", "verified": "#25684A", "supported": "#25684A"}.get(value, "#50646A")


def internal(r: dict) -> bytes:
    _fonts()
    a = r["analysis"]
    people = f"{'Astrologer' if r['type'] == 'consultation' else 'Team member'}: {mark(r['staff'] or 'Not identified')}{'' if r['staff_confirmed'] or not r['staff'] else ' (suggested, not confirmed)'}"
    score = "No overall score" if a["overall_score"] is None else f"Overall score {a['overall_score']:g} out of 100"
    story: list = [
        _p(f"{r['type_label']} report", SMALL), _p(re.sub(r"(\d{1,2}) ([A-Z][a-z]{2}) (\d{4})", "\\1\u00a0\\2\u00a0\\3", mark(r["title"])), TITLE), Spacer(1, 5),
        Table([[Dial(a["overall_score"], a["evidence_coverage"]), [
            _p(f"<b>{score}</b>"), _p(f"{a['evidence_coverage']:g}% of the rubric could be assessed from this material.", SMALL), Spacer(1, 4), _p(people), _p(f"Customer: {mark(r['customer'] or 'Not identified')}"),
            _p(f"Date: {_date(r['occurred_at'])}"), _p(f"Source: {r['channel_label']}")]]], colWidths=[42 * mm, WIDTH - 42 * mm], style=[("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]),
    ]
    if a.get("score_note"):
        story += [Spacer(1, 4), _p(mark(a["score_note"]), SMALL)]
    if r["summary"]:
        story += [_p("Summary", HEAD), _p(mark(r["summary"])), _p("Written by the AI from the conversation.", SMALL)]
    if a["attention_reasons"]:
        story += [_p("Needs attention", HEAD), *[_bullet(mark(x)) for x in a["attention_reasons"]]]
    story += [_p("Scores", HEAD), _grid([[_p("<b>Parameter</b>"), _p("<b>Weight</b>"), _p("<b>Result</b>"), _p("<b>Why</b>")]] + [[
        _p(mark(x["name"])), _p(f"{x['weight']:g}%"), [Bar(x["score"]), _p(f"{x['score']} – {x['score_label']}" if x["score"] else x["status_label"], SMALL)], _p(_why(x), SMALL)] for x in a["scores"]],
        [40 * mm, 15 * mm, 30 * mm, WIDTH - 85 * mm])]
    for s in r["sections"]:
        block = _section(s)
        story += [CondPageBreak(34 * mm), _p(s["title"], HEAD), *block]
    behaviours = [(x, b) for x in a["scores"] for b in x["behaviours"]]
    story += [CondPageBreak(50 * mm), _p("What each score is based on", HEAD), _grid([[_p("<b>Observed behaviour</b>"), _p("<b>Result</b>"), _p("<b>Reason and messages</b>")]] + [[_p(mark(b["text"]), SMALL), _p(b["verdict_label"], SMALL), _p(mark(b["why"]) + _refs(b["refs"]), SMALL)] for _, b in behaviours], [70 * mm, 28 * mm, WIDTH - 98 * mm])]
    quotes: dict[str, dict] = {}
    for x in [*a["scores"], *a["claims"], *a["findings"]]:
        for e in x["evidence"]:
            quotes.setdefault(e["ref"], e)
    if quotes:
        story += [CondPageBreak(40 * mm), _p("Quoted messages", HEAD), *_cite(sorted(quotes.values(), key=lambda e: int(re.sub(r"\D", "", e["ref"]) or 0)), 60)]
    if a["limits"]:
        story += [CondPageBreak(30 * mm), _p("Limits of this report", HEAD), *[_bullet(f"<b>{mark(x['label'])}.</b> {mark(x['message'])}{_refs(x['refs'])}") for x in a["limits"]]]
    made = a["produced_by"]
    model = f"Language model: {mark(made['model'])}, instructions {made['prompt_version']}" if made["model"] else f"Fixed rules only, without a language model, version {made['prompt_version']}"
    knowledge = ", ".join(f"{k['title']} v{k['version']}" if isinstance(k, dict) else str(k) for k in made["knowledge"]) or "none approved yet"
    story += [Spacer(1, 10), _p(f"Rubric: {mark(made['rubric'])}. {model}. Approved references: {mark(knowledge)}. Analysis {a['revision']}, {_date(a['created_at'])}. AI-assisted: check the quoted messages before acting on a score.", SMALL)]
    return _build(story, f"Internal report – {r['title']}", "Internal management report", "Internal management report" + (", sample data with fictional people" if r["is_demo"] else ""), "Internal, not for customers", RED)


def _section(s: dict) -> list:
    out: list = []
    if x := s.get("score"):
        out += [_p(f"<b>{x['score']} of 5, {x['score_label']}</b>" if x["score"] else f"<b>{x['status_label']}</b>"), _p(_why(x)), *_cite(x["evidence"], 3)]
    for i in s["items"]:
        out.append(_bullet(mark(i["text"]) + _refs(i["refs"], i.get("times")) + (' <font color="#50646A" size="8.5">(AI reading)</font>' if i.get("basis") == "inferred" else "")))
    for r in s.get("remedies") or []:
        status = {"recommended": "Recommended", "only_discussed": "Discussed, not recommended", "advised_against": "Advised against", "unclear": "Unclear, needs review"}[r["status"]]
        lines = [_p(f"{mark(r['name'])} – {status}{_refs(r['refs'][:4])}", SUB), *([_p(f"Reason given: {mark(r['reason'])}")] if r.get("reason") else [_p("Reason: not explained.")] if r["status"] == "recommended" else [])]
        for d in r.get("instructions") or []:
            lines.append(_bullet(f"{mark(d['label'])}: {mark(str(d['value']))}{_refs(d['refs'])}" + (' <font color="#A33327">Two different answers were given.</font>' if d.get("conflict") else "")))
        out.append(KeepTogether(lines))
    spoken: dict[tuple, list[dict]] = {}
    for c in s.get("claims") or []:
        spoken.setdefault((c["ref"], c["statement"]), []).append(c)
    for (ref, statement), claims in spoken.items():  # one sentence can hold several details; it is quoted once
        lines = [_p(f"{mark(short(statement, 300)) if '“' in statement else f'“{mark(short(statement, 300))}”'}{_refs([ref])}")]
        sources: dict[tuple, dict] = {}
        for c in claims:
            decided = f" Expert decision: {c['expert_decision'].replace('_', ' ')}. {mark(c['expert_reason'])}" if c["expert_decision"] else ""
            lines.append(_p(f'<font color="{_tone(c["status"])}"><b>{c["status_label"]}</b></font>. {mark(c["explanation"])}{decided}', SMALL))
            if c["source"]:
                word = "Reference" if c["status"] in ("verified", "supported", "contradicted") else "Closest approved passage"
                sources.setdefault((c["source"]["title"], c["source"].get("location"), c["source"]["excerpt"]), {**c["source"], "word": word})
        for x in sources.values():
            place = f", {mark(x['location'])}" if x.get("location") else ""
            lines.append(_p(f"{x['word']}: {mark(x['title'])}{place}{' (sample data)' if x['is_sample'] else ''}. “{mark(short((x['excerpt'] or '').strip(' ;'), 240))}”", SMALL))
        out.append(KeepTogether([*lines, Spacer(1, 5)]))
    for q in s.get("questions") or []:
        out.append(_bullet(f"{mark(q['text'])}{_refs([q['ref']], [q['time']] if q.get('time') else None)} – {'partly answered' if q['status'] == 'partly' else 'not answered'}"))
    for f in s.get("findings") or []:
        out.append(KeepTogether([_p(f'{mark(f["title"])} <font color="{_tone(f["severity"])}" size="8.5">{SEVERITY.get(f["severity"], f["severity"])}</font>' + (f' <font color="#50646A" size="8.5">{f["status"]}</font>' if f["status"] != "open" else ""), SUB), _p(mark(f["explanation"])), *_cite(f["evidence"], 2)]))
    if s.get("follow_ups"):
        out += [_p("Suggested follow-ups", SUB), *[_bullet(f"<b>{mark(f['title'])}</b>{'' if f['title'].rstrip()[-1:] in '.!?।' else '.'} {mark(f['detail'])}") for f in s["follow_ups"]]]
    if not out and s.get("empty"):
        out.append(_p(mark(s["empty"])))
    if s.get("note"):
        out.append(_p(mark(s["note"]), SMALL))
    return out


# ---------------------------------------------------------------- customer summary

def customer(content: dict, sample: bool = False) -> bytes:
    """Receives only the approved content. It has no access to scores, flags or claims."""
    from .reports import no_gemstones

    _fonts()
    name, astrologer = content.get("customer_name"), content.get("astrologer_name")
    story: list = [_p("Your consultation summary", TITLE), Spacer(1, 3), _p(", ".join(x for x in (f"For {mark(name)}" if name else "", f"consultation with {mark(astrologer)}" if astrologer else "") if x) or "AstroLaabh consultation", SMALL)]
    if content.get("overview"):
        story += [_p("Overview", HEAD), _p(mark(content["overview"]))]
    if content.get("observations"):
        story += [_p("What the astrologer shared", HEAD), *[_bullet(mark(o["text"])) for o in content["observations"]]]
    story += [_p("Gemstones recommended", HEAD), *([_item(i, True) for i in content.get("gemstones") or []] or [_p(no_gemstones(content))])]
    if content.get("mantras_rituals"):
        story += [_p("Mantras and rituals", HEAD), *[_item(i) for i in content["mantras_rituals"]]]
    if content.get("other_remedies"):
        story += [_p("Other remedies", HEAD), *[_item(i) for i in content["other_remedies"]]]
    if content.get("next_steps"):
        story += [_p("Your next steps", HEAD), *[_bullet(mark(x["text"])) for x in content["next_steps"]]]
    if content.get("clarifications"):
        story += [_p("Please confirm with us", HEAD), *[_bullet(mark(x["text"])) for x in content["clarifications"]]]
    if content.get("note"):
        story += [_p("A note for you", HEAD), _p(mark(content["note"]))]
    story += [Spacer(1, 14), _p("Gemstones and remedies are part of traditional belief. Results differ from person to person and are not guaranteed. They do not replace medical, legal or financial advice.", SMALL)]
    return _build(story, "Your consultation summary", "Consultation summary", "AstroLaabh consultation summary", "Sample data, fictional people" if sample else None)


def _item(i: dict, gemstone: bool = False) -> KeepTogether:
    lines = [_p(mark(i["name"]), SUB)]
    if i.get("reason"):
        lines.append(_p(f"Reason given: {mark(i['reason'])}"))
    elif gemstone:
        lines.append(_p("Reason: not explained in this consultation.", SMALL))
    lines += [_bullet(f"{mark(d['label'])}: {mark(d['value'])}") for d in i.get("instructions") or []]
    if gemstone and not i.get("instructions"):
        lines.append(_p("Wearing instructions: not discussed in this consultation.", SMALL))
    if i.get("link"):
        lines.append(_p(f'<link href="{escape(i["link"]["url"], {chr(34): "&quot;"})}" color="#0F5257">{mark(i["link"]["name"])}</link>'))
    return KeepTogether([*lines, Spacer(1, 4)])
