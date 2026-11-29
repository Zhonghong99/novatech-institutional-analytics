"""Deterministic fictional portfolio data. Run with Python 3.11+."""
from __future__ import annotations

import argparse
import csv
import random
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
START = date(2025, 1, 1)
END = date(2026, 10, 31)
SEED = 68421
ONE_DAY = timedelta(days=1)

# CSV column types are also used to generate the import schema.
SCHEMA = {
    "dim_date": {"date": "date", "year": "int", "month_label": "str", "month_sort": "int"},
    "dim_month": {"month": "date", "year": "int", "month_label": "str", "month_sort": "int"},
    "dim_client": {"client_id": "str", "client": "str", "client_type": "str", "country": "str", "onboard_date": "date"},
    "dim_account": {"account_id": "str", "account": "str", "client_id": "str", "brand": "str", "tier": "str", "scope": "str", "service_model": "str", "owner": "str", "live_date": "date", "archive_date": "date", "status": "str"},
    "dim_product": {"product_id": "str", "product": "str", "product_type": "str"},
    "dim_risk_book": {"book_id": "str", "book": "str", "book_type": "str"},
    "fact_product_daily": {"date": "date", "account_id": "str", "product_id": "str", "volume": "int", "commission_cents": "int", "spread_cents": "int", "cost_cents": "int", "pnl_cents": "int"},
    "fact_account_daily": {"date": "date", "account_id": "str", "volume": "int", "commission_cents": "int", "spread_cents": "int", "cost_cents": "int", "pnl_cents": "int", "equity_cents": "int", "deposit_cents": "int", "withdrawal_cents": "int"},
    "fact_risk_daily": {"date": "date", "book_id": "str", "volume": "int", "pnl_cents": "int", "eod_open_notional": "int"},
    "billing_override": {"month": "date", "account_id": "str", "override_type": "str", "override_floor_cents": "int"},
    "fact_billing": {"month": "date", "account_id": "str", "eligible_days": "int", "fee_owner": "int", "volume": "int", "commission_cents": "int", "pnl_cents": "int", "prorated_floor_cents": "int", "minimum_fee_cents": "int", "volume_rebate_cents": "int", "partner_credit_cents": "int", "billed_pnl_cents": "int", "override_type": "str"},
    "okr_period": {"period_id": "str", "period": "str", "sort": "int", "period_start": "date", "period_end": "date"},
    "okr_target": {"period_id": "str", "metric": "str", "metric_label": "str", "target": "int", "sort": "int"},
}
KEYS = {
    "dim_date": ("date",), "dim_month": ("month",), "dim_client": ("client_id",),
    "dim_account": ("account_id",), "dim_product": ("product_id",), "dim_risk_book": ("book_id",),
    "fact_product_daily": ("date", "account_id", "product_id"), "fact_account_daily": ("date", "account_id"),
    "fact_risk_daily": ("date", "book_id"), "billing_override": ("month", "account_id"),
    "fact_billing": ("month", "account_id"), "okr_period": ("period_id",), "okr_target": ("period_id", "metric"),
}
ECONOMICS = ("volume", "commission_cents", "spread_cents", "cost_cents", "pnl_cents")
PRODUCTS = (
    ("P01", "Currency Streaming", "FX"), ("P02", "Currency Forwards", "FX"),
    ("P03", "Equity Routing", "Equity"), ("P04", "Index Basket", "Equity"),
    ("P05", "Metals Clearing", "Commodity"), ("P06", "Digital Asset Routing", "Digital Assets"),
)
RISK_BOOKS = (
    ("RB1", "Client Offsets", "Client"),
    ("RB2", "Systematic Hedge", "Automated"),
    ("RB3", "Discretionary Hedge", "Manual"),
)
METRICS = (("PNL", "Net Company PnL"), ("ADV", "Average Daily Volume"), ("ACTIVE", "Active Clients"),
           ("MDPM", "Managed DPM"), ("RDPM", "Risk Book DPM"), ("ONBOARD", "All-Time Onboarded"))
PERIODS = (
    ("6M", "6 Months", 1, date(2025, 5, 1), date(2025, 10, 31), (330000, 180000000, 12, 17, 22, None)),
    ("12M", "12 Months", 2, date(2025, 5, 1), date(2026, 4, 30), (880000, 195000000, 17, 18, 24, None)),
    ("18M", "18 Months", 3, date(2025, 5, 1), END, (1700000, 215000000, 20, 20, 24, None)),
)


def days(start, end):
    for offset in range((end - start).days + 1):
        yield start + timedelta(days=offset)


