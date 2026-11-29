# Architecture

```mermaid
flowchart TD
    Gen["Seeded Python generator"] --> CSV["Nine synthetic CSVs"]
    CSV --> QA["SQLite and fixture tests"]
    CSV --> M["Typed Power Query imports"]
    M --> T["Shared TMDL semantic model"]
    T --> Main["Main report · five pages"]
    T --> Ops["Backend report · three pages"]
```

## Model

All 13 relationships are active, many-to-one from fact or child to the dimension or parent, with single-direction filtering from the one side. The table below uses the filtering direction.

| Parent | Filters | Key |
| --- | --- | --- |
| Client | Account | `client_id` |
| Account | Account Daily, Product Daily, Billing, Billing Override | `account_id` |
| Date | Account Daily, Product Daily, Risk Daily | `date` |
| Product | Product Daily | `product_id` |
| Risk Book | Risk Daily | `book_id` |
| Billing Month | Billing, Billing Override | `month` |
| OKR Period | OKR Target | `period_id` |

Date is a contiguous daily dimension with a designated date key. Billing Month is a separate conformed calendar at month grain. This keeps a daily date range from partially cutting an invoice. The OKR period is disconnected from operational dates. Each OKR actual applies the selected start and end dates in DAX, then evaluates core measures. The Measures table centralizes reusable DAX definitions.

The nine public CSVs use descriptive headings and display money in USD. Power Query maps those headings to the existing model fields, converts money to integer cents, generates the calendar tables and groups product trading by account and day. Monthly fee audit calculations are available in the generator's separate audit export. The builder embeds gzip/base64 copies of the public CSVs. The same queries load a local `DataFolder` containing the nine files.

## Technical challenges

**Grain and double counting.** Product events supply all additive account economics. During generation they are rolled up once by date and account. The account snapshot adds equity and cash flows separately. Tests use SQLite to roll up the product fact independently, identify orphan aggregates and compare all five additive columns. The shared dimensions allow the Client → Account filters to reach both facts without a fact-to-fact relationship.

**Stock vs. flow.** Volume, commissions and PnL add across time. EOD equity adds across accounts on exactly one date. The calendar contains every day through cutoff, and the source contains a balance snapshot on every open day. An account that is absent on that date returns a blank amount. A genuine zero balance remains zero.

**A recurring charge across brands.** Selecting a single owner account for each client-month prevents accidental double billing. The invoice generator resolves overlapping account dates first, applies month-specific overrides, prorates the fee floor and calculates each credit in integer cents. The resulting fact is additive across requested account-month rows and stays auditable.

**Point-in-time activity.** The activity window ends on the selected date. An account must have both a valid snapshot and a trailing activity event to qualify. Counting at client grain avoids double counting a relationship with multiple qualifying accounts.

**Shared definitions, separate workflows.** Both PBIR reports use a relative `byPath` reference. Desktop opens each against the same model definition on disk. Each Desktop instance may load its own local cache. Managing a single hosted semantic model is outside this repository’s scope.
