"""Arithmetic checks on one Form EC8A. Definitions live in METHODOLOGY.md.

A missing figure is never guessed. A check that needs one is "not_run".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping

PASS = "pass"
FLAG = "flag"
NOT_RUN = "not_run"


@dataclass(frozen=True)
class SheetFigures:
    registered_voters: int | None = None
    accredited_voters: int | None = None
    party_votes: Mapping[str, int] | None = None
    rejected_votes: int | None = None
    total_valid_votes: int | None = None
    total_votes_cast: int | None = None

    def __post_init__(self) -> None:
        numbers = {
            "registered_voters": self.registered_voters,
            "accredited_voters": self.accredited_voters,
            "rejected_votes": self.rejected_votes,
            "total_valid_votes": self.total_valid_votes,
            "total_votes_cast": self.total_votes_cast,
        }
        for party, votes in (self.party_votes or {}).items():
            numbers[f"party_votes[{party}]"] = votes
        for name, value in numbers.items():
            if value is None:
                continue
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{name} must be a whole number, got {value!r}")
            if value < 0:
                raise ValueError(f"{name} cannot be negative, got {value}")


@dataclass(frozen=True)
class CheckResult:
    code: str
    severity: str
    status: str
    detail: dict = field(default_factory=dict)


def _ov1(f: SheetFigures) -> CheckResult:
    if f.total_votes_cast is None or f.accredited_voters is None:
        return CheckResult("OV-1", "high", NOT_RUN)
    status = FLAG if f.total_votes_cast > f.accredited_voters else PASS
    return CheckResult("OV-1", "high", status, {"total_votes_cast": f.total_votes_cast, "accredited_voters": f.accredited_voters})


def _ov2(f: SheetFigures) -> CheckResult:
    if f.accredited_voters is None or f.registered_voters is None:
        return CheckResult("OV-2", "high", NOT_RUN)
    status = FLAG if f.accredited_voters > f.registered_voters else PASS
    return CheckResult("OV-2", "high", status, {"accredited_voters": f.accredited_voters, "registered_voters": f.registered_voters})


def _ar1(f: SheetFigures) -> CheckResult:
    if not f.party_votes or f.total_valid_votes is None:
        return CheckResult("AR-1", "medium", NOT_RUN)
    party_sum = sum(f.party_votes.values())
    status = FLAG if party_sum != f.total_valid_votes else PASS
    return CheckResult("AR-1", "medium", status, {"sum_party_votes": party_sum, "total_valid_votes": f.total_valid_votes})


def _ar2(f: SheetFigures) -> CheckResult:
    if f.total_valid_votes is None or f.rejected_votes is None or f.total_votes_cast is None:
        return CheckResult("AR-2", "medium", NOT_RUN)
    combined = f.total_valid_votes + f.rejected_votes
    status = FLAG if combined != f.total_votes_cast else PASS
    return CheckResult("AR-2", "medium", status, {"valid_plus_rejected": combined, "total_votes_cast": f.total_votes_cast})


def run_checks(figures: SheetFigures) -> list[CheckResult]:
    """Run every phase 1 arithmetic check, in a fixed order, the same way for every sheet."""
    return [_ov1(figures), _ov2(figures), _ar1(figures), _ar2(figures)]
