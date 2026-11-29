# Release review

The portfolio contains Python source, synthetic CSVs, Power BI metadata, original SVGs, reconciliation tests and documentation. The project uses a fictional company and generic numbered institutions, generated accounts and a fixed historical period. Its service economics and invoice rules were written for the portfolio.

Before publishing, review the entire tracked tree, including Power Query expressions and embedded payloads. The release checks inspect file types and paths, test deterministic generation, compare embedded CSV bytes to the checked-in synthetic fixtures, and scan the Git index for common credential formats, private connection strings and copied employer references supplied to the audit. Workbook caches, local Power BI settings and source attachments are excluded. Vendor documentation links and built-in Power BI theme references are public.

The public regression suite validates financial arithmetic and static model/report references. The sample uses no employer data or infrastructure, and its output is intended to demonstrate analytics design. Windows Desktop acceptance is tracked in the [verification guide](desktop-verification.md).
