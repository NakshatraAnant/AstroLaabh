"""The arithmetic of the scores and the comparison with approved references, without a server or a model."""
from __future__ import annotations

import pytest

from app.core.config import get_settings
from app.domain import rubrics, scoring
from app.quality.reference import sample_knowledge
from app.services import consultation, llm, verification
from app.services.analysis import closest
from app.services.context import Line
from app.services.verification import ClaimDraft

WHATSAPP = rubrics.DEFAULTS["whatsapp"]()


def parameter(key: str, score: int | None, status: str = "assessed") -> scoring.ParameterResult:
    p = next(p for p in WHATSAPP["parameters"] if p["key"] == key)
    return scoring.ParameterResult(key, p["name"], float(p["weight"]), status, score, None, 1.0, None, "", None, [])


def all_with(**scores: int | None) -> list[scoring.ParameterResult]:
    return [parameter(p["key"], scores.get(p["key"], 4), "assessed" if scores.get(p["key"], 4) else "not_observable") for p in WHATSAPP["parameters"]]


def test_the_formula_from_the_assignment():
    scores = {"requirement": 4, "communication": 3, "knowledge": 5, "questions": 2, "recommendation": 4, "next_steps": 1}
    overall = scoring.score_overall(all_with(**scores), WHATSAPP)
    assert overall.score == (4 * 20 + 3 * 15 + 5 * 20 + 2 * 15 + 4 * 15 + 1 * 15) / 5
    assert overall.coverage == 100 and not overall.excluded


def test_what_could_not_be_seen_neither_raises_nor_lowers_the_score():
    everything_good = scoring.score_overall(all_with(), WHATSAPP)
    one_missing = scoring.score_overall(all_with(recommendation=None), WHATSAPP)
    assert everything_good.score == one_missing.score == 80
    assert one_missing.coverage == 85 and [e["key"] for e in one_missing.excluded] == ["recommendation"]


def test_no_overall_score_from_too_little():
    little = scoring.score_overall(all_with(requirement=None, communication=None, knowledge=None, questions=None), WHATSAPP)
    assert little.score is None and little.coverage == 30 and "at least 40%" in little.note
    unclear = scoring.score_overall(all_with(), WHATSAPP, readable=0.5)
    assert unclear.score is None and "50% of the messages" in unclear.note


@pytest.mark.parametrize(("verdict", "status"), [("unverifiable", "requires_verification"), ("yes", "assessed"), ("not_observable", "assessed")])
def test_knowledge_is_not_scored_when_nothing_could_be_checked(verdict, status):
    definition = next(p for p in WHATSAPP["parameters"] if p["key"] == "knowledge")
    seen = {"specific": "yes", "matches_reference": verdict, "no_guessing": "yes"}
    results = [scoring.CriterionResult(c["key"], c["text"], seen[c["key"]], [], "", "rule", float(c["weight"]), c["improve"], 0.9) for c in definition["criteria"]]
    assert scoring.score_parameter(definition, results, WHATSAPP, incomplete_input=False).status == status


# ---------------------------------------------------------------- approved references

@pytest.fixture(scope="module")
def base():
    return sample_knowledge()


def compared(base, statement: str, topic: str, odds: dict[str, float], subject: str | None = None):
    draft = ClaimDraft("M2", statement, topic, subject)
    fact, around = closest(draft, base)
    return verification.from_text(draft, odds, fact, around), fact, around


def test_the_closest_sentence_is_shown_and_its_neighbours_are_read(base):
    _, fact, around = compared(base, "Agar parcel damage ho jaaye to refund nahi milega.", "returns", {})
    assert fact.source_text.startswith("If a parcel arrives damaged")
    assert "full refund" in around and len(around) <= 480


def test_a_policy_wins_over_a_row_of_the_price_list(base):
    _, fact, _ = compared(base, "Consultation ke paise session ho jaane ke baad bhi wapas mil jaate hain.", "returns", {})
    assert fact.source_text == "Consultation fees are not refundable once the session has taken place."


def test_a_question_is_never_shown_without_its_answer(base):
    _, fact, _ = compared(base, "Yes, two stones can be worn together, no need to check.", "benefit", {}, "Pearl")
    assert "?" not in fact.source_text or "Answer:" in fact.source_text


