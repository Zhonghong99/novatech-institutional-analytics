# Data dictionary

The [data guide](../data/README.md) explains which file to open for each question. The **row** column below tells you what each record describes. Amounts ending in `_usd` are dollars. The model converts priced amounts to integer cents for reconciliation.

| File | Meaning of one row | Unique key |
| --- | --- | --- |
| `customers.csv` | One customer | `customer_id` |
| `accounts.csv` | One account | `account_id` |
| `products.csv` | One product | `product_id` |
| `account_balances_by_day.csv` | One open account on one day | `date` and `account_id` |
| `product_trading_by_day.csv` | One product traded on one account on one day | `date`, `account_id`, `product_id` |
| `monthly_billing.csv` | One eligible account for one month | `billing_month` and `account_id` |
| `billing_exceptions.csv` | One fee threshold exception for an account and month | `billing_month` and `account_id` |
| `risk_book_by_day.csv` | One risk activity on one day | `date` and `risk_activity` |
| `performance_targets.csv` | One goal for one target period | `target_period` and `what_we_measure` |

## Customers, accounts and products

| File | Field | Meaning |
| --- | --- | --- |
| `customers` | `customer_id` | Stable code used to find the same customer in other tables |
| `customers` | `customer_name` | Display name, such as Customer 15 |
| `customers` | `customer_type` | What kind of financial business the customer operates |
| `customers` | `country_code` | Two-letter country code for the customer's home office |
| `customers` | `customer_since` | When the company started working with the customer |
| `accounts` | `account_id` | Stable code used to find this account in the billing, trading and balance files |
| `accounts` | `account_name` | Display name of the account |
| `accounts` | `customer_id` | The customer who owns this account |
| `accounts` | `business_unit` | The NovaTech entity or partner through which the account operates |
| `accounts` | `pricing_plan` | Which fictional contract applies. See [pricing rules](business-rules.md#scope-and-operating-profitability). |
| `accounts` | `service_option` | Managed service or self-service |
| `accounts` | `support_team` | Which operations team looks after this account |
| `accounts` | `opening_date` | First day the account was open |
| `accounts` | `closing_date` | First day the account was closed. Blank if no closing date is recorded. |
| `products` | `product_id` | Stable code used to look up a traded product |
| `products` | `product_name` | Name of the product |
| `products` | `product_category` | A broader group, such as FX or Commodity |

## Daily balances, trading and risk

| File | Field | Meaning |
| --- | --- | --- |
| All three daily files | `date` | Calendar day the row describes |
| Balances and trading | `account_id` | Account to which the balance or the trade belongs |
| `account_balances_by_day` | `closing_balance_usd` | Amount left in the account at the end of that day. Use the last date's balance for a month-end total. |
| `account_balances_by_day` | `deposits_usd` | Money added that day |
| `account_balances_by_day` | `withdrawals_usd` | Money removed that day, shown as a positive number |
| `product_trading_by_day` | `product_id` | Product the account traded |
| Trading and risk | `trading_amount_usd` | Total face value of trading on that day |
| `product_trading_by_day` | `commission_earned_usd` | Commission NovaTech earned from that trading |
| `product_trading_by_day` | `price_difference_earned_usd` | Simulated amount NovaTech earned from the trading price difference |
| `product_trading_by_day` | `service_cost_usd` | Simulated service cost NovaTech incurred |
| `product_trading_by_day` | `operating_profit_usd` | Commission plus the amount earned from the price difference, less service costs |
| `risk_book_by_day` | `risk_activity` | The category of separate company risk operations |
| `risk_book_by_day` | `profit_or_loss_usd` | Earnings or losses from that risk activity that day |
| `risk_book_by_day` | `positions_still_open_usd` | Face value of positions left open at the end of the day |

## Monthly billing and exceptions

| Field | Meaning |
| --- | --- |
| `billing_month` | The month billed, stored as its first date |
| `account_id` | The account the bill or exception belongs to |
| `customer_name` | The customer who owns that account |
| `profit_before_adjustments_usd` | Operating profit from that account for the month |
| `extra_fee_charged_usd` | Extra fee charged when commission falls short of the amount agreed for that month |
| `trading_rebate_usd` | Money returned to qualifying high-volume accounts |
| `partner_credit_usd` | Credit against the monthly bill for eligible Managed accounts |
| `profit_after_adjustments_usd` | Operating profit plus the extra fee, minus the rebate and the credit |
| `trading_amount_usd` | Total face value of the account's trading for the month |
| `commission_earned_usd` | All commission earned from the account that month |
| `exception_type` | Whether the usual threshold was waived or replaced. This appears in the exceptions file. |
| `replacement_fee_threshold_usd` | The replacement full-month threshold. Waived thresholds are $0. |

### Billing audit fields

The detailed billing export records the number of days an account qualified (`eligible_days`), which account handled the one minimum fee for the customer that month (`fee_owner`), and the fee threshold after adjusting for open days (`prorated_floor_cents`). The [original audit data dictionary](audit-data-dictionary.md) lists these fields and the export command. The [business rules](business-rules.md#billing) show the calculation.

## Performance targets

| Field | Meaning |
| --- | --- |
| `target_period` | Target window label, such as 6 Months |
| `start_date` | First day counted towards that target |
| `end_date` | Last day counted towards that target |
| `what_we_measure` | What is being measured |
| `target_value` | Goal in that metric's usual unit. Blank means the result is tracked without a goal. |

Power BI rebuilds the daily and monthly calendars, account reporting group and status, and the account-level trading subtotals. See [architecture](architecture.md) for the import and relationship details.