def month_start(day):
    return day.replace(day=1)


def next_month(month):
    return (month.replace(day=28) + timedelta(days=4)).replace(day=1)


def round_ratio(numerator, denominator):
    """Round nonnegative ratios to nearest cent, with half cents rounded up."""
    return (2 * numerator + denominator) // (2 * denominator)


def in_scope(account):
    return account["scope"] in ("Prime", "Core")


def overlaps(account, start, stop):
    return account["live_date"] < stop and (account["archive_date"] is None or account["archive_date"] > start)


def make_accounts():
    clients, accounts = [], []
    for i in range(1, 23):
        client_id = f"CL-{i:03d}"
        onboard = START - timedelta(days=50 - i * 4) if i <= 8 else START + timedelta(days=(i - 8) * 40)
        clients.append(dict(client_id=client_id, client=f"Fictional Institution {i:02d}",
                            client_type=("Asset Manager", "Proprietary Firm", "Hedge Fund")[i % 3],
                            country=("MY", "SG", "AU", "GB", "CA")[i % 5], onboard_date=onboard))
        for j in range(1, 3 + int(i % 4 == 0)):
            live = onboard + timedelta(days=(j - 1) * 36)
            archive = live + timedelta(days=140 + j * 15) if i in (2, 6, 12) or (j == 2 and i % 3 == 0) else None
            brand = "SkyLink" if i % 7 == 0 else ("NovaTech_Global", "NovaTech_APAC")[(i + j) % 2]
            tier = "Refer" if brand == "SkyLink" or i % 11 == 0 else ("Prime" if i % 3 else "Core")
            scope = brand if brand == "SkyLink" else tier
            status = "Scheduled" if live > END else "Archived" if archive and archive <= END else "Live"
            accounts.append(dict(account_id=f"AC-{i:03d}-{j}", account=f"Account {i:02d}-{j}",
                                 client_id=client_id, brand=brand, tier=tier, scope=scope,
                                 service_model="Managed" if j % 2 else "Self-Service",
                                 owner=("Operations Pod A", "Operations Pod B", "Operations Pod C")[i % 3],
                                 live_date=live, archive_date=archive, status=status))
    return clients, accounts


def make_activity(accounts, rng):
    account_rows, product_rows = [], []
    for index, account in enumerate(accounts):
        equity = 0
        stop = min(account["archive_date"] or END + ONE_DAY, END + ONE_DAY)
        for day in days(max(START, account["live_date"]), stop - ONE_DAY):
            sums = dict.fromkeys(ECONOMICS, 0)
            dormant = index % 13 == 0 and day >= date(2026, 7, 1)
            if not dormant and day.weekday() < 5 and rng.randrange(5) != 0:
                for product_id, _, _ in rng.sample(PRODUCTS, rng.randint(1, 3)):
                    volume = rng.randint(100, 11800) * 1000
                    commission = round_ratio(volume * rng.randint(45, 111), 10000)
                    spread = round_ratio(volume * rng.randint(20, 87), 10000)
                    cost = round_ratio(volume * rng.randint(52, 174), 10000)
                    pnl = commission + spread - cost
                    product_rows.append(dict(zip(SCHEMA["fact_product_daily"],
                                                 (day, account["account_id"], product_id, volume, commission, spread, cost, pnl))))
                    for field, value in zip(ECONOMICS, (volume, commission, spread, cost, pnl)):
                        sums[field] += value
            deposit = rng.randint(6_000_000, 180_000_000) if not dormant and (equity == 0 or day.day == 12) else 0
            withdrawal = equity if index % 17 == 0 and day == END else min(equity, rng.randint(500_000, 3_000_000)) if not dormant and day.day == 22 else 0
            equity += deposit - withdrawal
            account_rows.append(dict(date=day, account_id=account["account_id"], **sums, equity_cents=equity,
                                     deposit_cents=deposit, withdrawal_cents=withdrawal))
    return account_rows, product_rows


