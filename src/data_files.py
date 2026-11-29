"""Public data layout and conversion between display dollars and accounting cents."""
from __future__ import annotations

import csv
from datetime import date
from pathlib import Path

from generate_data import SCHEMA

# Each entry gives the original logical field, the public heading and any
# explicit input type. This also defines the exact Power Query import mapping.
PUBLIC_FILES = {
    "customers": ("dim_client", (
        ("client_id", "customer_id"),
        ("client", "customer_name"),
        ("client_type", "customer_type"),
        ("country", "country_code"),
        ("onboard_date", "customer_since"),
    )),
    "accounts": ("dim_account", (
        ("account_id", "account_id"),
        ("account", "account_name"),
        ("client_id", "customer_id"),
        ("brand", "business_unit"),
        ("tier", "pricing_plan"),
        ("service_model", "service_option"),
        ("owner", "support_team"),
        ("live_date", "opening_date"),
        ("archive_date", "closing_date"),
    )),
    "products": ("dim_product", (
        ("product_id", "product_id"),
        ("product", "product_name"),
        ("product_type", "product_category"),
    )),
    "account_balances_by_day": ("fact_account_daily", (
        ("date", "date"),
        ("account_id", "account_id"),
        ("equity_cents", "closing_balance_usd", "usd"),
        ("deposit_cents", "deposits_usd", "usd"),
        ("withdrawal_cents", "withdrawals_usd", "usd"),
    )),
    "product_trading_by_day": ("fact_product_daily", (
        ("date", "date"),
        ("account_id", "account_id"),
        ("product_id", "product_id"),
        ("volume", "trading_amount_usd"),
        ("commission_cents", "commission_earned_usd", "usd"),
        ("spread_cents", "price_difference_earned_usd", "usd"),
        ("cost_cents", "service_cost_usd", "usd"),
        ("pnl_cents", "operating_profit_usd", "usd"),
    )),
    "monthly_billing": ("fact_billing", (
        ("month", "billing_month"),
        ("account_id", "account_id"),
        ("client_name", "customer_name", "str"),
        ("pnl_cents", "profit_before_adjustments_usd", "usd"),
        ("minimum_fee_cents", "extra_fee_charged_usd", "usd"),
        ("volume_rebate_cents", "trading_rebate_usd", "usd"),
        ("partner_credit_cents", "partner_credit_usd", "usd"),
        ("billed_pnl_cents", "profit_after_adjustments_usd", "usd"),
        ("volume", "trading_amount_usd"),
        ("commission_cents", "commission_earned_usd", "usd"),
    )),
    "billing_exceptions": ("billing_override", (
        ("month", "billing_month"),
        ("account_id", "account_id"),
        ("override_type", "exception_type"),
        ("override_floor_cents", "replacement_fee_threshold_usd", "usd"),
    )),
    "risk_book_by_day": ("fact_risk_daily", (
        ("date", "date"),
        ("book", "risk_activity", "str"),
        ("volume", "trading_amount_usd"),
        ("pnl_cents", "profit_or_loss_usd", "usd"),
        ("eod_open_notional", "positions_still_open_usd"),
    )),
    "performance_targets": ("okr_target", (
        ("period", "target_period", "str"),
        ("period_start", "start_date", "date"),
        ("period_end", "end_date", "date"),
        ("metric_label", "what_we_measure"),
        ("target", "target_value"),
    )),
}


def public_fields(filename):
    source, columns = PUBLIC_FILES[filename]
    return tuple((field, label, kind[0] if kind else SCHEMA[source][field]) for field, label, *kind in columns)


def display_dollars(cents):
    dollars, remainder = divmod(abs(cents), 100)
    sign = "-" if cents < 0 else ""
    return f"{sign}{dollars}.{remainder:02d}"


def display_customer(name):
    return name.replace("Fictional Institution", "Customer", 1)


def write_public_csv(output: Path, tables):
    output.mkdir(parents=True, exist_ok=True)
    customer_names = {row["client_id"]: display_customer(row["client"]) for row in tables["dim_client"]}
    accounts = {row["account_id"]: row["client_id"] for row in tables["dim_account"]}
    books = {row["book_id"]: row["book"] for row in tables["dim_risk_book"]}
    periods = {row["period_id"]: row for row in tables["okr_period"]}

    for filename, (table, _) in PUBLIC_FILES.items():
        columns = public_fields(filename)
        with (output / f"{filename}.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow([label for _, label, _ in columns])
            for original in tables[table]:
                row = dict(original)
                if table == "dim_client":
                    row["client"] = customer_names[row["client_id"]]
                elif table == "fact_billing":
                    row["client_name"] = customer_names[accounts[row["account_id"]]]
                elif table == "fact_risk_daily":
                    row["book"] = books[row["book_id"]]
                elif table == "okr_target":
                    period = periods[row["period_id"]]
                    row.update({key: period[key] for key in ("period", "period_start", "period_end")})
                writer.writerow([display_dollars(row[field]) if kind == "usd" else row[field]
                                 for field, _, kind in columns])


def parse_value(value, kind):
    if value == "":
        return None
    if kind == "usd":
        whole, fraction = value.split(".")
        if len(fraction) != 2:
            raise ValueError(f"USD amount requires two decimal places: {value}")
        sign = -1 if whole.startswith("-") else 1
        return sign * (abs(int(whole)) * 100 + int(fraction))
    if kind == "int":
        return int(value)
    if kind == "date":
        return date.fromisoformat(value)
    return value


def read_public_rows(directory, filename):
    columns = public_fields(filename)
    with (directory / f"{filename}.csv").open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if tuple(reader.fieldnames or ()) != tuple(label for _, label, _ in columns):
            raise ValueError(f"Unexpected column headings in {filename}.csv")
        return [{field: parse_value(row[label], kind) for field, label, kind in columns} for row in reader]
