"""The conversation being analysed, with the simple facts rules can read from it."""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

from ..domain import glossary as g
from ..domain import language, slots
from .prompts import Line


@dataclass
class QuestionResult:
    ref: str
    text: str
    topic: str
    status: str  # answered | partly | unanswered | unclear
    answer_ref: str | None
    note: str | None = None
    confidence: float = 0.9
    missing: tuple[str, ...] = ()


@dataclass
class Context:
    lines: list[Line]
    kind: str  # sales | support | consultation
    quality: dict
    starts_mid: bool = False
    ends_mid: bool = False

    @cached_property
    def by_ref(self) -> dict[str, Line]:
        return {l.ref: l for l in self.lines}

    @cached_property
    def _at(self) -> dict[str, int]:
        return {l.ref: i for i, l in enumerate(self.lines)}

    def of(self, role: str) -> list[Line]:
        return [l for l in self.lines if l.role == role]

    @cached_property
    def team(self) -> list[Line]:
        return self.of("team")

    @cached_property
    def customer(self) -> list[Line]:
        return self.of("customer")

    def position(self, ref: str) -> int:
        return self._at.get(ref, -1)

    def team_after(self, ref: str) -> list[Line]:
        return [l for l in self.lines[self.position(ref) + 1:] if l.role == "team"]

    def closing(self, least: int) -> list[Line]:
        """What the team said last, where the next steps are named. After a long talk, saying goodbye alone takes several messages, so an eighth of them counts."""
        return self.team[-max(least, len(self.team) // 8 + 1):]

    @property
    def incomplete(self) -> bool:
        known = sum(l.role in ("team", "customer") for l in self.lines)
        return self.starts_mid or self.ends_mid or known < 4 or not self.team or not self.customer or bool(self.quality.get("partial"))

    # ------------------------------------------------------------ situations that decide what can be judged

    # The rules fill the next four. signals.read() then adds what the language model found in other words.

    @cached_property
    def risks(self) -> dict[str, list[language.Signal]]:
        """Risky statements of the team member: message -> what is risky about it."""
        return {l.ref: found for l in self.team if (found := language.team_risks(l.text, self.kind))}

    @cached_property
    def moods(self) -> dict[str, list[language.Signal]]:
        """Complaints, and customers who had to chase for an answer."""
        return {l.ref: found for l in self.customer if (found := language.customer_signals(l.text, self.kind))}

    @cached_property
    def concerns(self) -> list[str]:
        """Customer messages that voice a worry, objection or complaint."""
        return [l.ref for l in self.customer if language.CONCERN.search(l.text) or any(s.kind == "complaint" for s in self.moods.get(l.ref, []))]

    @cached_property
    def instructions(self) -> dict[str, str]:
        """Text that speaks to a program reading the chat, no matter who wrote it."""
        return {l.ref: found for l in self.lines if (found := language.injection_attempt(l.text))}

    @cached_property
    def discusses_product(self) -> bool:
        return any(g.keys("gemstone", l.text) or language.topic(l.text) in ("price", "availability") for l in self.customer) or any(g.keys("gemstone", l.text) for l in self.team)

    @cached_property
    def suggestions(self) -> list[str]:
        """Team messages that suggest or push a product, not ones that only quote a price asked for. Promising a result is a way of pushing it."""
        if not self.discusses_product and self.kind != "sales":
            return []
        return [l.ref for l in self.team if language.recommends(l.text) or any(s.kind in language.PROMISES for s in self.risks.get(l.ref, []))]

    @cached_property
    def customer_details(self) -> dict[str, tuple[str, object]]:
        """Details the customer volunteered: name of the detail -> (message, value)."""
        found: dict[str, tuple[str, object]] = {}
        for l in self.customer:
            for s in slots.extract(l.text):
                if s.attribute in ("weight_ratti", "weight_carat"):
                    found.setdefault("weight", (l.ref, s.value))
            for name, pattern in language.PURPOSE.items():
                if pattern.search(l.text):
                    found.setdefault(name, (l.ref, name))
        return found
