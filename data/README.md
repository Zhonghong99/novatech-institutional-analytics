# Read the data in Excel

Start with [monthly_billing.csv](monthly_billing.csv). Its first columns tell you **when**, **which account and customer**, and **how much the company made before the monthly bill was adjusted**. The following columns show the fees and credits and the final profit. A minus sign means a loss.

For May 2026, find `Customer 15`. The two rows add up to **$433.75 before adjustments** and **−$11.31 after adjustments**. Each row is one account for one month. Sum the two rows to see the customer's total.

| File | What's in one row | Why open it |
| --- | --- | --- |
| [monthly_billing.csv](monthly_billing.csv) | One account in one month | See how charges and credits changed what the company earned. |
| [customers.csv](customers.csv) | One customer | See a customer's name, home country and when the relationship started. |
| [accounts.csv](accounts.csv) | One account | See who the account belongs to, its pricing plan and when it opened or closed. |
| [account_balances_by_day.csv](account_balances_by_day.csv) | One open account on one day | See the closing balance, deposits and withdrawals. |
| [product_trading_by_day.csv](product_trading_by_day.csv) | One product traded by one account on one day | See transaction size, earnings, costs and profit by product. |
| [products.csv](products.csv) | One product | Look up a product's name and category. |
| [billing_exceptions.csv](billing_exceptions.csv) | One change to an account's monthly fee threshold | See cases where a fee rule was waived or replaced for a particular month. |
| [risk_book_by_day.csv](risk_book_by_day.csv) | One type of risk activity on one day | See the company's separately tracked risk activity and how much remained open at close. |
| [performance_targets.csv](performance_targets.csv) | One goal for one period | See what the company aimed to reach over 6, 12 or 18 months. |

All amounts ending in `_usd` are already in dollars. For example, `433.75` means $433.75. A blank closing date means the account has no recorded closing date. A month is stored as its first day, so `2026-05-01` is the label for the whole of May.

See the [complete field guide](../docs/data-dictionary.md) for individual columns and the original audit layout.
