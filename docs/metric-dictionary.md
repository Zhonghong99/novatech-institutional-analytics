# Metric dictionary

| Metric | Meaning and aggregation | Unit / missing result |
| --- | --- | --- |
| Net Company PnL | Daily operating contribution filtered to Prime and Core, summed across the selection | USD / blank with no eligible activity rows |
| Operational PnL | Sum of commission and spread contribution less servicing cost across selected operational accounts | USD / blank with no rows |
| Cumulative Net Company PnL | Running sum of company PnL across dates retained by the report selection | USD / starts when eligible rows exist |
| Volume / Company Volume | Total notional on account fact, with company scope added for Company Volume | USD notional / blank with no rows |
| Commission | Sum of account daily commissions | USD / blank with no rows |
| Product Volume / Commission / Spread | Product-fact sums at the selected product, account and date grain | USD / blank with no product rows |
| Product Net Company PnL | Company-scope operating contribution from Product Daily | USD / blank with no product rows |
| Product Operational PnL | Product contribution for all selected operational accounts | USD / blank with no product rows |
| Product DPM | Product Operational PnL divided by product volume in millions | USD per $1M / blank for zero or missing volume |
| EOD Equity | Closing balance across selected accounts at the latest selected calendar day | USD / blank without a snapshot |
| Active Clients | Distinct eligible institutions with positive EOD equity and qualifying same-account trailing activity | Count / zero if no institution qualifies on a valid date |
| Average Daily Volume | Mean of positive-volume company dates in selected context | USD per active day / blank if all dates have zero or missing volume |
| Managed DPM | Company-scope Managed PnL divided by Managed volume in millions | USD per $1M / blank for zero or missing volume |
| Risk PnL / Risk Volume | Standalone risk-book PnL and notional in the selected dates | USD / blank with no rows |
| Risk Book DPM | Risk PnL divided by risk volume in millions | USD per $1M / blank for zero or missing volume |
| Risk EOD Open Notional | Sum of risk book open notional for the latest selected calendar day | USD / blank without a snapshot |
| Billing Volume (M) / Billing Commission / Billing Operating PnL | Additive billing components for complete selected account-months | Millions USD or USD / blank unless one year is selected |
| Minimum Fee / Volume Rebate / Partner Credit | Additive ledger components, displayed as positive charges and credits | USD / blank unless one year is selected |
| Billed Client PnL | Billing Operating PnL plus Minimum Fee less Volume Rebate and Partner Credit | USD / blank unless one year is selected |
| Billing Rows / Billing Override Type / Override Floor | Ledger row count, unique exception type, and sum of recorded floors | Count, label, USD / blank unless one year is selected |
| Live Accounts / Archived Accounts | Counts of account states at the frozen cutoff | Count / zero with no matching accounts |
| Clients Onboarded / Cumulative Onboarded Clients | Distinct institutions whose onboarding date falls in range or is at or before its end | Count / zero with no matching institutions |
| OKR Actual | Selected metric over the selected OKR period | Unit inherited from the KPI / blank without a single period and metric |
| OKR Target Value | Fixed target for the selected metric and period | Same unit as actual / blank for informational items |
| OKR Progress Raw / OKR Progress | Actual ÷ target, with the second measure capped to the 0–100% range | Percent / blank without a valid target or actual |
| Overall Progress | Simple mean of the capped progress ratios for scored metrics | Percent / blank without a single period |
| On Track KRs / KRs Needing Attention | Count of Achieved or On Track results, and count of Attention or Critical results | Count / blank without a single period |
| OKR Grade / Status / SVGs | Labels and visual equivalents for scored metrics using the documented thresholds | Text or image URL / blank for informational items |

The operating PnL cards are formatted as whole dollars. The ledger and benchmark queries retain cents. See [the fictional rules](business-rules.md) for thresholds, eligibility and examples.
