import pytest

from openvote.checks import FLAG, NOT_RUN, PASS, SheetFigures, run_checks


def by_code(results):
    return {r.code: r.status for r in results}


def clean_sheet(**overrides):
    values = dict(
        registered_voters=800,
        accredited_voters=300,
        party_votes={"P1": 120, "P2": 100, "P3": 60},
        rejected_votes=20,
        total_valid_votes=280,
        total_votes_cast=300,
    )
    values.update(overrides)
    return SheetFigures(**values)


def test_consistent_sheet_passes_everything():
    assert by_code(run_checks(clean_sheet())) == {"OV-1": PASS, "OV-2": PASS, "AR-1": PASS, "AR-2": PASS}


def test_over_voting_is_flagged():
    assert by_code(run_checks(clean_sheet(total_votes_cast=301, rejected_votes=21)))["OV-1"] == FLAG


def test_votes_equal_to_accredited_is_not_over_voting():
    assert by_code(run_checks(clean_sheet()))["OV-1"] == PASS


def test_accredited_above_registered_is_flagged():
    assert by_code(run_checks(clean_sheet(registered_voters=299)))["OV-2"] == FLAG


def test_party_votes_not_adding_up_is_flagged():
    assert by_code(run_checks(clean_sheet(total_valid_votes=281, rejected_votes=19)))["AR-1"] == FLAG


def test_valid_plus_rejected_mismatch_is_flagged():
    assert by_code(run_checks(clean_sheet(rejected_votes=25)))["AR-2"] == FLAG


def test_missing_figures_are_never_guessed():
    results = by_code(run_checks(SheetFigures(accredited_voters=300)))
    assert set(results.values()) == {NOT_RUN}


def test_check_order_is_fixed():
    assert [r.code for r in run_checks(SheetFigures())] == ["OV-1", "OV-2", "AR-1", "AR-2"]


@pytest.mark.parametrize("bad", [-1, 1.5, "300", True])
def test_invalid_numbers_are_rejected(bad):
    with pytest.raises(ValueError):
        SheetFigures(accredited_voters=bad)


def test_invalid_party_votes_are_rejected():
    with pytest.raises(ValueError):
        SheetFigures(party_votes={"P1": -5})
