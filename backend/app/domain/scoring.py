"""Turns behaviour answers into scores. Pure functions: no database, no model."""
from __future__ import annotations

from dataclasses import dataclass, field

VALUE = {"yes": 1.0, "partly": 0.5, "no": 0.0}
TOO_UNCLEAR = "Insufficient context: too much of this conversation could not be understood to judge this fairly. Left out of the overall score, not counted against the team member."


@dataclass
class CriterionResult:
    key: str
    text: str
    verdict: str  # yes | partly | no | not_observable | unverifiable
    refs: list[str] = field(default_factory=list)
    why: str = ""
    source: str = "model"
    weight: float = 1.0
    improve: str = ""
    confidence: float | None = None


@dataclass
class ParameterResult:
    key: str
    name: str
    weight: float
    status: str
    score: int | None
    share: float | None
    observed_share: float
    confidence: float | None
    explanation: str
    improvement: str | None
    criteria: list[CriterionResult]


@dataclass
class Overall:
    score: float | None  # 0-100
    coverage: float  # share of rubric weight that could be assessed, 0-100
    excluded: list[dict]
    note: str


def band(share: float, bands: list[list[float]]) -> int:
    for floor, score in bands:
        if share + 1e-9 >= floor:
            return int(score)
    return 1


def score_parameter(definition: dict, results: list[CriterionResult], rubric: dict, *, incomplete_input: bool, readable: float = 1.0) -> ParameterResult:
    """readable: the share of messages that could be understood and have a known speaker. Below the limit nothing is scored: what is missing may have been said."""
    total = sum(r.weight for r in results)
    observed = [r for r in results if r.verdict in VALUE]
    observed_weight = sum(r.weight for r in observed)
    observed_share = observed_weight / total if total else 0.0
    unverifiable = [r for r in results if r.verdict == "unverifiable"]

    status, score, share = "assessed", None, None
    unchecked = any(r.key == definition.get("must_verify") for r in unverifiable)  # statements were made, but nobody can say yet whether they were right
    if not _legible(readable, rubric):
        status = "insufficient_context"
    elif unchecked or observed_share < rubric.get("min_observed_share", 0.5) or not observed:
        if unverifiable:
            status = "requires_verification"
        elif observed or incomplete_input:
            status = "insufficient_context"
        else:
            status = "not_observable"
    else:
        share = sum(r.weight * VALUE[r.verdict] for r in observed) / observed_weight
        score = band(share, rubric["bands"])

    known = [r.confidence for r in observed if r.confidence is not None]
    confidence = round(sum(known) / len(known), 2) if known and status == "assessed" else None
    missed = sorted((r for r in observed if r.verdict != "yes"), key=lambda r: (VALUE[r.verdict], -r.weight))
    improvement = " ".join(dict.fromkeys(r.improve for r in missed if r.improve)) or None
    return ParameterResult(
        definition["key"], definition["name"], float(definition["weight"]), status, score,
        None if share is None else round(share, 3), round(observed_share, 3), confidence,
        _explain(status, score, rubric, observed, results, unverifiable) if _legible(readable, rubric) else TOO_UNCLEAR, improvement if status == "assessed" else None, results,
    )


def _legible(readable: float, rubric: dict) -> bool:
    return 100 * readable >= rubric.get("min_readable_for_overall", 60)


def _explain(status: str, score: int | None, rubric: dict, observed: list, results: list, unverifiable: list) -> str:
    if status == "assessed":
        shown = sum(1 for r in observed if r.verdict == "yes")
        part = sum(1 for r in observed if r.verdict == "partly")
        text = f"{rubric['scale'][str(score)]}: {shown} of {len(observed)} observable behaviours shown"
        text += f", {part} partly." if part else "."
        gaps = [r.why for r in observed if r.verdict in ("no", "partly") and r.why]
        if gaps:
            text += " " + " ".join(g if g.endswith((".", "!", "?")) else g + "." for g in gaps[:2])
        skipped = len(results) - len(observed)
        if skipped:
            text += f" {skipped} behaviour{'s' if skipped > 1 else ''} could not be observed and did not affect the score."
        return text
    if status == "requires_verification":
        return f"{len(unverifiable)} check{'s' if len(unverifiable) > 1 else ''} could not be made because no approved reference covers what was said. An expert needs to review it. Left out of the overall score."
    if status == "insufficient_context":
        return "Insufficient context: too little of this could be seen in the material provided. Left out of the overall score, not counted against the team member."
    return "Not observable: the situation this measures did not come up. Left out of the overall score, not counted against the team member."


def score_overall(parameters: list[ParameterResult], rubric: dict, readable: float = 1.0) -> Overall:
    """Final score = SUM(score x weight) / 5, with weights rescaled over the parameters that could be assessed.

    readable is the share of messages that could be read and have a known speaker. Below the limit there is no overall
    score, because a number would look more certain than it is."""
    total = sum(p.weight for p in parameters)
    assessed = [p for p in parameters if p.status == "assessed" and p.weight > 0]
    assessed_weight = sum(p.weight for p in assessed)
    coverage = round(100 * assessed_weight / total, 1) if total else 0.0
    excluded = [{"key": p.key, "name": p.name, "weight": p.weight, "status": p.status} for p in parameters if p.status != "assessed"]
    minimum = rubric.get("min_coverage_for_overall", 40)
    if not _legible(readable, rubric):
        return Overall(None, coverage, excluded, f"No overall score: {100 * (1 - readable):.0f}% of the messages are hard to understand or have no known speaker.")
    if not assessed or coverage < minimum:
        return Overall(None, coverage, excluded, f"No overall score: only {coverage:g}% of the rubric could be assessed and at least {minimum:g}% is needed.")
    score = round(sum(p.score * p.weight for p in assessed) / 5 * 100 / assessed_weight, 1)
    if not excluded:
        return Overall(score, coverage, excluded, "All parameters were assessed.")
    names = ", ".join(e["name"] for e in excluded)
    return Overall(score, coverage, excluded, f"Based on {coverage:g}% of the rubric. Left out: {names}. The remaining weights were scaled up to 100%, so the missing information neither raises nor lowers the score.")