def make_billing(accounts, activity, months):
    activity_totals = defaultdict(lambda: dict.fromkeys(("volume", "commission_cents", "pnl_cents"), 0))
    for row in activity:
        total = activity_totals[month_start(row["date"]), row["account_id"]]
        for field in total:
            total[field] += row[field]
    overrides, ledger = [], []
    for month in months:
        stop = next_month(month)
        eligible = [account for account in accounts if in_scope(account) and overlaps(account, month, stop)]
        owners = {}
        for account in sorted(eligible, key=lambda item: (item["live_date"], item["account_id"])):
            owners.setdefault(account["client_id"], account["account_id"])
        for account in eligible:
            account_id = account["account_id"]
            owner = owners[account["client_id"]] == account_id
            eligible_days = (min(stop, account["archive_date"] or stop) - max(month, account["live_date"])).days
            amounts = activity_totals[month, account_id]
            floor = 780_000 if account["tier"] == "Prime" else 425_000
            override_type = "Standard"
            if owner and ((month, account_id) in {(date(2025, 5, 1), "AC-001-1"), (date(2026, 9, 1), "AC-004-1")}):
                override_type, floor = ("Waived", 0) if month.year == 2025 else ("Custom Floor", 1_250_000)
                overrides.append(dict(month=month, account_id=account_id, override_type=override_type, override_floor_cents=floor))
            prorated = round_ratio(floor * eligible_days, (stop - month).days) if owner else 0
            minimum_fee = max(prorated - amounts["commission_cents"], 0)
            volume = amounts["volume"]
            rebate = 0
            if account["tier"] == "Prime" and account["brand"] == "NovaTech_Global":
                band_1 = max(0, min(volume, 75_000_000) - 25_000_000)
                band_2 = max(0, volume - 75_000_000)
                rebate = round_ratio(band_1 * 400 + band_2 * 800, 1_000_000)
            credit = round_ratio(volume * 175, 1_000_000) if account["service_model"] == "Managed" else 0
            billed_pnl = amounts["pnl_cents"] + minimum_fee - rebate - credit
            ledger.append(dict(month=month, account_id=account_id, eligible_days=eligible_days, fee_owner=int(owner),
                               **amounts, prorated_floor_cents=prorated, minimum_fee_cents=minimum_fee,
                               volume_rebate_cents=rebate, partner_credit_cents=credit,
                               billed_pnl_cents=billed_pnl, override_type=override_type))
    return ledger, overrides


def generate(seed=SEED):
    rng = random.Random(seed)
    calendar = []
    month_rows = []
    for day in days(START, END):
        label = f"{day.year}-{day.month:02d}"
        fields = dict(year=day.year, month_label=label, month_sort=day.year * 100 + day.month)
        calendar.append(dict(date=day, **fields))
        if day.day == 1:
            month_rows.append(dict(month=day, **fields))
    clients, accounts = make_accounts()
    account_rows, product_rows = make_activity(accounts, rng)
    billing, overrides = make_billing(accounts, account_rows, [row["month"] for row in month_rows])
    risk_rows = []
    for day in days(START, END):
        for book_id, _, _ in RISK_BOOKS:
            volume = rng.randint(5, 200) * 100_000 if day.weekday() < 5 else 0
            pnl = volume * rng.randint(-32, 55) // 10_000
            risk_rows.append(dict(date=day, book_id=book_id, volume=volume, pnl_cents=pnl,
                                  eod_open_notional=rng.randint(20, 180) * 100_000))
    return {
        "dim_date": calendar, "dim_month": month_rows, "dim_client": clients, "dim_account": accounts,
        "dim_product": [dict(zip(SCHEMA["dim_product"], row)) for row in PRODUCTS],
        "dim_risk_book": [dict(zip(SCHEMA["dim_risk_book"], row)) for row in RISK_BOOKS],
        "fact_product_daily": product_rows, "fact_account_daily": account_rows, "fact_risk_daily": risk_rows,
        "billing_override": overrides, "fact_billing": billing,
        "okr_period": [dict(zip(SCHEMA["okr_period"], row[:5])) for row in PERIODS],
        "okr_target": [dict(zip(SCHEMA["okr_target"], (key, metric, label, target, order)))
                       for key, _, _, _, _, targets in PERIODS
                       for order, ((metric, label), target) in enumerate(zip(METRICS, targets), 1)],
    }


def write_csv(output, tables):
    output.mkdir(parents=True, exist_ok=True)
    for table, fields in SCHEMA.items():
        with (output / f"{table}.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(tables[table])


if __name__ == "__main__":
    from data_files import PUBLIC_FILES, write_public_csv

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "data")
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--audit-out", type=Path, help="Optional detailed audit CSVs in a separate folder")
    args = parser.parse_args()
    if args.audit_out and args.audit_out.resolve() == args.out.resolve():
        parser.error("--audit-out must be a separate folder from --out")
    tables = generate(args.seed)
    write_public_csv(args.out, tables)
    if args.audit_out:
        write_csv(args.audit_out, tables)
    for filename, (table, _) in PUBLIC_FILES.items():
        print(f"{filename}.csv: {len(tables[table]):,}")
