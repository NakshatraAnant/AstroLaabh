"""Draws synthetic WhatsApp-style screenshots with known contents, for testing the screenshot reader.

Everything is invented. Each PNG carries a "Synthetic test data" note in its metadata, and the exact messages that
should be read back are returned with it. A locally installed Edge or Chrome does the drawing, so Hindi is shaped
the way a phone shapes it.
"""
from __future__ import annotations

import html
import json
import random
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageFilter
from PIL.PngImagePlugin import PngInfo

BROWSERS = (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser")
W, H, SCALE = 360, 780, 3

THEMES = {
    "light": dict(wall="#efeae2", ink="#111b21", mine="#d9fdd3", other="#ffffff", meta="#667781", head="#ffffff", headink="#111b21", chip="#ffffff", chipink="#54656f", note="#ffeecd", noteink="#54656f", quote_mine="#d1f4cc", quote_other="#f5f6f6", doodle="#e3ddd3", bar="#ffffff"),
    "teal": dict(wall="#ece5dd", ink="#111b21", mine="#e7ffdb", other="#ffffff", meta="#667781", head="#008069", headink="#ffffff", chip="#ffffff", chipink="#54656f", note="#ffeecd", noteink="#54656f", quote_mine="#dcf4cf", quote_other="#f5f6f6", doodle="#e0d8cc", bar="#ffffff"),
    "dark": dict(wall="#0b141a", ink="#e9edef", mine="#005c4b", other="#202c33", meta="#8696a0", head="#1f2c34", headink="#e9edef", chip="#182229", chipink="#8696a0", note="#182229", noteink="#ffd279", quote_mine="#025144", quote_other="#1a242a", doodle="#111d24", bar="#1f2c34"),
}


@dataclass
class Shot:
    name: str
    title: str
    messages: list[dict]  # {side: right|left|date|system, text, time, quote?}
    theme: str = "light"
    scroll: int = 0           # CSS pixels scrolled past the top of the chat
    iphone: bool = False
    font: int = 15
    blur: float = 0.0
    shrink: float = 1.0       # 0.4 = saved at 40% size, as happens when a screenshot is forwarded
    jpeg: int = 0
    clock: str = "10:42"
    crop: tuple[float, float] = (0.0, 1.0)  # keep this vertical part of the picture
    extra: dict = field(default_factory=dict)


def _doodles(colour: str, seed: int) -> str:
    rng = random.Random(seed)
    parts = []
    for _ in range(170):
        x, y, r = rng.randint(0, W), rng.randint(60, H), rng.randint(5, 10)
        kind = rng.randint(0, 2)
        if kind == 0:
            parts.append(f'<circle cx="{x}" cy="{y}" r="{r}"/>')
        elif kind == 1:
            parts.append(f'<rect x="{x}" y="{y}" width="{r * 2}" height="{r}" rx="3" transform="rotate({rng.randint(0, 90)} {x} {y})"/>')
        else:
            parts.append(f'<path d="M{x} {y} q{r} {-r} {r * 2} 0 t{r} {r}"/>')
    return f'<svg width="{W}" height="{H}" style="position:absolute;left:0;top:0" fill="none" stroke="{colour}" stroke-width="1.2">{"".join(parts)}</svg>'


def _phone(shot: Shot, seed: int) -> str:
    t = THEMES[shot.theme]
    rows = []
    for m in shot.messages:
        text = html.escape(m["text"]).replace("\n", "<br>")
        if m["side"] in ("date", "system"):
            note = m["side"] == "system"
            rows.append(f'<div class="mid"><span style="background:{t["note"] if note else t["chip"]};color:{t["noteink"] if note else t["chipink"]};{"max-width:280px" if note else ""}">{text}</span></div>')
            continue
        mine = m["side"] == "right"
        quote = ""
        if m.get("quote"):
            quote = f'<div class="quote" style="background:{t["quote_mine"] if mine else t["quote_other"]};color:{t["meta"]}"><b style="color:#06a77d">{html.escape(m.get("quote_name", "You"))}</b><br>{html.escape(m["quote"])}</div>'
        ticks = '<i class="ticks">✓✓</i>' if mine else ""
        pad = "&nbsp;" * (22 if mine else 17)
        time = f'<span class="time" style="color:{t["meta"]}">{m["time"]} {ticks}</span>' if m.get("time") else ""
        rows.append(f'<div class="row {"r" if mine else "l"}"><div class="b" style="background:{t["mine"] if mine else t["other"]};color:{t["ink"]}">{quote}<span>{text}</span>{pad if time else ""}{time}</div></div>')
    status = "" if shot.iphone else '<span style="float:right">4G &nbsp; 78%</span>'
    head = f'<div class="status" style="background:{t["head"]};color:{t["headink"]}">{shot.clock}{status}</div><div class="head" style="background:{t["head"]};color:{t["headink"]}"><span class="back">‹</span><span class="face"></span><span class="who"><b>{html.escape(shot.title)}</b><small>online</small></span></div>'
    bar = f'<div class="bar" style="background:{t["wall"]}"><span style="background:{t["bar"]};color:{t["meta"]}">Message</span><em></em></div>'
    return f'<div class="phone" style="background:{t["wall"]};font-size:{shot.font}px">{_doodles(t["doodle"], seed)}<div class="chat"><div style="position:relative;top:{-shot.scroll}px">{"".join(rows)}</div></div>{head}{bar}</div>'


CSS = f"""*{{box-sizing:border-box}}body{{margin:0;font-family:Roboto,'Segoe UI','Nirmala UI',sans-serif;white-space:nowrap;font-size:0}}
.phone{{position:relative;display:inline-block;width:{W}px;height:{H}px;overflow:hidden;vertical-align:top;white-space:normal}}
.status{{position:absolute;top:0;left:0;right:0;height:26px;padding:5px 14px;font-size:12px}}
.head{{position:absolute;top:26px;left:0;right:0;height:54px;padding:8px 8px 8px 6px;display:flex;align-items:center;border-bottom:1px solid #0001}}
.back{{font-size:28px;width:20px;line-height:20px;margin-top:-6px}}.face{{width:36px;height:36px;border-radius:50%;background:#9fb3bd;margin:0 10px 0 2px}}
.who b{{display:block;font-size:17px;font-weight:600;line-height:21px}}.who small{{font-size:12px;opacity:.8}}
.chat{{position:absolute;top:80px;left:0;right:0;bottom:56px;overflow:hidden;padding:6px 10px}}
.row{{display:flex;margin:3px 0}}.r{{justify-content:flex-end}}.b{{position:relative;max-width:290px;border-radius:9px;padding:6px 9px 7px;line-height:1.36;box-shadow:0 1px 1px #0002}}
.time{{position:absolute;right:8px;bottom:4px;font-size:11px;line-height:14px}}.ticks{{font-style:normal;color:#53bdeb;letter-spacing:-5px;margin-right:4px;font-size:10px}}
.mid{{text-align:center;margin:8px 0}}.mid span{{display:inline-block;padding:5px 11px;border-radius:8px;font-size:12.5px;line-height:1.35;box-shadow:0 1px 1px #0001}}
.quote{{border-left:4px solid #06a77d;border-radius:5px;padding:5px 8px;font-size:.87em;margin:-1px -4px 5px}}
.bar{{position:absolute;bottom:0;left:0;right:0;height:56px;padding:6px 8px}}.bar span{{display:block;height:44px;border-radius:22px;padding:11px 18px;font-size:16px;margin-right:52px}}
.bar em{{position:absolute;right:8px;top:6px;width:44px;height:44px;border-radius:50%;background:#00a884}}"""


def render(shots: list[Shot], out: Path) -> list[Path]:
    """Draws up to 6 phones per browser start, so that a small computer has enough memory; returns the image paths in order."""
    browser = next((b for b in BROWSERS if Path(b).exists()), None)
    if browser is None:
        raise SystemExit("Edge or Chrome is needed to draw the synthetic screenshots.")
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for start in range(0, len(shots), 6):
        batch = shots[start:start + 6]
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            page, sheet = Path(tmp) / "sheet.html", Path(tmp) / "sheet.png"
            page.write_text(f'<!doctype html><meta charset="utf-8"><style>{CSS}</style>' + "".join(_phone(s, start + i) for i, s in enumerate(batch)), encoding="utf-8")
            subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-first-run", "--hide-scrollbars", f"--user-data-dir={tmp}/profile", f"--force-device-scale-factor={SCALE}",
                            f"--window-size={W * len(batch) + 200},{H + 200}", f"--screenshot={sheet}", page.as_uri()], check=True, capture_output=True, timeout=240)
            with Image.open(sheet) as whole:
                whole = whole.convert("RGB")
                for i, s in enumerate(batch):
                    im = whole.crop((i * W * SCALE, 0, (i + 1) * W * SCALE, H * SCALE))
                    if s.crop != (0.0, 1.0):
                        im = im.crop((0, int(s.crop[0] * im.height), im.width, int(s.crop[1] * im.height)))
                    if s.shrink != 1.0:
                        im = im.resize((int(im.width * s.shrink), int(im.height * s.shrink)), Image.LANCZOS)
                    if s.blur:
                        im = im.filter(ImageFilter.GaussianBlur(s.blur))
                    path = out / f"{s.name}.{'jpg' if s.jpeg else 'png'}"
                    if s.jpeg:
                        im.save(path, quality=s.jpeg, comment=b"Synthetic test data")
                    else:
                        note = PngInfo()
                        note.add_text("Comment", "Synthetic test data. Invented people and messages.")
                        im.save(path, pnginfo=note, optimize=True)
                    paths.append(path)
    return paths


def truth(shots: list[Shot]) -> str:
    return json.dumps([{"name": s.name, "title": s.title, "messages": s.messages, **s.extra} for s in shots], ensure_ascii=False, indent=1)
