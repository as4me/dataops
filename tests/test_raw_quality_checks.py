"""Тесты описания проверок RAW: имена уникальны, предикаты работают."""

from scripts.raw_quality_check import CHECKS


def test_checks_have_unique_names():
    names = [name for name, _, _ in CHECKS]

    assert len(CHECKS) == 5
    assert len(names) == len(set(names))


def test_non_empty_predicates():
    predicate = next(pred for name, _, pred in CHECKS if name == "raw_returns: есть данные")

    assert predicate(1)
    assert not predicate(0)


def test_zero_tolerance_predicates():
    zero_checks = [pred for name, _, pred in CHECKS if "refund_amount >= 0" in name]

    assert len(zero_checks) == 1
    assert zero_checks[0](0)
    assert not zero_checks[0](1)
