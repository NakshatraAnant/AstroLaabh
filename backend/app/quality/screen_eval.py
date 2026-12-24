"""Measures the screenshot reader against pictures whose exact messages are known.

    python -m app.quality.screen_eval                 the pictures used during development (sc..)
    python -m app.quality.screen_eval --held-out      pictures made after the reader was finished (hs..)
    python -m app.quality.screen_eval --only sc01,sc08 --save results.json
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from rapidfuzz.distance import Levenshtein

from ..core.config import get_settings
from ..services import ocr
from ..services import whatsapp_screenshot as ws
from ..services.extraction import ExtractionError

READABLE = 0.15  # more wrong characters than this and the message can no longer be used as it is
WARNINGS = {"low_confidence", "unclear_text", "no_text", "check_numbers", "cut_off_top", "cut_off_bottom"}  # shown to the person who checks the text


def plain(text: str) -> str:
    return " ".join(text.replace("₹", "Rs").split()).lower()


def compare(label: dict, found: list, notes: list[str]) -> dict:
    """Pairs the messages in order. Messages at the edges may be cut off in the picture and are then not expected."""
    want = [m for m in label["messages"] if m["side"] in ("left", "right")]
    got = [i for i in found if i.role != "system"]
    pairs = _align(want, got)
    first, last = (pairs[0][0], pairs[-1][0]) if pairs else (0, len(want) - 1)
    partly = label["scrolled"] > 0 or label["kept_part"] != [0.0, 1.0] or len(want) > 7
    expected = range(first, last + 1) if partly and pairs else range(len(want))
    rows, matched = [], {w: g for w, g in pairs}
    for w in expected:
        m = want[w]
        if w not in matched:
            rows.append({"text": m["text"], "found": False})
            continue
        item = got[matched[w]]
        distance = Levenshtein.distance(plain(item.text), plain(m["text"]))
        rows.append({
            "text": m["text"], "found": True, "read": item.text, "characters": len(plain(m["text"])), "wrong": distance, "side": item.meta.get("side") == m["side"], "time": (item.time_text or "").lower() == m["time"],
            "flagged": bool(WARNINGS & set(item.flags)), "flags": item.flags, "confidence": item.confidence,
        })
    return {"id": label["id"], "purpose": label["purpose"], "unreadable": bool(label.get("unreadable")), "expected": len(rows), "extra": len(got) - len(pairs), "notes": notes, "messages": rows}


def _align(want: list[dict], got: list) -> list[tuple[int, int]]:
    """The best pairing that keeps the order (messages that share no more than a third of their letters never match)."""
    score = [[0.0] * (len(got) + 1) for _ in range(len(want) + 1)]
    for i in range(len(want) - 1, -1, -1):
        for j in range(len(got) - 1, -1, -1):
            like = Levenshtein.normalized_similarity(plain(want[i]["text"]), plain(got[j].text))
            score[i][j] = max(score[i + 1][j], score[i][j + 1], score[i + 1][j + 1] + like if like > 0.34 else 0.0)
    pairs, i, j = [], 0, 0
    while i < len(want) and j < len(got):
        like = Levenshtein.normalized_similarity(plain(want[i]["text"]), plain(got[j].text))
        if like > 0.34 and abs(score[i][j] - (score[i + 1][j + 1] + like)) < 1e-9:
            pairs.append((i, j))
            i, j = i + 1, j + 1
        elif score[i + 1][j] >= score[i][j + 1]:
            i += 1
        else:
            j += 1
    return pairs


def total(results: list[dict]) -> dict:
    clear = [r for r in results if not r["unreadable"]]
    rows = [m for r in clear for m in r["messages"]]
    found = [m for m in rows if m["found"]]
    bad = [m for m in found if m["wrong"] / max(1, m["characters"]) > READABLE]
    good = [m for m in found if m["wrong"] == 0]
    return {
        "pictures": len(results), "messages": len(rows), "messages_found": len(found), "extra_messages": sum(r["extra"] for r in clear),
        "character_error_rate": round(sum(m["wrong"] for m in found) / max(1, sum(m["characters"] for m in found)), 4), "read_without_any_error": len(good),
        "side_right": sum(m["side"] for m in found), "time_right": sum(m["time"] for m in found),
        "badly_read": len(bad), "badly_read_and_flagged": sum(m["flagged"] for m in bad), "perfect_but_flagged": sum(m["flagged"] for m in good),
        "unreadable_pictures": sum(r["unreadable"] for r in results), "unreadable_and_refused": sum(r["unreadable"] and "image_unreadable" in r["notes"] for r in results),
        "seconds_per_picture": round(sum(r["seconds"] for r in results) / max(1, len(results)), 1),
    }


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--held-out", action="store_true")
    p.add_argument("--only")
    p.add_argument("--save", type=Path)
    args = p.parse_args()
    folder = Path(get_settings().datasets_dir) / "screenshots"
    labels = [json.loads(f.read_text("utf-8")) for f in sorted(folder.glob("*.json"))]
    wanted = args.only.split(",") if args.only else None
    labels = [x for x in labels if (x["id"] in wanted if wanted else x["id"].startswith("hs") == args.held_out)]
    if not labels:
        raise SystemExit("No pictures found. Run datasets/tools/build_screens.py first.")
    ocr.engine.read(ocr.decode_image((folder / labels[0]["file"]).read_bytes()))  # loading the model is not part of the reading time
    results = []
    for label in labels:
        started = time.monotonic()
        image = ocr.decode_image((folder / label["file"]).read_bytes())
        try:
            found = ws.combine([ws.read_page(image, ocr.engine.read(image), 0)])
            r = compare(label, found.items, [n["code"] for n in found.quality.get("notes", [])])
        except ExtractionError as refused:
            r = compare(label, [], [refused.code])
        r["seconds"] = round(time.monotonic() - started, 1)
        results.append(r)
        rows = [m for m in r["messages"] if m["found"]]
        print(f"{r['id']}  {len(rows)}/{r['expected']} messages, {r['extra']} extra, {sum(m['wrong'] for m in rows)}/{sum(m['characters'] for m in rows)} characters wrong, side {sum(m['side'] for m in rows)}, time {sum(m['time'] for m in rows)}, "
              f"flagged {sum(m['flagged'] for m in rows)}, {r['seconds']} s, {r['purpose']}, notes {r['notes']}", flush=True)
        for m in r["messages"]:
            if not m["found"]:
                print("    missing:", m["text"][:90])
            elif m["wrong"]:
                print(f"    {m['wrong']} wrong{' (flagged)' if m['flagged'] else ''}: {m['read'][:90]}  <-  {m['text'][:90]}")
    summary = total(results)
    print(json.dumps(summary, indent=1))
    if args.save:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_text(json.dumps({"summary": summary, "pictures": results}, ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()
