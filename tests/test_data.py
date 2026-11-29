"""Validate the checked-in CSVs with an independent SQLite calculation."""
from __future__ import annotations

import hashlib
import sqlite3
import sys
import tempfile
from collections import defaultdict
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from data_files import PUBLIC_FILES, read_public_rows, write_public_csv
from generate_data import (ECONOMICS, END, KEYS, METRICS, PERIODS, SCHEMA, START, days, generate, make_billing, write_csv)

SCOPE = "('Prime', 'Core')"


def public_tables(directory):
    """Load the actual release CSVs for the independent SQL assertions."""
    data = {}
    for filename, (table, _) in PUBLIC_FILES.items():
        data[table] = read_public_rows(directory, filename)

    data["dim_date"] = [dict(date=day, year=day.year, month_label=day.isoformat()[:7],
                            month_sort=day.year * 100 + day.month) for day in days(START, END)]
    data["dim_month"] = [dict(month=row["date"], year=row["year"], month_label=row["month_label"],
                             month_sort=row["month_sort"]) for row in data["dim_date"] if row["date"].day == 1]
    for row in data["dim_account"]:
        row["scope"] = "SkyLink" if row["brand"] == "SkyLink" else row["tier"]
        if row["live_date"] > END:
            row["status"] = "Scheduled"
        elif row["archive_date"] and row["archive_date"] <= END:
            row["status"] = "Archived"
        else:
            row["status"] = "Live"

    product_totals = defaultdict(lambda: dict.fromkeys(ECONOMICS, 0))
    for row in data["fact_product_daily"]:
        totals = product_totals[row["date"], row["account_id"]]
        for name in ECONOMICS:
            totals[name] += row[name]
    for row in data["fact_account_daily"]:
        row.update(product_totals[row["date"], row["account_id"]])

    # Codes in the model link descriptive CSV labels to stable model keys.
    data["dim_risk_book"] = [
        {"book_id": "RB1", "book": "Client Offsets", "book_type": "Client"},
        {"book_id": "RB2", "book": "Systematic Hedge", "book_type": "Automated"},
        {"book_id": "RB3", "book": "Discretionary Hedge", "book_type": "Manual"},
    ]
    books = {row["book"]: row["book_id"] for row in data["dim_risk_book"]}
    for row in data["fact_risk_daily"]:
        row["book_id"] = books[row.pop("book")]

    periods = {label: (code, order) for code, label, order, *_ in PERIODS}
    metrics = {label: (code, order) for order, (code, label) in enumerate(METRICS, 1)}
    data["okr_period"] = []
    seen = set()
    for row in data["okr_target"]:
        period = row.pop("period")
        start, end = row.pop("period_start"), row.pop("period_end")
        row["period_id"], order = periods[period]
        row["metric"], row["sort"] = metrics[row["metric_label"]]
        if (period, start, end) not in seen:
            seen.add((period, start, end))
            data["okr_period"].append(dict(period_id=row["period_id"], period=period, sort=order,
                                           period_start=start, period_end=end))

    accounts = {row["account_id"]: row["client_id"] for row in data["dim_account"]}
    clients = {row["client_id"]: row["client"] for row in data["dim_client"]}
    ledger, _ = make_billing(data["dim_account"], data["fact_account_daily"],
                             [row["month"] for row in data["dim_month"]])
    audit_rows = {(row["month"], row["account_id"]): row for row in ledger}
    for row in data["fact_billing"]:
        if row.pop("client_name") != clients[accounts[row["account_id"]]]:
            raise ValueError("Billing customer name does not match its account")
        audit = audit_rows[row["month"], row["account_id"]]
        for name in ("eligible_days", "fee_owner", "prorated_floor_cents", "override_type"):
            row[name] = audit[name]
    return data


def database():
    db = sqlite3.connect(":memory:")
    sources = public_tables(ROOT / "data")
    for name, fields in SCHEMA.items():
        definitions = ", ".join(f"{field} {'INTEGER' if kind == 'int' else 'TEXT'}" for field, kind in fields.items())
        db.execute(f"CREATE TABLE {name} ({definitions})")
        rows = ([value.isoformat() if isinstance(value := row[field], date) else value for field in fields]
                for row in sources[name])
        db.executemany(f"INSERT INTO {name} VALUES ({','.join('?' for _ in fields)})", rows)
    return db

