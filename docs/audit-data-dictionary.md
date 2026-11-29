# Original audit data dictionary

Export this layout with `python src/generate_data.py --audit-out path/to/audit`. This reference describes the detailed audit tables that back the calculations. See the [public data guide](../data/README.md) for the nine reader-facing files.

Audit CSVs use UTF-8, ISO 8601 dates and whole-number money storage in USD cents. Empty cells represent null. Keys shown together form a composite primary key.

| CSV | Semantic table | Grain | Primary key |
| --- | --- | --- | --- |
| `dim_date.csv` | Date | One row per calendar date | `date` |
| `dim_month.csv` | Billing Month | One row per calendar month | `month` |
| `dim_client.csv` | Client | One row per institution | `client_id` |
| `dim_account.csv` | Account | One row per account | `account_id` |
| `dim_product.csv` | Product | One row per product | `product_id` |
| `dim_risk_book.csv` | Risk Book | One row per risk book | `book_id` |
| `fact_product_daily.csv` | Product Daily | One row per date, account and traded product | `date`, `account_id`, `product_id` |
| `fact_account_daily.csv` | Account Daily | One row per open account and calendar date | `date`, `account_id` |
| `fact_risk_daily.csv` | Risk Daily | One row per date and simulated risk book | `date`, `book_id` |
| `billing_override.csv` | Billing Override | One row per recorded owner-account and month exception | `month`, `account_id` |
| `fact_billing.csv` | Billing | One row per eligible account and billable month | `month`, `account_id` |
| `okr_period.csv` | OKR Period | One row per named horizon | `period_id` |
| `okr_target.csv` | OKR Target | One row per OKR period and metric | `period_id`, `metric` |

## `dim_date.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `date` | Date | No | Calendar date |
| `year` | 64-bit integer | No | Calendar year |
| `month_label` | Text | No | Sortable YYYY-MM display label |
| `month_sort` | 64-bit integer | No | Chronological sort key in YYYYMM form |

## `dim_month.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `month` | Date | No | First calendar day of the billing month |
| `year` | 64-bit integer | No | Calendar year |
| `month_label` | Text | No | Sortable YYYY-MM display label |
| `month_sort` | 64-bit integer | No | Chronological sort key in YYYYMM form |

## `dim_client.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `client_id` | Text | No | Synthetic stable institution key |
| `client` | Text | No | Display name of the fictional institution |
| `client_type` | Text | No | Synthetic institutional segment |
| `country` | Text | No | Illustrative country code |
| `onboard_date` | Date | No | Date the institution first enters the portfolio |

## `dim_account.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `account_id` | Text | No | Synthetic stable account key |
| `account` | Text | No | Unique account display name |
| `client_id` | Text | No | Synthetic stable institution key. Foreign key to `dim_client.client_id` |
| `brand` | Text | No | Fictional operating entity |
| `tier` | Text | No | Prime, Core or Refer contract tier |
| `scope` | Text | No | Prime, Core, Refer or SkyLink reporting classification |
| `service_model` | Text | No | Managed or Self-Service |
| `owner` | Text | No | Fictional operations pod |
| `live_date` | Date | No | First open date, inclusive |
| `archive_date` | Date | Yes | First closed date, exclusive. Empty for accounts without an archive event |
| `status` | Text | No | Status at the data cutoff |

## `dim_product.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `product_id` | Text | No | Synthetic stable product key |
| `product` | Text | No | Fictional product label |
| `product_type` | Text | No | Product grouping |

## `dim_risk_book.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `book_id` | Text | No | Synthetic stable risk-book key |
| `book` | Text | No | Fictional risk-book label |
| `book_type` | Text | No | Client, Automated or Manual risk activity |

## `fact_product_daily.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `date` | Date | No | Calendar date. Foreign key to `dim_date.date` |
| `account_id` | Text | No | Synthetic stable account key. Foreign key to `dim_account.account_id` |
| `product_id` | Text | No | Synthetic stable product key. Foreign key to `dim_product.product_id` |
| `volume` | 64-bit integer | No | Traded notional in whole USD |
| `commission_cents` | 64-bit integer | No | Commission in USD cents |
| `spread_cents` | 64-bit integer | No | Spread contribution in USD cents |
| `cost_cents` | 64-bit integer | No | Servicing costs in USD cents |
| `pnl_cents` | 64-bit integer | No | Operating contribution in USD cents, or standalone risk PnL on Risk Daily |

