"""How long the server works per day, how much it stores, and what it costs per month.

    python scripts/cost.py                                             the three levels of docs/COST_ESTIMATION.md
    python scripts/cost.py --chats 60 --consultations 8 --calls 10     your own numbers per working day

The times were measured on 4 processors (docs/TESTING_REPORT.md). The prices are quoted from the provider's list of
24 December 2026, in rupees per month before tax. Change them here when yours differ.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass

DAYS = 26  # working days per month
CONSULTATION, CALL = 30, 6  # minutes each
TAX = 0.18

# Measured on 4 processors without a graphics card
CHAT = 51 / 60  # minutes to analyse a chat
PICTURE = 5 / 60  # minutes to read a picture. Half of the chats are assumed to come as two pictures each
SPEECH = {"large": 0.6, "small": 0.1}  # minutes of work per minute of recording
THINK_CONSULTATION, THINK_CALL = 22.0, 4.5  # minutes to analyse a transcript. Consultations of 20 and 2 minutes took up to 14.7 and 2.2
MB_CHAT, MB_MINUTE = 0.4, 1.0  # stored per chat, and per minute of recording as MP3
SYSTEM_GB = 45  # operating system, programs, models, database

# Assumed, never measured: how much faster a graphics card is
CARD_SPEECH, CARD_THINK = 0.1, 8

OFFERS = {"C3.16GB": 6733, "C3.32GB": 13576, "T4": 30 * 730, "L4": 49 * 730}  # server, per month
DISKS = {0: 0, 250: 2500, 500: 5000, 1000: 10000}  # additional disk in GB


def copy_elsewhere(gb: float) -> float:
    """Object storage for the copy of the backups: a flat price up to 250 GB."""
    return 625 + max(0.0, gb - 250) * 2.5


@dataclass
class Level:
    name: str
    chats: int
    consultations: int
    calls: int
    keep_days: int
    offers: tuple[tuple[str, int], ...]  # server and additional disk


LEVELS = [
    Level("Pilot", 40, 4, 6, 180, (("C3.16GB", 0),)),
    Level("Medium", 250, 25, 40, 180, (("C3.32GB", 250), ("T4", 500))),
    Level("High", 1200, 100, 200, 90, (("L4", 1000),)),
]


def show(x: Level) -> None:
    audio = x.consultations * CONSULTATION + x.calls * CALL
    pictures, chats = x.chats * PICTURE / 60, x.chats * CHAT / 60
    think = (x.consultations * THINK_CONSULTATION + x.calls * THINK_CALL) / 60
    speech = {k: audio * v / 60 for k, v in SPEECH.items()}
    card = (chats + think) / CARD_THINK + pictures + audio * CARD_SPEECH / 60
    month = DAYS * (x.chats * MB_CHAT + audio * MB_MINUTE) / 1000
    stored = month * x.keep_days / 30
    items = DAYS * (x.chats + x.consultations + x.calls)
    print(f"\n{x.name}: {x.chats} chats, {x.consultations} consultations, {x.calls} calls per day; {items:,} per month")
    print(f"  Recordings per day       {audio:,} minutes")
    print(f"  Work per day, 4 processors: chats {chats:.1f} h, pictures {pictures:.1f} h, transcription {speech['large']:.1f} h (small model {speech['small']:.1f} h), analysis of recordings {think:.1f} h")
    print(f"                           together {chats + pictures + think + speech['large']:.1f} h, with the small speech model {chats + pictures + think + speech['small']:.1f} h, with a graphics card about {card:.1f} h (assumed)")
    print(f"  New files per month      {month:.1f} GB. Kept for {x.keep_days} days: {stored:.0f} GB, on disk with backups about {2 * stored + SYSTEM_GB:.0f} GB")
    for server, disk in x.offers:
        parts = {"server": OFFERS[server], "disk": DISKS[disk], "copy elsewhere": copy_elsewhere(stored)}
        net = sum(parts.values())
        print(f"  {server + (f' + {disk} GB' if disk else ''):20} " + ", ".join(f"{k} {v:,.0f}" for k, v in parts.items()) + f" = {net:,.0f}, with tax {net * (1 + TAX):,.0f} rupees per month, {net * (1 + TAX) / items:.2f} each")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--chats", type=int)
    parser.add_argument("--consultations", type=int, default=0)
    parser.add_argument("--calls", type=int, default=0)
    parser.add_argument("--keep-days", type=int, default=180)
    a = parser.parse_args()
    if a.chats is None and not (a.consultations or a.calls):
        for level in LEVELS:
            show(level)
        return
    own = Level("Your numbers", a.chats or 0, a.consultations, a.calls, a.keep_days, ())
    stored = DAYS * (own.chats * MB_CHAT + (own.consultations * CONSULTATION + own.calls * CALL) * MB_MINUTE) / 1000 * a.keep_days / 30
    room = 2 * stored + SYSTEM_GB
    disk = lambda included: next((d for d in DISKS if d + included >= room), max(DISKS))  # noqa: E731
    own.offers = (("C3.16GB", disk(150)), ("C3.32GB", disk(200)), ("T4", disk(0)), ("L4", disk(0)))
    show(own)


if __name__ == "__main__":
    main()
