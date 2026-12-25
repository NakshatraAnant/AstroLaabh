"""Draws the synthetic WhatsApp screenshots into datasets/screenshots.

    python datasets/tools/build_screens.py            all
    python datasets/tools/build_screens.py hs01 hs02  chosen ones
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from cases_screens import HELD_OUT, SHOTS  # noqa: E402
from phone_screens import render  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "screenshots"


def main() -> None:
    chosen = [s for s in SHOTS + HELD_OUT if not sys.argv[1:] or s.name in sys.argv[1:]]
    for shot, path in zip(chosen, render(chosen, OUT), strict=True):
        label = {"id": shot.name, "file": path.name, "synthetic": True, "title": shot.title, "theme": shot.theme, "blur": shot.blur, "size": shot.shrink, "scrolled": shot.scroll, "kept_part": list(shot.crop), **shot.extra, "messages": shot.messages}
        path.with_suffix(".json").write_text(json.dumps(label, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print(path.name, path.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
