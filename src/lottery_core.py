
from dataclasses import dataclass
from typing import Optional


BET_COST = 2.0


def validate_ss(red, blue):
    """Validate one single-ticket set for Super Lotto."""
    if len(red) != 6 or len(set(red)) != 6:
        raise ValueError("双色球红球必须是6个不重复号码")

    if any(not isinstance(n, int) or n < 1 or n > 33 for n in red):
        raise ValueError("双色球红球必须在1至33之间")

    if not isinstance(blue, int) or not 1 <= blue <= 16:
        raise ValueError("双色球蓝球必须在1至16之间")

    return True


def validate_ss_result(red, blue):
    return validate_ss(red, blue)


def ss_hit_counts(pred_red, pred_blue, actual_red, actual_blue):
    """Return red and blue hit counts."""
    validate_ss(pred_red, pred_blue)
    validate_ss_result(actual_red, actual_blue)

    red_hits = len(set(pred_red) & set(actual_red))
    blue_hit = int(pred_blue == actual_blue)

    return {
        "red_hits": red_hits,
        "blue_hit": blue_hit,
    }


def ss_prize_tier(red_hits, blue_hit):
    """
    Classify a single 双色球 ticket.
    Returns prize tier 1-6, or 0 for no prize.
    """
    if red_hits == 6 and blue_hit == 1:
        return 1
    if red_hits == 6:
        return 2
    if red_hits == 5 and blue_hit == 1:
        return 3
    if (red_hits == 5) or (red_hits == 4 and blue_hit == 1):
        return 4
    if (red_hits == 4) or (red_hits == 3 and blue_hit == 1):
        return 5
    if blue_hit == 1:
        return 6
    return 0


def k8_select_one_hit(prediction, actual_numbers):
    """Check whether a 快乐8选一 number is drawn."""
    if not isinstance(prediction, int) or not 1 <= prediction <= 80:
        raise ValueError("快乐8选一号码必须在1至80之间")

    if len(actual_numbers) != 20 or len(set(actual_numbers)) != 20:
        raise ValueError("快乐8开奖号码必须是20个不重复号码")

    if any(not isinstance(n, int) or not 1 <= n <= 80
           for n in actual_numbers):
        raise ValueError("快乐8开奖号码必须在1至80之间")

    return int(prediction in set(actual_numbers))


@dataclass
class Ledger:
    """Actual purchase ledger. Only verified real purchases belong here."""
    tickets: int = 0
    total_cost: float = 0.0
    verified_prize: float = 0.0

    def add_purchase(self, tickets=1):
        if not isinstance(tickets, int) or tickets <= 0:
            raise ValueError("购买注数必须是正整数")
        self.tickets += tickets
        self.total_cost += tickets * BET_COST

    def add_verified_prize(self, amount):
        if amount < 0:
            raise ValueError("奖金不能为负数")
        self.verified_prize += float(amount)

    def summary(self):
        net = self.verified_prize - self.total_cost
        roi = net / self.total_cost if self.total_cost else 0.0

        return {
            "tickets": self.tickets,
            "total_cost_rmb": round(self.total_cost, 2),
            "verified_prize_rmb": round(self.verified_prize, 2),
            "net_profit_rmb": round(net, 2),
            "return_rate": round(roi, 6),
        }


def theoretical_ss_first_prize_probability():
    """Exact single-ticket first-prize probability."""
    from math import comb
    total = comb(33, 6) * 16
    return {
        "favorable_outcomes": 1,
        "total_outcomes": total,
        "probability": 1 / total,
    }
