
"""真实彩票购买账本：快乐8与双色球独立核算。

注意：
1. 只有确认实际购买的票，才能进入真实账本。
2. 双色球奖金必须采用当期官方公告的单注奖金。
3. 未开奖、未核验或未确认购买的期次，不计入真实盈亏。
"""

import json
import sqlite3
from pathlib import Path

BET_COST = 2.00

GAMES = {"kl8", "ss"}

# 双色球固定奖级奖金。一等奖、二等奖以当期官方公告为准。
SS_FIXED_PRIZES = {
    3: 3000.00,
    4: 200.00,
    5: 10.00,
    6: 5.00,
}


def connect(db_path="data/lottery.db"):
    """连接账本数据库，并自动创建目录和数据表。"""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row

    conn.execute("""
        CREATE TABLE IF NOT EXISTS actual_purchases (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game TEXT NOT NULL,
            issue TEXT NOT NULL,
            purchase_json TEXT NOT NULL,
            cost_rmb REAL NOT NULL,
            purchased_at TEXT NOT NULL,
            confirmed INTEGER NOT NULL DEFAULT 1,
            UNIQUE(game, issue)
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS settlements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            game TEXT NOT NULL,
            issue TEXT NOT NULL,
            actual_json TEXT NOT NULL,
            hit_detail_json TEXT NOT NULL,
            prize_tier INTEGER NOT NULL DEFAULT 0,
            prize_rmb REAL NOT NULL DEFAULT 0,
            source TEXT NOT NULL,
            settled_at TEXT NOT NULL,
            UNIQUE(game, issue)
        )
    """)

    conn.commit()
    return conn


def validate_purchase(game, numbers):
    """检查购买号码格式。"""
    if game not in GAMES:
        raise ValueError("彩种必须是 kl8 或 ss")

    if game == "kl8":
        if not isinstance(numbers, int) or not 1 <= numbers <= 80:
            raise ValueError("快乐8选一号码必须为1至80的整数")

    if game == "ss":
        if not isinstance(numbers, dict):
            raise ValueError("双色球号码格式应为 {'red': [...], 'blue': n}")

        red = numbers.get("red")
        blue = numbers.get("blue")

        if not isinstance(red, list) or len(red) != 6:
            raise ValueError("双色球必须选择6个红球")

        if len(set(red)) != 6 or any(
            not isinstance(n, int) or not 1 <= n <= 33 for n in red
        ):
            raise ValueError("红球必须是1至33之间的6个不同整数")

        if not isinstance(blue, int) or not 1 <= blue <= 16:
            raise ValueError("蓝球必须是1至16之间的整数")


def record_purchase(
    game,
    issue,
    numbers,
    purchased_at,
    confirmed=False,
    db_path="data/lottery.db"
):
    """记录真实购买。confirmed必须明确为True才计入账本。"""
    validate_purchase(game, numbers)

    if not confirmed:
        raise ValueError("尚未确认实际购买，不能写入真实购买账本")

    conn = connect(db_path)
    try:
        conn.execute("""
            INSERT INTO actual_purchases
            (game, issue, purchase_json, cost_rmb, purchased_at, confirmed)
            VALUES (?, ?, ?, ?, ?, 1)
        """, (
            game,
            str(issue),
            json.dumps(numbers, ensure_ascii=False),
            BET_COST,
            purchased_at
        ))
        conn.commit()
    finally:
        conn.close()


def ss_prize_tier(red_hits, blue_hit):
    """双色球单式票中奖等级，0表示未中奖。"""
    if red_hits == 6 and blue_hit:
        return 1
    if red_hits == 6:
        return 2
    if red_hits == 5 and blue_hit:
        return 3
    if red_hits == 5 or (red_hits == 4 and blue_hit):
        return 4
    if red_hits == 4 or (red_hits == 3 and blue_hit):
        return 5
    if blue_hit:
        return 6
    return 0


