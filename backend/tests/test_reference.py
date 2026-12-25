"""The generated lists in docs/ must always describe the current code."""
from __future__ import annotations

from app import reference


def test_generated_lists_in_the_documents_are_up_to_date():
    old = reference.outdated()
    assert not old, f"Run: python -m app.reference   Out of date: {', '.join(old)}"
