# Fictional business rules

All amounts are in USD. Money is stored as integer cents. Unrounded fields such as notional volume are whole USD. Billing calculations round nonnegative fractional cents half up at the account-month level.

## Scope and operating profitability

NovaTech’s reportable scope is Prime and Core in `NovaTech_Global` and `NovaTech_APAC`. SkyLink is classified separately and Refer is excluded from the company KPI. Report-level bookmarks allow comparison of operational measures across these four reporting scopes.

For each product-account-day, **operating PnL = commission + spread contribution − servicing cost**. The synthetic generator creates commissions, spread contribution and cost from notional and invented basis-rate draws. **Net Company PnL** sums that operating result for company-scope accounts. It excludes separately tracked risk-book results and monthly billing adjustments. The product equivalent applies the same definition at product grain. All Brands exposes operational totals for partner and referral accounts through Operational PnL.

Daily notional is the sum of synthetic product activity. **Average Daily Volume** divides company volume by days with positive company volume in the current evaluation context. **DPM** is USD PnL per million USD of notional. Managed DPM uses the company-scope Managed PnL and Managed volume. Risk Book DPM uses the separate risk fact.

## Snapshot and lifecycle

An account is open from its live date inclusive until its archive date exclusive. A blank archive date leaves the account open. Account Status is frozen at the sample cutoff, 31 October 2026, for reproducibility. Client Onboard Date represents the institution’s first relationship date. A client with accounts in more than one entity still counts once in cumulative onboarding.

**EOD Equity** sums account snapshots on the latest date in the current filter context. Each snapshot is the previous balance plus deposits less withdrawals under the fictional cash ledger. Weekend snapshots still exist. A missing snapshot stays blank and a valid zero stays zero.

**Active Clients** counts distinct company-scope institutions for which at least one account meets both conditions:

1. Its closing equity on the selected date is greater than zero.
2. That same account has positive volume, a deposit or a withdrawal within the 28 calendar days ending on the selected date.

The window may begin before the first day visible in the slicer. An account archived by the selected date has no qualifying closing snapshot.

## Billing

1. Collect all eligible accounts open for at least one day of a calendar month. Their first live day is included and archive day is excluded.
2. For each client-month, pick the account with the earliest live date among eligible accounts in that month. Break ties by ascending account ID. This account owns the contract floor for the whole client-month. Its own days and its own commission determine the shortfall. Other accounts keep their own activity and credits.
3. The invented full-month floor is **$7,800 for Prime** or **$4,250 for Core**. A month-and-owner-account override either waives the floor or substitutes a custom amount. Multiply the adjusted floor by eligible owner days divided by calendar days in the month. Round to cents.
4. The minimum fee is the positive shortfall between the prorated floor and the owner account’s monthly commission. A non-owner’s minimum fee is zero.
5. For Prime accounts in NovaTech Global, accrue a volume rebate of **$4 per million** for the marginal slice above $25M through $75M, and **$8 per million** above $75M. For Managed accounts accrue a **$1.75 per million partner credit**. Other accounts receive zero for the applicable adjustment.
6. **Billed Client PnL = operating PnL + minimum fee − volume rebate − partner credit.** The Billing page requires one selected calendar year and sums complete months within it.

Example using a fictitious 30-day month and a Prime owner account open for 15 days. At $3,000 commission, the prorated $3,900 floor implies a $900 minimum fee. If the account has $80M volume, its marginal volume rebate is $240. If Managed, it also accrues a $140 partner credit. An operating contribution of $1,200 gives billed PnL of $1,720.

## OKR periods

All three periods start 1 May 2025. They end on 31 October 2025, 30 April 2026 and 31 October 2026. PnL, volume and DPM use the period window. Active Clients uses the period-end snapshot and trailing window. All-Time Onboarded is informational and counts eligible clients through period end. Fixed targets describe company-wide performance and remain constant when filters narrow the actuals.

Raw progress is actual divided by target. The progress bar and overall score use a 0–100% cap. Unscored metrics are excluded from the overall average. Grades are S at 100% or higher, A at 85% or higher, B at 65% or higher, and C below 65%. Status is Achieved at 100% or higher, On Track at 75% or higher, Attention at 50% or higher, and Critical below 50%.