@pytest.mark.parametrize(("statement", "topic", "odds", "status"), [
    ("Prepaid orders get 5 percent off.", "payment", {"supports": 0.99}, "supported"),
    ("Prepaid orders get 25 percent off.", "payment", {"supports": 0.99}, "not_verifiable"),  # another number: never "supported", whatever the model says
    ("Prepaid orders get 25 percent off.", "payment", {"contradicts": 0.9}, "contradicted"),
    ("Blue sapphire is associated with Venus.", "benefit", {"supports": 0.98}, "requires_expert_review"),  # another planet
    ("Prepaid orders get a discount.", "payment", {"supports": 0.4, "contradicts": 0.35}, "not_verifiable"),  # undecided
    ("Prepaid orders get gift wrapping.", "payment", {"unrelated": 0.95}, "not_verifiable"),
])
def test_the_model_cannot_confirm_other_details(base, statement, topic, odds, status):
    result, fact, _ = compared(base, statement, topic, odds)
    assert result.status == status
    if status == "supported" or odds.get("contradicts", 0) > 0.3:
        assert result.source is fact  # the source is shown, so that a person can compare


def test_without_a_comparison_the_passage_is_only_offered(base):
    result, fact, _ = compared(base, "Consultation ke paise session ho jaane ke baad bhi wapas mil jaate hain.", "returns", None)
    assert result.status == "not_verifiable" and result.source is fact and "please compare" in result.explanation


@pytest.mark.parametrize(("said", "found"), [
    ("Chant Om Brim Brihaspataye Namah one hundred and eight times on Thursdays.", [("yellow_sapphire", "count", "verified")]),  # not the pearl that was mentioned before
    ("Chant Om Brim Brihaspataye Namah 51 times on Thursdays.", [("yellow_sapphire", "count", "contradicted")]),
    ("Chant Om Namah Shivaya eleven times on Mondays.", []),  # belongs to no stone
    ("Pearl ko Friday ko pehno, mantra 108 baar.", [("pearl", "day", "contradicted"), ("pearl", "count", "verified")]),
])
def test_a_chant_belongs_to_its_planet(base, said, found):
    lines = [Line("M1", "customer", "I already wear a pearl."), Line("M2", "team", said)]
    results = [verification.check(d, base) for d in verification.from_rules(lines)]
    assert [(r.draft.subject, r.draft.attribute, r.status) for r in results] == found


# ---------------------------------------------------------------- customer summary

@pytest.mark.parametrize(("overview", "blocked"), [
    ("You said you are losing confidence at work.", False),  # the customer's own word
    ("Your exam score worries you.", False),
    ("The consultation had a score of 45.", True),
    ("Overall 45/100.", True),
    ("The astrologer needs coaching.", True),
    ("The performance was weak.", True),
])
def test_internal_information_blocks_the_approval(overview, blocked):
    lines = [Line("M1", "customer", "I am losing confidence and my exam score was low.")]
    checks = consultation.review_checks({"overview": overview}, lines, [])
    assert any(c["code"] == "internal_information" for c in checks) is blocked


# ---------------------------------------------------------------- which language model

@pytest.mark.parametrize(("memory", "files", "url", "chosen"), [
    (7_900, ("2B", "4B"), None, "llm-qwen3.5-2b"),
    (16_000, ("2B", "4B"), None, "llm-qwen3.5-4b"),
    (16_000, ("2B",), None, "llm-qwen3.5-2b"),  # only what is installed
    (7_900, (), None, "llm-qwen3.5-2b"),
    (7_900, (), "http://10.0.0.5:8080", "llm-qwen3.5-4b"),  # runs on another computer
])
def test_the_language_model_fits_the_computer(monkeypatch, tmp_path, memory, files, url, chosen):
    (tmp_path / "llm").mkdir()
    for size in files:
        (tmp_path / "llm" / f"Qwen3.5-{size}-Q4_K_M.gguf").touch()
    for name, value in (("models_dir", tmp_path), ("llm_url", url), ("llm_model", "auto")):
        monkeypatch.setattr(get_settings(), name, value)
    monkeypatch.setattr(llm, "memory_mb", lambda: (memory // 2, memory))
    assert llm.standard() == chosen
    assert llm.compares() is (chosen == "llm-qwen3.5-4b")  # the small model may not confirm statements
