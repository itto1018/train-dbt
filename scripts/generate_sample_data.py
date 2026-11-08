#!/usr/bin/env python3
"""学習用のサンプルデータ（jaffle_shop/data/*.parquet）を生成する。

乱数シードを固定しているため、何度実行しても同じデータが出力される。
件数を変えて試したい場合は N_CUSTOMERS / N_ORDERS を書き換えて再実行する。

Parquet の書き出しには DuckDB CLI を使う（brew install duckdb）。
列の型は Parquet ファイル自体に保存されるため、dbt 側で型を指定する必要はない。

    python3 scripts/generate_sample_data.py
"""

import csv
import random
import shutil
import subprocess
import tempfile
from datetime import date, timedelta
from pathlib import Path

SEED = 42
N_CUSTOMERS = 100
N_ORDERS = 200

START_DATE = date(2026, 1, 1)
END_DATE = date(2026, 8, 20)

DATA_DIR = Path(__file__).resolve().parent.parent / "jaffle_shop" / "data"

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


def write_parquet(name, columns, rows):
    """columns は (列名, DuckDB の型) のリスト。一時 CSV を経由して型付きで書き出す。"""
    path = DATA_DIR / f"{name}.parquet"
    with tempfile.TemporaryDirectory() as tmp:
        tmp_csv = Path(tmp) / f"{name}.csv"
        with tmp_csv.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([c for c, _ in columns])
            writer.writerows(rows)

        types = ", ".join(f"'{c}': '{t}'" for c, t in columns)
        sql = (
            f"copy (select * from read_csv('{tmp_csv}', header = true, columns = {{{types}}})) "
            f"to '{path}' (format parquet)"
        )
        subprocess.run(["duckdb", ":memory:", "-c", sql], check=True)
    print(f"wrote {path.relative_to(path.parents[2])} ({len(rows)} rows)")


def main():
    if shutil.which("duckdb") is None:
        raise SystemExit("duckdb コマンドが見つかりません。brew install duckdb で導入してください。")

    rng = random.Random(SEED)
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # --- customers -------------------------------------------------------
    customers = []
    for customer_id in range(1, N_CUSTOMERS + 1):
        customers.append([
            customer_id,
            rng.choice(GIVEN_NAMES),
            rng.choice(SURNAMES),
        ])
    write_parquet(
        "raw_customers",
        [("id", "integer"), ("first_name", "varchar"), ("last_name", "varchar")],
        customers,
    )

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
    write_parquet(
        "raw_orders",
        [("id", "integer"), ("user_id", "integer"), ("order_date", "date"), ("status", "varchar")],
        orders,
    )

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
    write_parquet(
        "raw_payments",
        [("id", "integer"), ("order_id", "integer"), ("payment_method", "varchar"), ("amount", "integer")],
        payments,
    )


if __name__ == "__main__":
    main()
