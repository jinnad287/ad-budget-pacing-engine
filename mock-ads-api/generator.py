"""Frozen reporting fixture shared by the seed and mock service."""

from random import Random
from datetime import date, timedelta

M = 1_000_000
START = date(2026, 4, 1)
accounts = [
    ("Northstar Retail", "USD", "America/New_York", 30000, 1),
    ("Cedar & Co.", "USD", "America/Denver", 36000, 1),
    ("Lotus Studio", "INR", "Asia/Kolkata", 2400000, 50),
    ("Harbor Goods", "USD", "America/Los_Angeles", 41000, 1),
    ("Nova Travel", "USD", "America/Chicago", 28000, 1),
    ("Greenline", "USD", "America/Denver", 33000, 1),
    ("Monsoon Home", "INR", "Asia/Kolkata", 1800000, 50),
    ("Cobalt Coffee", "INR", "Asia/Kolkata", 2100000, 50),
]
names = [
    ("Spring Prospecting", "Search", 400),
    ("Brand Search", "Search", 350),
    ("Shopping Essentials", "Shopping", 320),
    ("Retargeting", "Display", 260),
    ("Product Discovery", "Video", 200),
]


def generate(a):
    scale = accounts[a - 1][-1]
    rng = Random(70 + a)
    totals = [
        800,
        1100,
        900,
        1350,
        950,
        1250,
        1150,
        1400,
        1150,
        1350,
        1100,
        1550,
        1200,
        1250,
        1500,
    ]
    rows = []
    for offset in range(-74, 16):
        total = totals[offset - 1] if offset > 0 else rng.randrange(850, 1300)
        first = (
            [288, 304, 320, 336, 352, 304, 336, 350][offset - 8] if offset >= 8 else 240
        )
        costs = [first, int(total * 0.24), int(total * 0.21), int(total * 0.16)]
        costs.append(total - sum(costs))
        for i, cost in enumerate(costs):
            clicks = round(cost / (1.7 + 0.2 * i + rng.uniform(-0.15, 0.15)))
            ctr = 0.05 + rng.uniform(-0.005, 0.005)
            conv = (
                (5 if offset == 15 and a == 1 else 8)
                if i == 0
                else round(cost / (25 + i * 3 + rng.uniform(-3, 3)), 2)
            )
            if offset == 15 and a == 1:
                if i == 2:
                    clicks = 80
                if i == 3:
                    ctr = 0.023
            rows.append(
                (
                    10 * a + i,
                    START + timedelta(days=offset - 1),
                    cost * scale * M,
                    clicks,
                    round(clicks / ctr),
                    conv,
                )
            )
    return rows
