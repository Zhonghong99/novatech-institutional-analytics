# Windows Power BI Desktop acceptance

## Open both reports

1. Keep the `powerbi/` directory intact after cloning or extracting the source.
2. Open `powerbi/NovaTech.pbip`. Use the current Windows Power BI Desktop build. Enable report project and enhanced report preview features if your build lists them, then restart.
3. Choose **Home → Refresh**. The Power Query `DataFolder` parameter should be empty to use the embedded copy of the checked-in CSVs.
4. Open `powerbi/NovaTech Backend.pbip` and refresh as needed. Confirm it shows only Client Performance, Product Detail and OKR Tracking. Both `definition.pbir` files should resolve to `NovaTech.SemanticModel` through a relative path.
5. In Model view, inspect Date, Account, Product and Billing Month relationships. Confirm the Date column is the designated date key. Inspect any Power Query conversion error before evaluating the reports.

## Independent output benchmarks

These values were calculated from the committed CSVs using SQLite. They are the expected DAX results for the default seed.

| Context | Metric | Expected |
| --- | --- | ---: |
| Full company scope, 1 Jan 2025–31 Oct 2026 | Account Net Company PnL | $1,862,319.95 |
| Same full period and scope | Product Net Company PnL | $1,862,319.95 |
| Same full period and scope | Volume | $99,018,055,000 |
| Snapshot on 31 Oct 2026, company scope | EOD Equity | $346,873,160.24 |
| Snapshot on 31 Oct 2026, company scope | Active Clients | 14 |
| 1–31 Oct 2026, company scope | Net Company PnL | $113,220.51 |
| Billing Year 2026, all months | Billing Operating PnL | $986,158.31 |
| Billing Year 2026, all months | Minimum Fee | $32,709.85 |
| Billing Year 2026, all months | Volume Rebate | $113,037.19 |
| Billing Year 2026, all months | Partner Credit | $58,627.92 |
| Billing Year 2026, all months | Billed Client PnL | $847,203.05 |
| 18 Months OKR | Net Company PnL actual | $1,597,439.02 |
| 18 Months OKR | Active Clients actual | 14 |

In Desktop’s DAX query view, run [desktop-benchmarks.dax](desktop-benchmarks.dax). The query returns the same values at full precision. It includes a parity delta that should be zero and the October 31 equity snapshot.

## Exercise the report

- **Client Performance.** Expand an institution into its accounts. Check that the subtotal and the cumulative PnL respect the date range. Restrict the date range to October 2026 and compare against the benchmark.
- **Product Detail.** Expand to a product and apply a Product Type filter. With product filters cleared, compare the PnL total to Client Performance for the same dates, company scope and account filters.
- **Monthly Billing.** Under 2026, clear the month filter and compare the five billing figures above. Select May 2026 and Customer 15 in the matrix. Confirm the two accounts total $433.75 before adjustments and −$11.31 afterwards. Select September 2026 and inspect the custom floor. Select May 2025 under Billing Year 2025 and inspect the waiver. Clear the year selection, where the billing measures should return blank.
- **OKR Tracking.** Switch among 6, 12 and 18 Months. Check numeric targets, three score widgets and SVG rendering. The onboarding row should show an actual and blank progress, grade and status.
- **Client Lifecycle.** Compare Live and Archived, then clear Account Status to show both. The two lifecycle cards count accounts. The onboarding line counts institutions. Use All Brands to include partners.
- **Backend.** Change Operations Owner on Client Performance and Product Detail. Check the risk-book breakdown on OKR Tracking.
- **Bookmarks and visual layout.** In the Bookmarks pane, switch All Brands → NovaTech Scope → All Brands. Check that the report stays on the active page and the scope options change. If bookmark state is not retained in your Desktop build, use the editable report-level Reporting Scope filter. Verify tooltips, expand controls, custom theme and SVG backgrounds on both reports.

The simplified CSV release was reconciled against the previous release, and its embedded CSVs were checked against the published files. A Windows Desktop run of the revised Power Query import, refresh, DAX and report interaction is still pending.
