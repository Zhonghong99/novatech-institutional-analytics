"""Build the shared Power BI semantic model from the synthetic CSV fixtures."""
from __future__ import annotations

import base64
import gzip
import io
import json
from pathlib import Path
from textwrap import indent

from data_files import PUBLIC_FILES, public_fields
from generate_data import END, METRICS, PERIODS, RISK_BOOKS, ROOT, SCHEMA, START

MODEL = "NovaTech.SemanticModel"
FABRIC_SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
TABLES = {
    "dim_date": "Date", "dim_month": "Billing Month", "dim_client": "Client", "dim_account": "Account",
    "dim_product": "Product", "dim_risk_book": "Risk Book", "fact_account_daily": "Account Daily",
    "fact_product_daily": "Product Daily", "fact_risk_daily": "Risk Daily", "billing_override": "Billing Override",
    "fact_billing": "Billing", "okr_period": "OKR Period", "okr_target": "OKR Target",
}
RELATIONSHIPS = (
    ("Account", "client_id", "Client", "client_id"),
    ("Account Daily", "date", "Date", "date"),
    ("Account Daily", "account_id", "Account", "account_id"),
    ("Product Daily", "date", "Date", "date"),
    ("Product Daily", "account_id", "Account", "account_id"),
    ("Product Daily", "product_id", "Product", "product_id"),
    ("Risk Daily", "date", "Date", "date"),
    ("Risk Daily", "book_id", "Risk Book", "book_id"),
    ("Billing", "month", "Billing Month", "month"),
    ("Billing", "account_id", "Account", "account_id"),
    ("Billing Override", "month", "Billing Month", "month"),
    ("Billing Override", "account_id", "Account", "account_id"),
    ("OKR Target", "period_id", "OKR Period", "period_id"),
)
LABELS = dict(date="Date", year="Year", month="Month Start", month_label="Month", month_sort="Month Sort",
              client="Client", client_type="Client Type", country="Country", onboard_date="Onboard Date",
              account="Account", brand="Brand", tier="Service Tier", scope="Reporting Scope", service_model="Service Model",
              owner="Operations Owner", live_date="Live Date", archive_date="Archive Date", status="Account Status",
              product="Product", product_type="Product Type", book="Risk Book", book_type="Book Type",
              period="Period", metric_label="Key Result")
MONEY = "$#,0;($#,0);$0"
DETAIL_MONEY = "$#,0.00;($#,0.00);$0.00"
INTEGER = "#,0"
DECIMAL = "#,0.0"
PCT = "0%"
MEASURES = {}


def metric(name, expression, fmt=None, folder="Performance", category=None):
    MEASURES[name] = (expression.strip(), fmt, folder, category)


def sum_of(table, column, divisor=1):
    expr = f"SUM('{table}'[{column}])"
    return expr if divisor == 1 else f"{expr} / {divisor}"


def column(table, field):
    return LABELS.get(field, field)


