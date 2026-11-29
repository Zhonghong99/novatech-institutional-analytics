# Project brief

## Decision problem

NovaTech Solutions provides trading infrastructure to institutional clients. Leadership wants to see the company’s operating profit contribution and identify which clients, accounts and products drove it. Earlier reporting required repeated SQL queries. Follow-up questions about activity, balances, product mix or billing required stitching together figures at different grains.

## Audience and use

| Audience | Decision or review |
| --- | --- |
| Company leadership | Find the largest contributors, compare trends and check progress against targets |
| Institutional coverage | Identify dormant relationships and inspect live or archived accounts |
| Finance operations | Explain the bridge from daily operating PnL to monthly billed PnL and review exceptions |
| Operations | Inspect account ownership, service models, product mix and independent risk-book results |
| Hiring teams and freelance clients | Review the semantic model, reconciliation process, report UX and reproducibility |

## Reading the portfolio for the first time

A reader from any profession should be able to explain the business problem, read the Customer 15 example, and open one CSV in Excel without studying the model first. Public file and field names use ordinary words for money earned, money paid out, account balances and monthly adjustments. The technical documentation supports readers who want to reproduce the result.

## Success criteria

Review an institution from company totals down to account and product. Keep the company scope fixed in the primary KPI, even when exploring other brands. Explain billed PnL from its components and produce repeatable reconciliation results from a fresh clone. The main and operations reports should resolve to the same semantic-model source folder.

## V1.0 scope

The public portfolio is a frozen synthetic historical sample from January 2025 through October 2026. Its core deliverables are Python, CSV, TMDL, DAX, PBIP/PBIR and written documentation. The native page tabs navigate within each report. The NovaTech Scope and All Brands report bookmarks change the shared report-scope filter. The two PBIP entry points can be opened independently.