def active_clients(db, snapshot):
    return db.execute(f"""
        SELECT COUNT(DISTINCT a.client_id)
        FROM fact_account_daily e
        JOIN dim_account a ON e.account_id = a.account_id
        WHERE e.date = :snapshot AND e.equity_cents > 0 AND a.scope IN {SCOPE}
          AND EXISTS (
              SELECT 1 FROM fact_account_daily t
              WHERE t.account_id = a.account_id
                AND t.date BETWEEN date(:snapshot, '-27 days') AND :snapshot
                AND (t.volume > 0 OR t.deposit_cents > 0 OR t.withdrawal_cents > 0)
          )
    """, {"snapshot": snapshot}).fetchone()[0]


def oracle_metrics(db, first, last):
    pnl, volume, days = db.execute(f"""
        SELECT SUM(f.pnl_cents), SUM(f.volume), COUNT(DISTINCT CASE WHEN f.volume > 0 THEN f.date END)
        FROM fact_account_daily f JOIN dim_account a USING(account_id)
        WHERE f.date BETWEEN ? AND ? AND a.scope IN {SCOPE}
    """, (first, last)).fetchone()
    equity = db.execute(f"""
        SELECT SUM(f.equity_cents) FROM fact_account_daily f JOIN dim_account a USING(account_id)
        WHERE f.date = ? AND a.scope IN {SCOPE}
    """, (last,)).fetchone()[0]
    return pnl, volume, days, equity, active_clients(db, last)


class DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.db = database()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def row(self, sql, args=()):
        return self.db.execute(sql, args).fetchone()

    def assert_no_rows(self, sql):
        self.assertIsNone(self.row(sql))

    def test_seed_reproduces_every_committed_csv(self):
        expected = {f"{name}.csv" for name in PUBLIC_FILES}
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            write_public_csv(output, generate())
            self.assertEqual({file.name for file in output.glob("*.csv")}, expected)
            self.assertEqual({file.name for file in (ROOT / "data").glob("*.csv")}, expected)
            for file in expected:
                with self.subTest(file=file):
                    self.assertEqual((output / file).read_bytes(), (ROOT / "data" / file).read_bytes())

    def test_public_tables_preserve_the_v1_financial_facts(self):
        previous = {
            "fact_account_daily": "e18bc0545e488ad93c98d665ffd90d94fc99f94e",
            "fact_product_daily": "2a85c00609095ff0f1d0d961c33262c9fd087f2a",
            "fact_risk_daily": "687e72b9b8dab7d57501a07ec382e5f6da8126a0",
            "fact_billing": "8d6543a15c8a886b3dc27c67c60dcaea78527d56",
            "billing_override": "93bf928c79f14c6a9501e097ae640673c94bcdbd",
        }
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp)
            write_csv(output, public_tables(ROOT / "data"))
            for name, expected in previous.items():
                with self.subTest(table=name):
                    data = (output / f"{name}.csv").read_bytes()
                    self.assertEqual(hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest(), expected)

    def test_customer_example_reconciles_across_its_accounts(self):
        self.assertEqual(
            self.row("""
                SELECT COUNT(*), SUM(b.pnl_cents), SUM(b.billed_pnl_cents)
                FROM fact_billing b JOIN dim_account a USING(account_id)
                WHERE a.client_id = 'CL-015' AND b.month = '2026-05-01'
            """),
            (2, 43375, -1131),
        )

    def test_every_key_is_unique_and_nonnull(self):
        for table, fields in KEYS.items():
            with self.subTest(table=table):
                keys = ", ".join(fields)
                self.assert_no_rows(f"SELECT {keys} FROM {table} GROUP BY {keys} HAVING COUNT(*) > 1")
                self.assert_no_rows(f"SELECT 1 FROM {table} WHERE " + " OR ".join(f"{column} IS NULL" for column in fields))

    def test_only_explicitly_nullable_csv_fields_are_null(self):
        allowed = {"dim_account": {"archive_date"}, "okr_target": {"target"}}
        for table, fields in SCHEMA.items():
            with self.subTest(table=table):
                predicates = [f"{name} IS NULL" for name in fields if name not in allowed.get(table, set())]
                self.assert_no_rows(f"SELECT 1 FROM {table} WHERE " + " OR ".join(predicates))
        self.assert_no_rows("SELECT 1 FROM okr_target WHERE (metric = 'ONBOARD') != (target IS NULL)")

    def test_foreign_keys_have_no_orphans(self):
        links = {
            "dim_account": {"client_id": "dim_client"},
            "fact_account_daily": {"date": "dim_date", "account_id": "dim_account"},
            "fact_product_daily": {"date": "dim_date", "account_id": "dim_account", "product_id": "dim_product"},
            "fact_risk_daily": {"date": "dim_date", "book_id": "dim_risk_book"},
            "fact_billing": {"month": "dim_month", "account_id": "dim_account"},
            "billing_override": {"month": "dim_month", "account_id": "dim_account"},
            "okr_target": {"period_id": "okr_period"},
        }
        for child, relation in links.items():
            for key, parent in relation.items():
                with self.subTest(table=child, foreign_key=key):
                    self.assert_no_rows(f"SELECT 1 FROM {child} c LEFT JOIN {parent} p USING({key}) WHERE p.{key} IS NULL")

    def test_calendar_spine_is_complete(self):
        self.assertEqual(self.row("SELECT min(date), max(date), count(*) FROM dim_date"),
                         (str(START), str(END), (END - START).days + 1))
        self.assert_no_rows("SELECT 1 FROM dim_date WHERE month_label != substr(date, 1, 7)")
        self.assert_no_rows("SELECT 1 FROM dim_month WHERE strftime('%d', month) != '01'")
        self.assertEqual(self.row("SELECT COUNT(*) FROM dim_month"), self.row("SELECT COUNT(DISTINCT month_label) FROM dim_date"))

    def test_activity_and_snapshot_rows_follow_lifecycle_exactly(self):
        self.assert_no_rows("""
            SELECT 1 FROM dim_account a CROSS JOIN dim_date d
            LEFT JOIN fact_account_daily f ON f.account_id = a.account_id AND f.date = d.date
            WHERE (d.date >= a.live_date AND (a.archive_date IS NULL OR d.date < a.archive_date))
                   != (f.account_id IS NOT NULL)
        """)
        self.assert_no_rows(f"""
            SELECT 1 FROM dim_account
            WHERE status != CASE WHEN live_date > '{END}' THEN 'Scheduled'
                                 WHEN archive_date <= '{END}' THEN 'Archived' ELSE 'Live' END
        """)

    def test_product_matches_account_on_all_additive_fields(self):
        fields = ("volume", "commission_cents", "spread_cents", "cost_cents", "pnl_cents")
        totals = ", ".join(f"SUM({field}) AS {field}" for field in fields)
        differs = " OR ".join(f"a.{field} != COALESCE(p.{field}, 0)" for field in fields)
        self.assert_no_rows(f"""
            WITH product_sums AS (
                SELECT date, account_id, {totals} FROM fact_product_daily GROUP BY date, account_id
            )
            SELECT a.date, a.account_id FROM fact_account_daily a
            LEFT JOIN product_sums p USING(date, account_id) WHERE {differs}
            UNION ALL
            SELECT p.date, p.account_id FROM product_sums p
            LEFT JOIN fact_account_daily a USING(date, account_id) WHERE a.account_id IS NULL
        """)

    def test_pnl_identity_and_positive_costs(self):
        self.assert_no_rows("""
            SELECT 1 FROM fact_product_daily
            WHERE pnl_cents != commission_cents + spread_cents - cost_cents
               OR cost_cents < 0 OR volume <= 0 OR commission_cents < 0 OR spread_cents < 0
        """)
        self.assertIsNotNone(self.row("SELECT 1 FROM fact_product_daily WHERE pnl_cents < 0"))
        self.assertIsNotNone(self.row("SELECT 1 FROM fact_product_daily WHERE pnl_cents > 0"))

    def test_company_total_preserves_scope_and_drilldown(self):
        actual = self.row(f"""
            SELECT SUM(f.pnl_cents) FROM fact_account_daily f JOIN dim_account a USING(account_id)
            WHERE a.scope IN {SCOPE}
        """)
        via_product = self.row(f"""
            WITH subtotal AS (
                SELECT a.client_id, a.account_id, p.product_id, SUM(p.pnl_cents) subtotal
                FROM fact_product_daily p JOIN dim_account a USING(account_id)
                WHERE a.scope IN {SCOPE} GROUP BY a.client_id, a.account_id, p.product_id
            )
            SELECT SUM(subtotal) FROM subtotal
        """)
        all_brands = self.row("SELECT SUM(pnl_cents) FROM fact_account_daily")
        self.assertEqual(actual, via_product)
        self.assertNotEqual(actual, all_brands)

    def test_equity_is_reconciled_as_an_exact_day_snapshot(self):
        self.assert_no_rows("""
            WITH movements AS (
                SELECT *, SUM(deposit_cents - withdrawal_cents) OVER (
                    PARTITION BY account_id ORDER BY date ROWS UNBOUNDED PRECEDING
                ) expected
                FROM fact_account_daily
            )
            SELECT 1 FROM movements WHERE equity_cents != expected OR equity_cents < 0
        """)
        a = self.row("SELECT SUM(equity_cents) FROM fact_account_daily WHERE date = ?", (str(END),))[0]
        improper = self.row("SELECT SUM(equity_cents) FROM fact_account_daily WHERE date >= '2026-10-01'")[0]
        self.assertIsNotNone(a)
        self.assertGreater(improper, a)
        self.assertEqual(self.row("SELECT SUM(equity_cents) FROM fact_account_daily WHERE date = '2027-01-01'"), (None,))
        self.assertIsNotNone(self.row("SELECT 1 FROM fact_account_daily WHERE equity_cents = 0"))

    def test_active_clients_deduplicate_and_require_same_account(self):
        end = str(END)
        actual = active_clients(self.db, end)
        latest, trailing = [], {}
        for day, account, client, volume, equity, deposit, withdrawal in self.db.execute(f"""
            SELECT f.date, a.account_id, a.client_id, f.volume, f.equity_cents, f.deposit_cents, f.withdrawal_cents
            FROM fact_account_daily f JOIN dim_account a USING(account_id)
            WHERE f.date BETWEEN ? AND ? AND a.scope IN {SCOPE}
        """, (str(END - timedelta(days=27)), end)):
            trailing[account] = trailing.get(account, False) or bool(volume or deposit or withdrawal)
            if day == end:
                latest.append((account, client, equity))
        active = [(account, client) for account, client, equity in latest if equity > 0 and trailing[account]]
        self.assertEqual(actual, len({client for _, client in active}))
        self.assertLess(actual, len(active))
        self.assertGreater(len(latest), len(active))
        self.assertEqual(active_clients(self.db, "2024-12-01"), 0)
        self.assertGreater(active_clients(self.db, "2025-02-01"), 0)

    def test_billing_rows_are_the_eligible_account_months(self):
        self.assert_no_rows(f"""
            WITH expected AS (
                SELECT m.month, a.account_id,
                    CAST(julianday(min(coalesce(a.archive_date, date(m.month, '+1 month')), date(m.month, '+1 month')))
                        - julianday(max(a.live_date, m.month)) AS INTEGER) AS days,
                    ROW_NUMBER() OVER (PARTITION BY a.client_id, m.month ORDER BY a.live_date, a.account_id) AS owner_rank
                FROM dim_month m CROSS JOIN dim_account a
                WHERE a.scope IN {SCOPE} AND a.live_date < date(m.month, '+1 month')
                    AND (a.archive_date IS NULL OR a.archive_date > m.month)
            )
            SELECT 1 FROM expected e LEFT JOIN fact_billing b USING(month, account_id)
                WHERE b.account_id IS NULL OR e.days != b.eligible_days OR (e.owner_rank = 1) != b.fee_owner
            UNION ALL
            SELECT 1 FROM fact_billing b LEFT JOIN expected e USING(month, account_id) WHERE e.account_id IS NULL
        """)
        self.assertIsNotNone(self.row("SELECT 1 FROM fact_billing WHERE fee_owner = 0"))

    def test_billing_components_tiers_overrides_and_totals(self):
        self.assert_no_rows("""
            WITH daily AS (
                SELECT substr(date, 1, 7) || '-01' AS month, account_id, SUM(volume) AS v,
                       SUM(commission_cents) AS c, SUM(pnl_cents) AS p
                FROM fact_account_daily GROUP BY 1, 2
            ), billing_check AS (
                SELECT b.*, COALESCE(d.v, 0) AS expected_volume, COALESCE(d.c, 0) AS expected_commission,
                    COALESCE(d.p, 0) AS expected_pnl, COALESCE(o.override_type, 'Standard') AS expected_type,
                    CASE WHEN b.fee_owner = 1 THEN
                        ROUND(COALESCE(o.override_floor_cents, CASE WHEN a.tier = 'Prime' THEN 780000 ELSE 425000 END)
                              * 1.0 * b.eligible_days / CAST(strftime('%d', b.month, '+1 month', '-1 day') AS INTEGER))
                        ELSE 0 END AS expected_floor,
                    CASE WHEN a.tier = 'Prime' AND a.brand = 'NovaTech_Global' THEN
                        ROUND(max(min(b.volume, 75000000) - 25000000, 0) * 0.0004
                            + max(b.volume - 75000000, 0) * 0.0008)
                        ELSE 0 END AS expected_rebate,
                    CASE WHEN a.service_model = 'Managed' THEN ROUND(b.volume * 0.000175)
                        ELSE 0 END AS expected_credit
                FROM fact_billing b JOIN dim_account a USING(account_id)
                LEFT JOIN daily d USING(month, account_id) LEFT JOIN billing_override o USING(month, account_id)
            )
            SELECT 1 FROM billing_check
            WHERE volume != expected_volume OR commission_cents != expected_commission OR pnl_cents != expected_pnl
                OR override_type != expected_type OR prorated_floor_cents != expected_floor
                OR minimum_fee_cents != max(expected_floor - commission_cents, 0)
                OR volume_rebate_cents != expected_rebate OR partner_credit_cents != expected_credit
                OR billed_pnl_cents != pnl_cents + minimum_fee_cents - volume_rebate_cents - partner_credit_cents
        """)
        self.assert_no_rows("""
            SELECT 1 FROM billing_override o LEFT JOIN fact_billing b USING(month, account_id)
            WHERE b.account_id IS NULL OR b.fee_owner != 1
               OR o.override_type NOT IN ('Waived', 'Custom Floor')
               OR (o.override_type = 'Waived' AND o.override_floor_cents != 0)
               OR (o.override_type = 'Custom Floor' AND o.override_floor_cents <= 0)
        """)
        self.assertEqual(self.row("SELECT COUNT(DISTINCT override_type) FROM billing_override"), (2,))
        self.assertIsNotNone(self.row("SELECT 1 FROM fact_billing WHERE volume_rebate_cents > 0"))
        self.assertIsNotNone(self.row("SELECT 1 FROM fact_billing WHERE minimum_fee_cents > 0"))
        sum_components = self.row("""
            SELECT SUM(pnl_cents) + SUM(minimum_fee_cents) - SUM(volume_rebate_cents) - SUM(partner_credit_cents)
            FROM fact_billing WHERE strftime('%Y', month) = '2026'
        """)
        summed_invoice = self.row("SELECT SUM(billed_pnl_cents) FROM fact_billing WHERE strftime('%Y', month) = '2026'")
        self.assertEqual(sum_components, summed_invoice)

    def test_empty_period_and_zero_volume_are_distinct(self):
        self.assertEqual(self.row("SELECT SUM(volume), SUM(pnl_cents) FROM fact_account_daily WHERE date = '2027-01-01'"),
                         (None, None))
        self.assertEqual(self.row("SELECT SUM(volume), SUM(pnl_cents) FROM fact_account_daily WHERE date = '2026-10-31'"),
                         (0, 0))
        self.assertEqual(self.row("SELECT SUM(volume), SUM(pnl_cents) FROM fact_product_daily WHERE date = '2026-10-31'"),
                         (None, None))
        self.assertEqual(self.row("SELECT SUM(billed_pnl_cents) FROM fact_billing WHERE month = '2024-01-01'"), (None,))

    def test_okr_periods_dates_and_target_coverage(self):
        periods = list(self.db.execute("SELECT period_id, period_start, period_end FROM okr_period ORDER BY sort"))
        self.assertEqual([key for key, _, _ in periods], ["6M", "12M", "18M"])
        self.assertEqual(periods[-1][2], str(END))
        for key, start, end in periods:
            with self.subTest(period=key):
                self.assertEqual(start, "2025-05-01")
                self.assertLessEqual(date.fromisoformat(end), END)
                self.assertEqual(self.row("SELECT COUNT(*), COUNT(target) FROM okr_target WHERE period_id = ?", (key,)), (6, 5))
                _, volume, trading_days, _, clients = oracle_metrics(self.db, start, end)
                self.assertGreater(volume, 0)
                self.assertGreater(clients, 0)
                self.assertLess(trading_days, (date.fromisoformat(end) - date.fromisoformat(start)).days + 1)


if __name__ == "__main__":
    unittest.main()