## `fact_account_daily.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `date` | Date | No | Calendar date. Foreign key to `dim_date.date` |
| `account_id` | Text | No | Synthetic stable account key. Foreign key to `dim_account.account_id` |
| `volume` | 64-bit integer | No | Traded notional in whole USD |
| `commission_cents` | 64-bit integer | No | Commission in USD cents |
| `spread_cents` | 64-bit integer | No | Spread contribution in USD cents |
| `cost_cents` | 64-bit integer | No | Servicing costs in USD cents |
| `pnl_cents` | 64-bit integer | No | Operating contribution in USD cents, or standalone risk PnL on Risk Daily |
| `equity_cents` | 64-bit integer | No | End-of-day closing equity in USD cents |
| `deposit_cents` | 64-bit integer | No | Gross cash in during the day in USD cents |
| `withdrawal_cents` | 64-bit integer | No | Gross cash out during the day in USD cents |

## `fact_risk_daily.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `date` | Date | No | Calendar date. Foreign key to `dim_date.date` |
| `book_id` | Text | No | Synthetic stable risk-book key. Foreign key to `dim_risk_book.book_id` |
| `volume` | 64-bit integer | No | Traded notional in whole USD |
| `pnl_cents` | 64-bit integer | No | Operating contribution in USD cents, or standalone risk PnL on Risk Daily |
| `eod_open_notional` | 64-bit integer | No | End-of-day open risk-book notional in whole USD |

## `billing_override.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `month` | Date | No | First calendar day of the billing month. Foreign key to `dim_month.month` |
| `account_id` | Text | No | Synthetic stable account key. Foreign key to `dim_account.account_id` |
| `override_type` | Text | No | Waived or Custom Floor on the override table. Standard is also possible on the billing fact |
| `override_floor_cents` | 64-bit integer | No | Override amount before proration in USD cents. Waivers use zero |

## `fact_billing.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `month` | Date | No | First calendar day of the billing month. Foreign key to `dim_month.month` |
| `account_id` | Text | No | Synthetic stable account key. Foreign key to `dim_account.account_id` |
| `eligible_days` | 64-bit integer | No | Count of account-open calendar days in the billing month |
| `fee_owner` | 64-bit integer | No | One for the client-month floor owner and zero for other eligible accounts |
| `volume` | 64-bit integer | No | Traded notional in whole USD |
| `commission_cents` | 64-bit integer | No | Commission in USD cents |
| `pnl_cents` | 64-bit integer | No | Operating contribution in USD cents, or standalone risk PnL on Risk Daily |
| `prorated_floor_cents` | 64-bit integer | No | Prorated floor in USD cents, after an override and ownership rules |
| `minimum_fee_cents` | 64-bit integer | No | Positive fee shortfall in USD cents |
| `volume_rebate_cents` | 64-bit integer | No | Marginal volume rebate in USD cents |
| `partner_credit_cents` | 64-bit integer | No | Synthetic partner credit in USD cents |
| `billed_pnl_cents` | 64-bit integer | No | Operating contribution plus minimum fee less credits, in USD cents |
| `override_type` | Text | No | Waived or Custom Floor on the override table. Standard is also possible on the billing fact |

## `okr_period.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `period_id` | Text | No | Synthetic 6M, 12M or 18M period key |
| `period` | Text | No | Horizon display label |
| `sort` | 64-bit integer | No | Display sort order |
| `period_start` | Date | No | First included calendar date for period actuals |
| `period_end` | Date | No | Last included date for period actuals |

## `okr_target.csv`

| Field | Type | Nullable | Definition |
| --- | --- | --- | --- |
| `period_id` | Text | No | Synthetic 6M, 12M or 18M period key. Foreign key to `okr_period.period_id` |
| `metric` | Text | No | Stable key result identifier |
| `metric_label` | Text | No | Display name of key result |
| `target` | 64-bit integer | Yes | Target in metric-native units. Empty for the informational onboarding KPI |
| `sort` | 64-bit integer | No | Display sort order |
