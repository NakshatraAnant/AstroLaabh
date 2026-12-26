"""Makes docs/WALKTHROUGH.md and its pictures from the results of a phone test.

    python android/device-test/walkthrough.py <folder with android-16-whatsapp, android-16-consultation, ...>

Every picture was taken by the phone test in the signed app, connected to a real server. Nothing is drawn or retouched.
Only the size is reduced.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "pictures"
WIDTH, COLUMNS = 360, 3

# (heading, introduction, [(part, start of the step's title, extra picture of that step, caption)])
PAGES = [
    ("1. From a WhatsApp screenshot to a scored report", "A customer asks for a yellow sapphire. The last question in the picture has no reply.", [
        ("whatsapp", "Choose a WhatsApp screenshot", "", "**Upload.** The app asks whose phone the screenshots come from. It does not guess."),
        ("whatsapp", "Compare the messages", "original", "**Original.** The picture stays available, so text and picture can be compared."),
        ("whatsapp", "Correct one message", "", "**Check.** A corrected message is marked “Checked by a person”. The first reading is kept."),
        ("whatsapp", "Analyse the conversation", "", "**Score.** The inner scale is the score. The outer ring shows for how much of the rubric there was evidence."),
        ("whatsapp", "Open all six parameters", "", "**Parameters.** What could not be judged is left out. It neither raises nor lowers the score."),
        ("whatsapp", "Open the messages behind", "evidence", "**Evidence.** Each finding opens the message it came from."),
        ("whatsapp", "Assign a follow-up", "", "**Follow-ups.** The open question becomes a task with a date and a person."),
        ("whatsapp", "Look at the analytics", "gaps", "**Analytics.** What the team misses most often, counted from the analysed conversations only."),
        ("whatsapp", "Decide about the risk", "", "**Risk.** In a second chat an employee promises a “100% result”. The manager's decision is kept with its reason."),
    ]),
    ("2. From a recorded consultation to two reports", "An astrologer and a customer talk for two minutes about a career. The voices are computer-made.", [
        ("consultation", "Choose a recording", "no-consent", "**Consent.** “Upload” stays locked until somebody confirms that everyone agreed."),
        ("consultation", "Listen to the recording", "", "**Voices.** The voices are only numbered. A person says who is who."),
        ("consultation", "Correct the mantra", "", "**Transcript.** Every passage has its time. The mantra was corrected by a person."),
        ("consultation", "Analyse the consultation", "", "**Score.** The consultation has its own rubric with seven parameters."),
        ("consultation", "The recommendation, its reason", "", "**Content.** What was recommended, promised and agreed, in the speaker's own words."),
        ("consultation", "Open the passage behind it", "evidence", "**Evidence.** The passage opens together with the recording at that moment."),
        ("consultation", "Write the separate summary", "", "**Customer summary.** It holds only what was said, without scores or comments."),
        ("consultation", "Submit it, check the open points", "approve", "**Approval.** A person approves it. The app never sends anything by itself."),
        ("consultation", "Share and open the approved PDF", "pdf", "**PDF.** Only an approved summary can be shared."),
    ]),
    ("3. Statements are checked against approved knowledge only", "An employee makes statements about an opal. At first no approved document mentions opals.", [
        ("knowledge", "Nothing is called right or wrong", "", "**Before.** Without a reference the statements are “Not verifiable”, and not wrong."),
        ("knowledge", "Add a new wearing guide", "", "**New document.** It was read, but it counts only after a person has approved it."),
        ("knowledge", "The right statement is verified", "", "**After.** Sunday contradicts the approved guide, which says Friday."),
        ("knowledge", "Open the exact reference", "reference", "**Reference.** The exact passage with its page."),
        ("knowledge", "Search the approved references", "products", "**Catalogue.** Products and prices that statements are compared with. All of them are made up here."),
        ("knowledge", "The expert decides", "", "**Expert.** An expert has the last word, with a reason."),
    ]),
    ("4. What it does when it does not know", "Uncertain and missing information is shown. Nothing is made up to fill a gap.", [
        ("uncertainty", "A screenshot that nobody can read", "", "**Unreadable.** The picture is refused with an explanation."),
        ("uncertainty", "A slightly blurred screenshot", "warning", "**Blurred.** The text was read, and the app asks to check it carefully."),
        ("uncertainty", "A screenshot that ends in the middle", "", "**Cut off.** Missing times and the cut message are marked."),
        ("uncertainty", "A chat that has hardly begun", "", "**Too little.** Without enough evidence there is no overall score."),
        ("uncertainty", "A product that no approved reference", "", "**Unknown product.** The statement goes to an expert."),
        ("uncertainty", "Contradictory instructions", "to-confirm", "**Contradiction.** Both versions are shown, to be confirmed with the astrologer."),
        ("uncertainty", "A recording with unclear passages", "", "**Unclear speech.** Passages and voices that are not certain are marked."),
        ("uncertainty", "It is analysed only after", "speakers", "**Unknown voices.** The app asks before it analyses without them."),
    ]),
    ("5. What management sees", "The complete sample data: 27 conversations that the server really read. 25 were analysed, and two wait for a person on purpose.", [
        ("management", "The overview shows both averages", "dials", "**Overview.** One average for conversations, one for consultations, with the share of evidence behind them."),
        ("management", "The overview shows both averages", "weeks", "**Trend.** The averages week by week."),
        ("management", "The number of open flags", "risks", "**Risks.** Each number on the overview leads to the list behind it."),
        ("management", "What is missed most often", "gaps", "**Gaps.** What is missed most often, and in which share of the conversations."),
        ("management", "What is missed most often", "behind", "**Behind a gap.** Every bar opens the conversations it comes from, with advice."),
        ("management", "Possible missed opportunities", "opportunities", "**Opportunities.** Only possible ones, and never with an amount of money."),
        ("management", "Employees: in alphabetical order", "list", "**Employees.** In alphabetical order, not ranked, with an average only from enough conversations."),
        ("management", "Employees: in alphabetical order", "coaching", "**Coaching.** Each suggestion says what it is based on."),
        ("management", "An escalated risk keeps", "escalated", "**Escalated.** A reviewer passed this risk on and gave the reason."),
    ]),
    ("6. Rules, people and control", "What a manager or an administrator sees.", [
        ("office", "Save the changed rubric", "", "**Rubric.** A changed rubric becomes a new version. Older scores keep theirs."),
        ("office", "Measure the fixed rules", "", "**Quality tests.** The AI is measured on labelled cases, inside the app."),
        ("office", "One conversation is not enough", "person", "**Fairness.** Nobody gets an average from fewer than three conversations."),
        ("office", "Google Meet: the page says", "", "**Google Meet.** The page says what works today and what is still needed."),
        ("office", "Look at the state of the server", "", "**System.** All AI models run on this server."),
        ("office", "The audit history names", "audit", "**Audit.** Who did what and when, with a check that no entry was changed."),
        ("trouble", "Without a network", "", "**No network.** The app says so and keeps what is shown."),
        ("trouble", "Large text and the dark appearance", "large-dark", "**Large text and dark mode.** Both follow the phone's settings."),
    ]),
]


def main() -> None:
    results = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    text = [
        "# Walkthrough in pictures\n",
        "These pictures were taken automatically during the phone test: the signed app on Android 16, connected to a server that really read and analysed the files. "
        "People, products, prices and voices are made up, as the banner in the app says. Click a picture to enlarge it.\n",
        "To try it yourself, follow the [demo guide](DEMO_GUIDE.md).\n",
    ]
    rows = {}
    for heading, intro, pictures in PAGES:
        text.append(f"\n## {heading}\n\n{intro}\n")
        shown = []
        for part, title, extra, caption in pictures:
            folder = results / f"android-16-{part}"
            if part not in rows:
                rows[part] = json.loads((folder / "report.json").read_text(encoding="utf-8"))["steps"]
            step = next(s for s in rows[part] if s["step"].startswith(title))
            if not step["ok"]:
                raise SystemExit(f"This step did not pass, so its picture is not shown as a result: {step['step']}")
            source = folder / (step["picture"].removesuffix(".png") + (f"-{extra}" if extra else "") + ".png")
            name = "-".join([part, *title.lower().replace(",", "").replace(":", "").split()[:5], *([extra] if extra else [])]) + ".png"
            picture = Image.open(source).convert("RGB")
            picture = picture.resize((WIDTH, round(picture.height * WIDTH / picture.width)), Image.LANCZOS)
            picture.quantize(160, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(OUT / name, optimize=True)
            shown.append((f"![{caption.replace('**', '')}](pictures/{name})", caption))
        for i in range(0, len(shown), COLUMNS):
            line = shown[i:i + COLUMNS] + [("", "")] * (COLUMNS - len(shown[i:i + COLUMNS]))
            text.append("\n| " + " | ".join(p for p, _ in line) + " |\n|" + "---|" * COLUMNS + "\n| " + " | ".join(c for _, c in line) + " |\n")
    (ROOT / "docs" / "WALKTHROUGH.md").write_text("".join(text), encoding="utf-8", newline="\n")
    files = list(OUT.glob("*.png"))
    print(f"{len(files)} pictures, {sum(f.stat().st_size for f in files) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
