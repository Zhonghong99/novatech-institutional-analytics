# Which customers actually make us money?

NovaTech is a fictional company that sells trading software to other businesses. Its team had to run separate SQL queries to find out which customers made money for the company. This Power BI project puts those answers in one place.

**[Open the interactive dashboard](https://zhonghong99.github.io/novatech-institutional-analytics/)** · Choose a date range, follow the company’s profit trend, expand a customer to see its accounts, and open the products behind each account.

## See what happened to Customer 15

In May 2026, Customer 15 had two accounts. Together they earned **$433.75** before the monthly bill was adjusted. NovaTech then applied **$445.06** in credits. The customer ended the month at a **$11.31 loss**.

| Before adjustments | Monthly credits | After adjustments |
| ---: | ---: | ---: |
| $433.75 | −$445.06 | **−$11.31** |

**Try it in the [interactive demo](https://zhonghong99.github.io/novatech-institutional-analytics/?view=overview&customer=CL-015&matrix=month&start=2026-05-01&end=2026-05-31).** In the May 2026 row, choose **View billing** to see Customer 15’s operating profit, fees, rebates, partner credits, and final profit for the full month.

**Try it in Excel.** Open [monthly_billing.csv](data/monthly_billing.csv) and filter `billing_month` to May 2026 (stored as `2026-05-01`) and `customer_name` to `Customer 15`. You'll find two rows, one per account. Add the amounts in `profit_before_adjustments_usd` and then in `profit_after_adjustments_usd` to see what changed. A minus sign means the company lost money.

## What you can do in Power BI

| Your question | Where to look |
| --- | --- |
| Which customers earn the most for the company? | **Client Performance** shows company totals and lets you open a customer to see its accounts. |
| Which products helped or hurt profits? | **Product Detail** shows how much each product traded and earned. |
| Did the company meet its goals? | **OKR Tracking** compares actual results with targets. |
| What happened after monthly charges and credits? | **Monthly Billing** shows the amounts before and after adjustments. |
| Which accounts have opened or closed? | **Client Lifecycle** shows opening dates, closing dates and status. |

There is also a [Backend Report](powerbi/NovaTech%20Backend.pbip) for the operations team. Both reports use the same underlying Power BI model.

## Open the report on Windows

1. [Download the repository](https://github.com/Zhonghong99/novatech-institutional-analytics/archive/refs/heads/main.zip) and extract the ZIP.
2. Open `powerbi/NovaTech.pbip` in Power BI Desktop. Keep the ZIP's report and model folders together.
3. Choose **Home → Refresh**. The sample data is included. If your Desktop version lists Power BI Projects or enhanced report format under **Options → Preview features**, enable them and restart.

The revised import queries still need a Power BI Desktop run. The [Windows checklist](docs/desktop-verification.md) lists the expected results, including the Customer 15 example.

## What goes into the numbers

- **Operating profit** is the money NovaTech earns from trades minus what it costs to service them. The report labels the company-wide version **Net Company PnL**.
- **Profit after adjustments** starts with operating profit, adds any extra fee and subtracts rebates and credits.
- **Closing balance** is the money in an account at the end of a day. The report calls it **EOD Equity**.
- **Prime** and **Core** are two fictional pricing plans. Their main difference is how much monthly commission a customer commits to. The [rules](docs/business-rules.md) explain the amounts and when they apply.

All customers, transactions, balances and pricing rules in this project are fictional. See [data provenance and release review](docs/release-review.md).

## For a closer look

| Want to see | Open |
| --- | --- |
| What the nine CSVs contain and which one to open first | [Data guide](data/README.md) |
| Every field and how the tables fit together | [Data dictionary](docs/data-dictionary.md) |
| How one account is picked for the minimum fee and how credits are calculated | [Business rules](docs/business-rules.md) and [billing field guide](docs/data-dictionary.md#billing-audit-fields) |
| The Power BI model and why balances and product trades are stored at different levels | [Architecture](docs/architecture.md) and [metric dictionary](docs/metric-dictionary.md) |
| Why the project was built and who it is for | [Project brief](docs/project-brief.md) |

From the repository root, with Python 3.11 or newer:

```sh
python src/generate_data.py
python src/build_powerbi.py
python -m unittest discover -s tests -v
```

Use `python src/generate_data.py --audit-out path/to/audit` to export the original detailed audit layout separately. For a custom synthetic seed, use `--seed 42 --out path/to/data` and pass that directory to `build_powerbi.py --data path/to/data --out path/to/powerbi`. The default regression tests compare the committed seed with the original financial facts. The Power Query `DataFolder` parameter also accepts a folder containing the nine files in the new format.

## Run the web dashboard locally

With Node.js 20 or later, run `npm run dev` and open the address printed in the terminal. The browser app uses HTML, CSS, and JavaScript. Its sample data is already included. Run `npm run build:demo` to regenerate it from the CSVs and `npm run test:demo` to check the totals. GitHub Pages serves the same files from `docs/`.

The Overview and Products pages work with custom date ranges. The customer table expands into accounts and can also group results by month. Monthly billing uses complete calendar months in USD. The Accounts view lists the full account register. Company targets use their own date ranges.
