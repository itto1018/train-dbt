#!/usr/bin/env python3
"""学習用のサンプルデータ（seeds/*.csv）を生成する。

乱数シードを固定しているため、何度実行しても同じデータが出力される。
件数を変えて試したい場合は N_CUSTOMERS / N_ORDERS を書き換えて再実行する。

    python3 scripts/generate_seed_data.py
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

SEED = 42
N_CUSTOMERS = 100
N_ORDERS = 200

START_DATE = date(2026, 1, 1)
END_DATE = date(2026, 8, 20)

SEEDS_DIR = Path(__file__).resolve().parent.parent / "jaffle_shop" / "seeds"

SURNAMES = [
    "Sato", "Suzuki", "Takahashi", "Tanaka", "Watanabe", "Ito", "Yamamoto",
    "Nakamura", "Kobayashi", "Kato", "Yoshida", "Yamada", "Sasaki", "Yamaguchi",
    "Matsumoto", "Inoue", "Kimura", "Hayashi", "Shimizu", "Saito",
]
GIVEN_NAMES = [
    "Haruto", "Yuto", "Sota", "Yuki", "Hina", "Aoi", "Sakura", "Riko",
    "Ren", "Kaito", "Mei", "Yui", "Sora", "Rin", "Itsuki", "Nanami",
    "Takumi", "Miyu", "Kenta", "Akari",
]

# 注文ステータスと出現比率
ORDER_STATUSES = [
    ("completed", 0.55),
    ("shipped", 0.20),
    ("placed", 0.15),
    ("return_pending", 0.05),
    ("returned", 0.05),
]

# 支払い方法と出現比率
PAYMENT_METHODS = [
    ("credit_card", 0.55),
    ("bank_transfer", 0.20),
    ("coupon", 0.15),
    ("gift_card", 0.10),
]


def weighted_choice(rng, pairs):
    values = [v for v, _ in pairs]
    weights = [w for _, w in pairs]
    return rng.choices(values, weights=weights, k=1)[0]


def write_csv(filename, header, rows):
    path = SEEDS_DIR / filename
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"wrote {path.relative_to(path.parents[2])} ({len(rows)} rows)")


def main():
    rng = random.Random(SEED)
    SEEDS_DIR.mkdir(parents=True, exist_ok=True)

    # --- customers -------------------------------------------------------
    customers = []
    for customer_id in range(1, N_CUSTOMERS + 1):
        customers.append([
            customer_id,
            rng.choice(GIVEN_NAMES),
            rng.choice(SURNAMES),
        ])
    write_csv("raw_customers.csv", ["id", "first_name", "last_name"], customers)

    # --- orders ----------------------------------------------------------
    # 一部の顧客は注文なし（LEFT JOIN の挙動を学べるように）
    ordering_customers = list(range(1, int(N_CUSTOMERS * 0.85) + 1))
    span_days = (END_DATE - START_DATE).days

    orders = []
    for order_id in range(1, N_ORDERS + 1):
        order_date = START_DATE + timedelta(days=rng.randint(0, span_days))
        orders.append([
            order_id,
            rng.choice(ordering_customers),
            order_date.isoformat(),
            weighted_choice(rng, ORDER_STATUSES),
        ])
    orders.sort(key=lambda r: r[2])
    # order_date でソートし直したうえで id を振り直す（時系列に自然な並びにする）
    for new_id, row in enumerate(orders, start=1):
        row[0] = new_id
    write_csv("raw_orders.csv", ["id", "user_id", "order_date", "status"], orders)

    # --- payments --------------------------------------------------------
    # 金額は「セント（最小通貨単位）」で保持する。
    # dollars への変換はマクロ cents_to_dollars() で行う。
    payments = []
    payment_id = 0
    for order in orders:
        order_id, _, _, status = order

        # placed（未確定）は支払いレコードが無いケースを混ぜる
        if status == "placed" and rng.random() < 0.4:
            continue

        # 1割程度は分割払い（1注文に複数レコード）
        n_payments = 2 if rng.random() < 0.10 else 1
        for _ in range(n_payments):
            payment_id += 1
            amount_cents = rng.randrange(500, 3000, 25)
            # 返品済みはマイナス金額で記録する
            if status == "returned":
                amount_cents = -amount_cents
            payments.append([
                payment_id,
                order_id,
                weighted_choice(rng, PAYMENT_METHODS),
                amount_cents,
            ])
    write_csv(
        "raw_payments.csv",
        ["id", "order_id", "payment_method", "amount"],
        payments,
    )


if __name__ == "__main__":
    main()