def calculate_settlement(game, purchased, actual, ss_official_prize=None):
    """计算单注命中情况和奖金。"""
    validate_purchase(game, purchased)

    if game == "kl8":
        if not isinstance(actual, list) or len(actual) != 20:
            raise ValueError("快乐8实际开奖号码必须是20个号码")
        if len(set(actual)) != 20 or any(
            not isinstance(n, int) or not 1 <= n <= 80 for n in actual
        ):
            raise ValueError("快乐8实际号码数据异常")

        hit = int(purchased in set(actual))
        prize = 4.50 if hit else 0.00

        return {
            "hit_detail": {"hit": hit, "selected_number": purchased},
            "prize_tier": 1 if hit else 0,
            "prize_rmb": prize,
        }

    if not isinstance(actual, dict):
        raise ValueError("双色球实际结果格式应为 {'red': [...], 'blue': n}")

    actual_red = actual.get("red")
    actual_blue = actual.get("blue")

    if not isinstance(actual_red, list) or len(actual_red) != 6:
        raise ValueError("实际红球必须为6个")
    if len(set(actual_red)) != 6 or any(
        not isinstance(n, int) or not 1 <= n <= 33 for n in actual_red
    ):
        raise ValueError("实际红球数据异常")
    if not isinstance(actual_blue, int) or not 1 <= actual_blue <= 16:
        raise ValueError("实际蓝球数据异常")

    red_hits = len(set(purchased["red"]) & set(actual_red))
    blue_hit = int(purchased["blue"] == actual_blue)
    tier = ss_prize_tier(red_hits, blue_hit)

    if tier == 0:
        prize = 0.00
    elif tier in (1, 2):
        if ss_official_prize is None:
            raise ValueError("双色球一、二等奖必须提供当期官方单注奖金")
        prize = float(ss_official_prize)
    else:
        prize = SS_FIXED_PRIZES[tier]

    if prize < 0:
        raise ValueError("奖金不能为负数")

    return {
        "hit_detail": {
            "red_hits": red_hits,
            "blue_hit": blue_hit
        },
        "prize_tier": tier,
        "prize_rmb": round(prize, 2),
    }


def settle_purchase(
    game,
    issue,
    actual,
    source,
    settled_at,
    ss_official_prize=None,
    db_path="data/lottery.db"
):
    """核对已登记的真实购买，并写入官方开奖结算结果。"""
    conn = connect(db_path)

    try:
        row = conn.execute("""
            SELECT * FROM actual_purchases
            WHERE game=? AND issue=? AND confirmed=1
        """, (game, str(issue))).fetchone()

        if row is None:
            raise ValueError("没有找到该期已确认的真实购买记录")

        purchased = json.loads(row["purchase_json"])

        result = calculate_settlement(
            game, purchased, actual, ss_official_prize
        )

        conn.execute("""
            INSERT INTO settlements
            (game, issue, actual_json, hit_detail_json,
             prize_tier, prize_rmb, source, settled_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            game,
            str(issue),
            json.dumps(actual, ensure_ascii=False),
            json.dumps(result["hit_detail"], ensure_ascii=False),
            result["prize_tier"],
            result["prize_rmb"],
            source,
            settled_at
        ))

        conn.commit()
        return result
    finally:
        conn.close()


def account_summary(game, db_path="data/lottery.db"):
    """汇总真实购买的累计投入、奖金、盈亏和中奖率。"""
    if game not in GAMES:
        raise ValueError("彩种必须是 kl8 或 ss")

    conn = connect(db_path)

    try:
        rows = conn.execute("""
            SELECT p.issue, p.cost_rmb, s.prize_rmb,
                   s.prize_tier, s.hit_detail_json
            FROM actual_purchases p
            LEFT JOIN settlements s
              ON p.game=s.game AND p.issue=s.issue
            WHERE p.game=? AND p.confirmed=1
            ORDER BY p.issue
        """, (game,)).fetchall()

        purchases = len(rows)
        settled = [r for r in rows if r["prize_rmb"] is not None]

        total_cost = sum(r["cost_rmb"] for r in rows)
        total_prize = sum(r["prize_rmb"] or 0 for r in settled)
        wins = sum(1 for r in settled if r["prize_rmb"] > 0)
        net = total_prize - total_cost

        return {
            "game": game,
            "purchased_draws": purchases,
            "settled_draws": len(settled),
            "unsettled_draws": purchases - len(settled),
            "winning_draws": wins,
            "win_rate": round(wins / len(settled), 6) if settled else None,
            "total_cost_rmb": round(total_cost, 2),
            "total_prize_rmb": round(total_prize, 2),
            "net_profit_rmb": round(net, 2),
            "return_rate": round(net / total_cost, 6) if total_cost else None,
        }
    finally:
        conn.close()