def quote(name):
    return "'" + name.replace("'", "''") + "'"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_text(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")


for name, table, field, div, fmt, folder in (
    ("Operational PnL", "Account Daily", "pnl_cents", 100, MONEY, "Performance"),
    ("Volume", "Account Daily", "volume", 1, MONEY, "Performance"),
    ("Commission", "Account Daily", "commission_cents", 100, MONEY, "Performance"),
    ("Product Operational PnL", "Product Daily", "pnl_cents", 100, MONEY, "Product"),
    ("Product Volume", "Product Daily", "volume", 1, MONEY, "Product"),
    ("Product Commission", "Product Daily", "commission_cents", 100, MONEY, "Product"),
    ("Product Spread", "Product Daily", "spread_cents", 100, MONEY, "Product"),
    ("Risk PnL", "Risk Daily", "pnl_cents", 100, MONEY, "Risk"),
    ("Risk Volume", "Risk Daily", "volume", 1, MONEY, "Risk"),
):
    metric(name, sum_of(table, field, div), fmt, folder)
SCOPE = 'KEEPFILTERS(\'Account\'[Reporting Scope] IN {"Prime", "Core"})'
metric("Net Company PnL", f"CALCULATE([Operational PnL], {SCOPE})", MONEY)
metric("Company Volume", f"CALCULATE([Volume], {SCOPE})", MONEY)
metric("Product Net Company PnL", f"CALCULATE([Product Operational PnL], {SCOPE})", MONEY, "Product")
metric("Product DPM", "DIVIDE([Product Operational PnL] * 1000000, [Product Volume])", DETAIL_MONEY, "Product")
metric("Average Daily Volume", """
AVERAGEX(FILTER(VALUES('Date'[Date]), [Company Volume] > 0), [Company Volume])
""", MONEY)
metric("Managed DPM", f"""
CALCULATE(
    DIVIDE([Net Company PnL] * 1000000, [Company Volume]),
    KEEPFILTERS('Account'[Service Model] = "Managed")
)
""", DETAIL_MONEY)
metric("Risk Book DPM", "DIVIDE([Risk PnL] * 1000000, [Risk Volume])", DETAIL_MONEY, "Risk")
metric("Risk EOD Open Notional", """
VAR EndDate = MAX('Date'[Date])
RETURN CALCULATE(SUM('Risk Daily'[eod_open_notional]), 'Date'[Date] = EndDate)
""", MONEY, "Risk")
metric("Cumulative Net Company PnL", """
VAR EndDate = MAX('Date'[Date])
RETURN
    CALCULATE(
        [Net Company PnL],
        FILTER(ALLSELECTED('Date'), 'Date'[Date] <= EndDate)
    )
""", MONEY)
metric("EOD Equity", """
VAR SnapshotDate = MAX('Date'[Date])
RETURN CALCULATE(DIVIDE(SUM('Account Daily'[equity_cents]), 100), 'Date'[Date] = SnapshotDate)
""", MONEY)
metric("Active Clients", f"""
VAR SnapshotDate = MAX('Date'[Date])
VAR WindowDates = FILTER(ALL('Date'), 'Date'[Date] >= SnapshotDate - 27 && 'Date'[Date] <= SnapshotDate)
VAR EligibleAccounts = CALCULATETABLE(VALUES('Account'[account_id]), {SCOPE})
VAR ActiveAccounts =
    FILTER(
        EligibleAccounts,
        CALCULATE([EOD Equity], REMOVEFILTERS('Date'), 'Date'[Date] = SnapshotDate) > 0
            && CALCULATE(
                SUM('Account Daily'[volume]) > 0
                    || SUM('Account Daily'[deposit_cents]) > 0
                    || SUM('Account Daily'[withdrawal_cents]) > 0,
                WindowDates
            )
    )
RETURN
    IF(
        NOT ISBLANK(SnapshotDate),
        COALESCE(CALCULATE(DISTINCTCOUNT('Account'[client_id]), ActiveAccounts), 0)
    )
""", INTEGER)
metric("Account Live Date", """
IF(ISINSCOPE('Account'[Account]) && COUNTROWS('Account Daily') > 0, SELECTEDVALUE('Account'[Live Date]))
""", "yyyy-MM-dd")
for metric_name, attr in (("Service Model", "Service Model"), ("Account Status at Cutoff", "Account Status")):
    metric(metric_name, f"""
IF(ISINSCOPE('Account'[Account]) && COUNTROWS('Account Daily') > 0, SELECTEDVALUE('Account'[{attr}]))
""")
metric("Live Accounts", """
COALESCE(CALCULATE(COUNTROWS('Account'), KEEPFILTERS('Account'[Account Status] = "Live")), 0)
""", INTEGER, "Lifecycle")
metric("Archived Accounts", """
COALESCE(CALCULATE(COUNTROWS('Account'), KEEPFILTERS('Account'[Account Status] = "Archived")), 0)
""", INTEGER, "Lifecycle")
metric("Clients Onboarded", """
VAR VisibleDates = VALUES('Date'[Date])
RETURN
    COALESCE(
        CALCULATE(
            DISTINCTCOUNT('Account'[client_id]),
            TREATAS(VisibleDates, 'Client'[Onboard Date])
        ),
        0
    )
""", INTEGER, "Lifecycle")
metric("Cumulative Onboarded Clients", """
VAR EndDate = MAX('Date'[Date])
RETURN
    COALESCE(
        CALCULATE(
            DISTINCTCOUNT('Account'[client_id]),
            KEEPFILTERS('Client'[Onboard Date] <= EndDate)
        ),
        0
    )
""", INTEGER, "Lifecycle")

for name, field, divisor, fmt in (
    ("Billing Volume (M)", "volume", 1000000, DECIMAL),
    ("Billing Commission", "commission_cents", 100, DETAIL_MONEY),
    ("Billing Operating PnL", "pnl_cents", 100, DETAIL_MONEY),
    ("Minimum Fee", "minimum_fee_cents", 100, DETAIL_MONEY),
    ("Volume Rebate", "volume_rebate_cents", 100, DETAIL_MONEY),
    ("Partner Credit", "partner_credit_cents", 100, DETAIL_MONEY),
    ("Billed Client PnL", "billed_pnl_cents", 100, DETAIL_MONEY),
):
    metric(name, f"IF(HASONEFILTER('Billing Month'[Year]), {sum_of('Billing', field, divisor)})", fmt, "Billing")
metric("Billing Rows", "IF(HASONEFILTER('Billing Month'[Year]), COUNTROWS('Billing'))", INTEGER, "Billing")
metric("Billing Override Type", """
IF(HASONEFILTER('Billing Month'[Year]), SELECTEDVALUE('Billing Override'[override_type]))
""", folder="Billing")
metric("Override Floor", """
IF(HASONEFILTER('Billing Month'[Year]), DIVIDE(SUM('Billing Override'[override_floor_cents]), 100))
""", DETAIL_MONEY, "Billing")

metric("OKR Actual", f"""
VAR FromDate = SELECTEDVALUE('OKR Period'[period_start])
VAR ThroughDate = SELECTEDVALUE('OKR Period'[period_end])
VAR PeriodDates = FILTER(ALL('Date'), 'Date'[Date] >= FromDate && 'Date'[Date] <= ThroughDate)
RETURN
    IF(
        NOT ISBLANK(ThroughDate),
        SWITCH(
            SELECTEDVALUE('OKR Target'[metric]),
            "PNL", CALCULATE([Net Company PnL], PeriodDates),
            "ADV", CALCULATE([Average Daily Volume], PeriodDates),
            "ACTIVE", CALCULATE([Active Clients], PeriodDates),
            "MDPM", CALCULATE([Managed DPM], PeriodDates),
            "RDPM", CALCULATE([Risk Book DPM], PeriodDates),
            "ONBOARD", CALCULATE([Cumulative Onboarded Clients], PeriodDates, {SCOPE})
        )
    )
""", "#,0.##", "OKR")
for risk_name, fmt in (("Risk Volume", MONEY), ("Risk PnL", MONEY), ("Risk EOD Open Notional", MONEY)):
    metric(f"OKR {risk_name}", f"""
VAR FromDate = SELECTEDVALUE('OKR Period'[period_start])
VAR ThroughDate = SELECTEDVALUE('OKR Period'[period_end])
RETURN IF(NOT ISBLANK(ThroughDate),
    CALCULATE([{risk_name}], FILTER(ALL('Date'), 'Date'[Date] >= FromDate && 'Date'[Date] <= ThroughDate))
)
""", fmt, "Risk")

metric("OKR Target Value", "SELECTEDVALUE('OKR Target'[target])", INTEGER, "OKR")
metric("OKR Progress Raw", 'IF(NOT ISBLANK([OKR Actual]), DIVIDE([OKR Actual], [OKR Target Value]))', PCT, "OKR")
metric("OKR Progress", """
VAR Raw = [OKR Progress Raw]
RETURN IF(NOT ISBLANK(Raw), MIN(1, MAX(0, Raw)))
""", PCT, "OKR")
metric("OKR Grade", """
VAR Progress = [OKR Progress Raw]
RETURN
    IF(NOT ISBLANK(Progress), SWITCH(TRUE(), Progress >= 1, "S", Progress >= 0.85, "A", Progress >= 0.65, "B", "C"))
""", folder="OKR")
metric("OKR Status", """
VAR Progress = [OKR Progress Raw]
RETURN
    IF(NOT ISBLANK(Progress), SWITCH(TRUE(), Progress >= 1, "Achieved", Progress >= 0.75, "On Track",
        Progress >= 0.5, "Attention", "Critical"))
""", folder="OKR")
metric("Overall Progress", """
IF(HASONEVALUE('OKR Period'[Period]), AVERAGEX(VALUES('OKR Target'[metric]), [OKR Progress]))
""", PCT, "OKR")
for name, good in (("On Track KRs", True), ("KRs Needing Attention", False)):
    states = '{"Achieved", "On Track"}' if good else '{"Attention", "Critical"}'
    metric(name, f"""
IF(
    HASONEVALUE('OKR Period'[Period]),
    COALESCE(COUNTROWS(FILTER(VALUES('OKR Target'[metric]), [OKR Status] IN {states})), 0)
)
""", INTEGER, "OKR")
metric("OKR Progress Bar", """
VAR Ratio = [OKR Progress]
VAR BarWidth = FORMAT(ROUND(91 * Ratio, 0), "0", "en-US")
RETURN IF(NOT ISBLANK(Ratio),
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='140' height='24'>"
    & "<rect x='1' y='8' width='91' height='8' rx='4' fill='%2331455d'/>"
    & "<rect x='1' y='8' width='" & BarWidth & "' height='8' rx='4' fill='%2326c6c6'/>"
    & "<text x='137' y='16' text-anchor='end' fill='%23e7eef8' font-size='12' font-family='Segoe UI'>"
    & FORMAT(Ratio, "0%", "en-US") & "</text></svg>")
""", folder="OKR", category="ImageUrl")
metric("OKR Status Pill", """
VAR Status = [OKR Status]
VAR Color = SWITCH(Status, "Critical", "%23ff8391", "Attention", "%23ffca70", "%236fdfbd")
RETURN IF(NOT ISBLANK(Status),
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='108' height='24'>"
    & "<rect x='1' y='2' width='106' height='20' rx='10' fill='%23263a4f'/>"
    & "<text x='54' y='16' text-anchor='middle' fill='" & Color & "' font-size='12' font-family='Segoe UI'>"
    & Status & "</text></svg>")
""", folder="OKR", category="ImageUrl")
metric("OKR Score Badge", """
VAR Grade = [OKR Grade]
VAR Pct = FORMAT(ROUND(35 * [OKR Progress], 0), "0", "en-US")
RETURN IF(NOT ISBLANK(Grade),
    "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='45' height='24'>"
    & "<rect x='2' y='1' width='41' height='22' rx='4' fill='%23263a4f'/>"
    & "<text x='22' y='15' text-anchor='middle' fill='%23e7eef8' font-size='13' font-family='Segoe UI'>"
    & Grade & "</text><rect x='5' y='19' width='" & Pct & "' height='2' fill='%2326c6c6'/></svg>")
""", folder="OKR", category="ImageUrl")


def m_rows(rows):
    return "{" + ", ".join("{" + ", ".join(json.dumps(value) for value in row) + "}" for row in rows) + "}"


def m_date(value):
    return f"#date({value.year}, {value.month}, {value.day})"


def expressions(data):
    data_types = {"str": "type text", "int": "Int64.Type", "date": "type date", "usd": "Currency.Type"}
    template = (ROOT / "src" / "power_query.tmdl").read_text(encoding="utf-8")
    replacements = {
        "%DATE_START%": m_date(START),
        "%DATE_END%": m_date(END),
        "%RISK_BOOKS%": m_rows(RISK_BOOKS),
        "%OKR_PERIODS%": m_rows(row[:3] for row in PERIODS),
        "%OKR_METRICS%": m_rows((*row, order) for order, row in enumerate(METRICS, 1)),
    }
    for token, value in replacements.items():
        template = template.replace(token, value)
    definitions = [template.rstrip()]
    for name in PUBLIC_FILES:
        binary = io.BytesIO()
        with gzip.GzipFile(fileobj=binary, mode="wb", filename="", mtime=0) as stream:
            stream.write((data / f"{name}.csv").read_bytes())
        payload = base64.b64encode(binary.getvalue()).decode("ascii")
        chunks = ",\n".join(f'\t\t\t"{payload[i:i + 4096]}"' for i in range(0, len(payload), 4096))
        columns = public_fields(name)
        types = ", ".join(f'{{"{label}", "{field}", {data_types[kind]}}}' for field, label, kind in columns)
        money = ", ".join(f'"{field}"' for field, _, kind in columns if kind == "usd")
        definitions.append(f'expression {name}_source =\n\t\tReadFixture("{name}.csv", {{\n{chunks}\n\t\t}}, {{{types}}}, {{{money}}})')
    return "\n\n".join(definitions) + "\n"

def render_table(csv_name):
    name = TABLES[csv_name]
    lines = [f"table {quote(name)}"]
    if name in ("Account Daily", "Product Daily", "Risk Daily", "Billing", "Billing Override"):
        lines.append("\tisHidden")
    if name == "Date":
        lines.append("\tdataCategory: Time")
    if name == "Account":
        lines.extend(("", "\thierarchy 'Account Classification'", "\t\tlevel 'Reporting Scope'",
                      "\t\t\tcolumn: 'Reporting Scope'", "\t\tlevel Brand", "\t\t\tcolumn: Brand",
                      "\t\tlevel Account", "\t\t\tcolumn: Account"))
    for field, kind in SCHEMA[csv_name].items():
        if csv_name == "fact_billing" and field in {"eligible_days", "fee_owner", "prorated_floor_cents", "override_type"}:
            continue
        alias = column(name, field)
        lines.extend(("", f"\tcolumn {quote(alias)}", f"\t\tdataType: " + {"str": "string", "int": "int64", "date": "dateTime"}[kind],
                      f"\t\tsourceColumn: {field}", "\t\tsummarizeBy: none"))
        key_column = {"Date": "date", "Billing Month": "month", "Client": "client_id",
                      "Account": "account_id", "Product": "product_id", "Risk Book": "book_id", "OKR Period": "period_id"}
        if key_column.get(name) == field:
            lines.append("\t\tisKey")
        if field.endswith("_id") or field in ("month_sort", "period_start", "period_end", "sort", "metric", "target"):
            lines.append("\t\tisHidden")
        if kind == "date":
            lines.append("\t\tformatString: yyyy-MM-dd")
        if field == "month_label":
            lines.append("\t\tsortByColumn: 'Month Sort'")
        if field in ("period", "metric_label"):
            lines.append("\t\tsortByColumn: sort")
    lines.extend(("", f"\tpartition {quote(name)} = m", "\t\tmode: import", f"\t\tsource = {csv_name}_import"))
    return "\n".join(lines) + "\n"


def render_measures():
    lines = ["table Measures"]
    for name, (expression, fmt, folder, category) in MEASURES.items():
        if "\n" in expression:
            lines.extend(("", f"\tmeasure {quote(name)} =", indent(expression, "\t\t\t")))
        else:
            lines.extend(("", f"\tmeasure {quote(name)} = {expression}"))
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines.append(f"\t\tdisplayFolder: {folder}")
        if category:
            lines.append(f"\t\tdataCategory: {category}")
    lines.extend(("", "\tcolumn Placeholder", "\t\tdataType: string", "\t\tsourceColumn: Placeholder",
                  "\t\tisHidden", "\t\tsummarizeBy: none", "", "\tpartition Measures = m",
                  "\t\tmode: import", '\t\tsource = #table(type table [Placeholder = text], {{"Measures"}})'))
    return "\n".join(lines) + "\n"


def build_model(out=ROOT / "powerbi", data=ROOT / "data"):
    model = out / MODEL
    definition = model / "definition"
    write_json(model / "definition.pbism", {
        "$schema": f"{FABRIC_SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json",
        "version": "4.0", "settings": {},
    })
    write_text(definition / "database.tmdl", "database\n\tcompatibilityLevel: 1604\n")
    model_text = ("model Model\n\tculture: en-US\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n"
                  "\tsourceQueryCulture: en-US\n\nannotation __PBI_TimeIntelligenceEnabled = 0\n")
    query_order = [*SCHEMA, "Measures"]
    actual_query_order = [TABLES.get(name, name) for name in query_order]
    model_text += f"annotation PBI_QueryOrder = {json.dumps(actual_query_order)}\n\n"
    model_text += "".join(f"ref table {quote(name)}\n" for name in (*TABLES.values(), "Measures"))
    write_text(definition / "model.tmdl", model_text)
    relationship_lines = []
    for source, fk, target, pk in RELATIONSHIPS:
        relationship_lines.append(
            f"relationship {source.replace(' ', '')}_{fk}_{target.replace(' ', '')}\n"
            f"\tfromColumn: {quote(source)}.{quote(column(source, fk))}\n"
            f"\ttoColumn: {quote(target)}.{quote(column(target, pk))}\n"
        )
    write_text(definition / "relationships.tmdl", "\n".join(relationship_lines))
    write_text(definition / "expressions.tmdl", expressions(data))
    for name, table in TABLES.items():
        write_text(definition / "tables" / f"{table}.tmdl", render_table(name))
    write_text(definition / "tables" / "Measures.tmdl", render_measures())
