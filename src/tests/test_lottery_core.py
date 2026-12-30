import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from lottery_core import (
    ss_hit_counts,
    ss_prize_tier,
    k8_select_one_hit,
    Ledger,
    theoretical_ss_first_prize_probability,
)


def test_ss_first_prize():
    result = ss_hit_counts(
        [1, 2, 3, 4, 5, 6], 1,
        [1, 2, 3, 4, 5, 6], 1
    )
    assert result == {"red_hits": 6, "blue_hit": 1}
    assert ss_prize_tier(6, 1) == 1


def test_ss_sixth_prize():
    assert ss_prize_tier(0, 1) == 6


def test_ss_no_prize():
    assert ss_prize_tier(0, 0) == 0


def test_k8_select_one_hit():
    actual = list(range(1, 21))
    assert k8_select_one_hit(10, actual) == 1
    assert k8_select_one_hit(80, actual) == 0


def test_ledger():
    ledger = Ledger()
    ledger.add_purchase(1)
    ledger.add_verified_prize(5)

    result = ledger.summary()
    assert result["total_cost_rmb"] == 2
    assert result["verified_prize_rmb"] == 5
    assert result["net_profit_rmb"] == 3


def test_ss_probability():
    result = theoretical_ss_first_prize_probability()
    assert result["total_outcomes"] == 17721088
