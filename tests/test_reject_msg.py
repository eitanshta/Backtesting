"""Rejection messages must name the ACTUAL rule (src/state_machine.reject_msg).

Both paper_bot and paper_sim hardcoded "< floor" for every rejection. Observed live
2026-08-17 02:05: "long R=17.50 < floor" against a floor of 8.0 — the real cause was
max_r_vol_mult 2.0 x vol24 7.44 = 14.88, i.e. the setup was too WIDE, not too tight.
A log that says the opposite of what happened is worse than no log: it was used to
characterise which gate was filtering the session, and it was wrong.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.state_machine import REJECT_REASONS, reject_msg   # noqa: E402


def test_the_live_case_no_longer_says_floor():
    m = reject_msg("long", 17.5, "above_vol_cap")
    assert "17.50" in m
    assert "floor" not in m
    assert "WIDE" in m or "vol24" in m


def test_a_genuine_floor_rejection_says_floor():
    m = reject_msg("short", 5.75, "below_floor")
    assert "5.75" in m and "floor" in m


@pytest.mark.parametrize("reason", sorted(REJECT_REASONS))
def test_every_reason_the_machine_can_emit_has_its_own_wording(reason):
    m = reject_msg("long", 10.0, reason)
    assert REJECT_REASONS[reason] in m


def test_distinct_reasons_produce_distinct_messages():
    msgs = {reject_msg("long", 10.0, r) for r in REJECT_REASONS}
    assert len(msgs) == len(REJECT_REASONS)


def test_unknown_reason_is_surfaced_not_swallowed():
    m = reject_msg("long", 10.0, "something_new")
    assert "something_new" in m


def test_missing_reason_does_not_claim_a_cause():
    m = reject_msg("long", 10.0, None)
    assert "floor" not in m


def test_non_numeric_r_never_raises():
    assert "n/a" in reject_msg("long", "n/a", "below_floor")
