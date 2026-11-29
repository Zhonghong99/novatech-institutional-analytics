"""Build both PBIP shortcuts, PBIR page definitions and their shared TMDL model."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path

from build_model import FABRIC_SCHEMA, MODEL, build_model, write_json, write_text
from generate_data import ROOT

DEFINITION_SCHEMA = f"{FABRIC_SCHEMA}/item/report/definition"
VERSIONS = {"report": "3.3.0", "versionMetadata": "1.0.0", "pagesMetadata": "1.1.0", "page": "2.1.0",
            "visualContainer": "2.7.0", "bookmark": "2.1.0", "bookmarksMetadata": "1.0.0"}
PRIME_CORE = ("Prime", "Core")
ALL_SCOPES = (*PRIME_CORE, "Refer", "SkyLink")
WIDTH, HEIGHT = 1440, 920
NAVY, SURFACE, LINE, WHITE, FAINT, TEAL = "#101d2d", "#17283a", "#2b4157", "#eef5fc", "#b4c6d9", "#26c6c6"
THEME_FILE = "NovaTechEditorial.json"
BASE_THEME = "Fluent2-CY26SU07"


def schema(kind):
    return f"{DEFINITION_SCHEMA}/{kind}/{VERSIONS[kind]}/schema.json"


def identifier(*parts):
    return sha256("/".join(parts).encode()).hexdigest()[:20]


def literal(value):
    if isinstance(value, str):
        return "'" + value.replace("'", "''") + "'"
    if isinstance(value, bool):
        return str(value).lower()
    return f"{value}L"


def expr(value):
    return {"expr": {"Literal": {"Value": literal(value)}}}


def decimal_expr(value):
    return {"expr": {"Literal": {"Value": f"{value}D"}}}


def fill(value):
    return {"solid": {"color": expr(value)}}


def obj(**props):
    return [{"properties": props}]


def field(table, name, kind="Column", source=None):
    return {kind: {"Expression": {"SourceRef": {"Entity": table} if source is None else {"Source": source}},
                   "Property": name}}


def col(table, name):
    return table, name, "Column"


def measure(name):
    return "Measures", name, "Measure"


def projection(f, active=None, label=None):
    table, name, kind = f
    value = {"field": field(*f), "queryRef": f"{table}.{name}", "nativeQueryRef": label or name}
    if label:
        value["displayName"] = label
    if active is not None and kind == "Column":
        value["active"] = active
    return value


def filter_expression(f, values):
    table, name, kind = f
    return {"Version": 2, "From": [{"Name": "f", "Entity": table, "Type": 0}],
            "Where": [{"Condition": {"In": {
                "Expressions": [field(table, name, kind, source="f")],
                "Values": [[{"Literal": {"Value": literal(value)}}] for value in values],
            }}}]}


def categorical(name, f, values, *, hidden=False):
    result = {"name": name, "field": field(*f), "type": "Categorical",
              "filter": filter_expression(f, values), "howCreated": "User"}
    if hidden:
        result["isHiddenInViewMode"] = True
    return result


def positive_measure_filter(name, measure_name):
    f = measure(measure_name)
    return {
        "name": name, "field": field(*f), "howCreated": "User", "type": "Advanced", "isHiddenInViewMode": True,
        "filter": {
            "Version": 2, "From": [{"Name": "f", "Entity": f[0], "Type": 0}],
            "Where": [{"Condition": {"Comparison": {
                "ComparisonKind": 1, "Left": field(*f, source="f"), "Right": {"Literal": {"Value": "0L"}},
            }}}],
        },
    }


class Page:
    def __init__(self, report, key, title, hint, backend=False):
        self.name = identifier(report, key)
        self.key, self.title, self.hint, self.backend = key, title, hint, backend
        self.visuals = []
        self.slicers = []
        self.background = f"{key}-{self.name[:10]}.svg"
        self.text("header", (34, 20, 1070, 93), title, hint)

    def visual(self, key, kind, xywh, *, title=None, roles=None, sort=None, objects=None, filters=None):
        x, y, w, h = xywh
        name = identifier(self.name, key)
        model = {"visualType": kind, "drillFilterOtherVisuals": True}
        if roles:
            model["query"] = {"queryState": {role: {"projections": values} for role, values in roles.items()}}
        if sort:
            f, direction = sort
            model["query"]["sortDefinition"] = {"sort": [{"field": field(*f), "direction": direction}]}
        padding = 0 if kind == "textbox" else 8
        model["visualContainerObjects"] = {
            "padding": obj(**{edge: decimal_expr(padding) for edge in ("top", "bottom", "left", "right")})
        }
        if title:
            model["visualContainerObjects"]["title"] = obj(
                show=expr(True), text=expr(title), titleWrap=expr(True), fontColor=fill(WHITE), fontSize=decimal_expr(12),
            )
        if objects:
            model["objects"] = objects
        index = len(self.visuals)
        visual = {"$schema": schema("visualContainer"), "name": name, "position": {
            "x": x, "y": y, "z": index * 1000, "width": w, "height": h, "tabOrder": index * 1000,
        }, "visual": model}
        if filters:
            visual["filterConfig"] = {"filters": filters}
        self.visuals.append(visual)
        return visual

    def text(self, key, xywh, title, subtitle):
        paragraphs = [
            {"textRuns": [{"value": title, "textStyle": {"fontSize": "29pt", "color": WHITE, "fontWeight": "bold",
                                                           "fontFamily": "Segoe UI"}}]},
            {"textRuns": [{"value": subtitle, "textStyle": {"fontSize": "11pt", "color": FAINT, "fontFamily": "Segoe UI"}}]},
        ]
        visual = self.visual(key, "textbox", xywh, objects={"general": obj(paragraphs=paragraphs)})
        visual["visual"]["visualContainerObjects"]["background"] = obj(show=expr(False))

    def slicer(self, key, f, x, width, *, label=None, default=(), mode="Dropdown", single=False):
        objects = {"data": obj(mode=expr(mode)), "header": obj(show=expr(True), text=expr(label or f[1]))}
        if single:
            objects["selection"] = obj(singleSelect=expr(True))
        if default:
            objects["general"] = obj(filter={"filter": filter_expression(f, default)})
        visual = self.visual(key, "slicer", (x, 133, width, 104 if mode == "Between" else 80),
                             roles={"Values": [projection(f, True)]}, objects=objects)
        self.slicers.append(visual)

    def cards(self, names, y=252):
        width = (1392 - (len(names) - 1) * 12) // len(names)
        for index, name in enumerate(names):
            self.visual(f"card-{index}", "card", (24 + index * (width + 12), y, width, 94),
                        roles={"Values": [projection(measure(name))]})

    def chart(self, key, title, xywh, kind, category, names, sort=None):
        self.visual(key, kind, xywh, title=title, sort=sort or (category, "Ascending"),
                    roles={"Category": [projection(category, True)], "Y": [projection(measure(n)) for n in names]})

    def matrix(self, key, title, xywh, rows, names, *, filters=None):
        self.visual(key, "pivotTable", xywh, title=title, filters=filters,
                    roles={"Rows": [projection(f, index == 0) for index, f in enumerate(rows)],
                           "Values": [projection(measure(n)) for n in names]})

    def table(self, key, title, xywh, fields, *, sort=None, filters=None):
        self.visual(key, "tableEx", xywh, title=title, sort=sort, filters=filters,
                    roles={"Values": [projection(f) for f in fields]})

    def write(self, definition, resources):
        properties = {
            "color": fill(NAVY), "transparency": decimal_expr(0),
            "image": {"image": {
                "name": expr("NovaTech page header"),
                "url": {"expr": {"ResourcePackageItem": {
                    "PackageName": "RegisteredResources", "PackageType": 1, "ItemName": self.background}}},
                "scaling": expr("Fit"),
            }},
        }
        folder = definition / "pages" / self.name
        write_json(folder / "page.json", {
            "$schema": schema("page"), "name": self.name, "displayName": self.title, "displayOption": "FitToPage",
            "width": WIDTH, "height": HEIGHT, "objects": {"background": obj(**properties)},
        })
        for visual in self.visuals:
            write_json(folder / "visuals" / visual["name"] / "visual.json", visual)
        label = "OPERATIONS REPORT" if self.backend else "INSTITUTIONAL ANALYTICS"
        write_text(resources / self.background, f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}">
  <rect width="{WIDTH}" height="{HEIGHT}" fill="{NAVY}"/>
  <rect width="{WIDTH}" height="111" fill="{SURFACE}"/>
  <path d="M0 111H1440" stroke="{LINE}"/>
  <path d="M0 0H6V111H0Z" fill="{TEAL}"/>
  <text x="1407" y="46" text-anchor="end" fill="{WHITE}" font-family="Segoe UI, sans-serif" font-weight="600" font-size="21">NovaTech Solutions</text>
  <text x="1407" y="73" text-anchor="end" fill="{FAINT}" font-family="Segoe UI, sans-serif" letter-spacing="2" font-size="12">{label}</text>
</svg>
""")


def make_performance(report, backend):
    page = Page(report, "performance", "Client Performance",
                "Track operating contribution, then expand each institution to its individual accounts.", backend)
    page.slicer("date", col("Date", "Date"), 24, 310, mode="Between")
    page.slicer("brand", col("Account", "Brand"), 346, 220)
    page.slicer("scope", col("Account", "Reporting Scope"), 578, 220)
    if backend:
        page.slicer("owner", col("Account", "Operations Owner"), 810, 230)
        page.slicer("service", col("Account", "Service Model"), 1052, 210)
    page.cards(["Net Company PnL", "Volume", "Active Clients", "EOD Equity"])
    page.chart("cumulative", "Cumulative Net Company PnL · USD", (24, 360, 1392, 223), "lineChart",
               col("Date", "Month"), ["Cumulative Net Company PnL"])
    matrix_names = ["Volume", "Commission", "Net Company PnL", "Operational PnL", "EOD Equity",
                    "Account Live Date", "Account Status at Cutoff", "Service Model"]
    page.matrix("accounts", "Client and account detail", (24, 598, 1392, 300),
                [col("Client", "Client"), col("Account", "Account")], matrix_names)
    return page


def make_product(report, backend):
    page = Page(report, "product", "Product Detail",
                "Rank products by notional and contribution, then trace the drivers to individual accounts.", backend)
    page.slicer("date", col("Date", "Date"), 24, 310, mode="Between")
    page.slicer("product-type", col("Product", "Product Type"), 346, 230)
    page.slicer("scope", col("Account", "Reporting Scope"), 588, 220)
    if backend:
        page.slicer("owner", col("Account", "Operations Owner"), 820, 230)
        page.slicer("brand", col("Account", "Brand"), 1062, 215)
    page.chart("volume", "Products ranked by volume · USD notional", (24, 246, 690, 249), "clusteredBarChart",
               col("Product", "Product"), ["Product Volume"], (measure("Product Volume"), "Descending"))
    page.chart("pnl", "Products ranked by company PnL · USD", (726, 246, 690, 249), "clusteredBarChart",
               col("Product", "Product"), ["Product Net Company PnL"], (measure("Product Net Company PnL"), "Descending"))
    page.matrix("detail", "Product contribution by client and account", (24, 510, 1392, 388),
                [col("Client", "Client"), col("Account", "Account"), col("Product", "Product Type"), col("Product", "Product")],
                ["Product Volume", "Product Commission", "Product Net Company PnL", "Product Operational PnL",
                 "Product Spread", "Product DPM"])
    return page


def make_okr(report, backend):
    page = Page(report, "okr", "OKR Tracking",
                "Compare period-to-date results with fixed targets. Choose one period to see progress.", backend)
    page.slicer("period", col("OKR Period", "Period"), 24, 265, default=("18 Months",), single=True)
    page.cards(["Overall Progress", "On Track KRs", "KRs Needing Attention"], y=222)
    metric_field = col("OKR Target", "Key Result")
    for index, label in enumerate(("Net Company PnL", "Average Daily Volume", "Active Clients")):
        key = f"kr-{index}"
        page.table(key, label, (24 + index * 468, 330, 456, 145),
                   [measure(n) for n in ("OKR Score Badge", "OKR Progress Bar", "OKR Status Pill")],
                   filters=[categorical(identifier(page.name, key, "filter"), metric_field, (label,), hidden=True)])
    page.table("key-results", "Key result scorecard", (24, 490, 1392, 258 if backend else 380),
               [metric_field, *[measure(n) for n in ("OKR Actual", "OKR Target Value", "OKR Progress Raw",
                                                     "OKR Progress Bar", "OKR Grade", "OKR Status", "OKR Status Pill")]])
    if backend:
        page.table("risk-books", "Risk book detail · selected OKR period", (24, 762, 1392, 140),
                   [col("Risk Book", "Risk Book"), col("Risk Book", "Book Type"),
                    measure("OKR Risk Volume"), measure("OKR Risk PnL"), measure("OKR Risk EOD Open Notional")])
    return page


def make_billing(report):
    page = Page(report, "billing", "Monthly Billing",
                "Select a single billing year. Review operating PnL, fee shortfalls, monthly credits and recorded exceptions.")
    page.slicer("year", col("Billing Month", "Year"), 24, 205, default=(2026,), single=True)
    page.slicer("month", col("Billing Month", "Month"), 241, 235, label="Billing Month")
    page.slicer("brand", col("Account", "Brand"), 488, 240)
    page.cards(["Billed Client PnL", "Minimum Fee", "Volume Rebate", "Partner Credit"], y=222)
    page.chart("trend", "Billed client PnL by month · USD", (24, 330, 924, 225), "lineChart",
               col("Billing Month", "Month"), ["Billed Client PnL"])
    page.table("overrides", "Recorded floor overrides", (960, 330, 456, 225),
               [col("Billing Month", "Month"), col("Account", "Account"),
                measure("Billing Override Type"), measure("Override Floor")])
    page.matrix("ledger", "Monthly billing ledger · expand client to account", (24, 570, 1392, 327),
                [col("Client", "Client"), col("Account", "Account")],
                ["Billing Volume (M)", "Billing Commission", "Billing Operating PnL", "Minimum Fee",
                 "Volume Rebate", "Partner Credit", "Billed Client PnL"],
                filters=[positive_measure_filter(identifier(page.name, "billing-rows"), "Billing Rows")])
    return page


def make_lifecycle(report):
    page = Page(report, "lifecycle", "Client Lifecycle",
                "Review onboarding and account status as of 31 October 2026. Clear Account Status to show all statuses.")
    page.slicer("status", col("Account", "Account Status"), 24, 220)
    page.slicer("brand", col("Account", "Brand"), 256, 225)
    page.slicer("tier", col("Account", "Service Tier"), 493, 225)
    page.cards(["Live Accounts", "Archived Accounts", "Cumulative Onboarded Clients"], y=222)
    page.chart("onboarding", "New institutions and cumulative onboarding", (24, 330, 1392, 230), "lineChart",
               col("Date", "Month"), ["Clients Onboarded", "Cumulative Onboarded Clients"])
    fields = [col("Client", "Client"), col("Account", "Account")]
    fields += [col("Account", n) for n in ("Brand", "Service Tier", "Live Date", "Archive Date", "Account Status")]
    page.table("lifecycle-list", "Account lifecycle register", (24, 575, 1392, 322), fields,
               sort=(col("Account", "Live Date"), "Descending"))
    return page


def theme():
    return {
        "name": "NovaTech Editorial",
        "dataColors": [TEAL, "#79a8ff", "#ffc877", "#ff8391", "#ab9bf4", "#68dcb2"],
        "background": NAVY, "foreground": WHITE, "tableAccent": TEAL,
        "good": "#68dcb2", "neutral": "#ffc877", "bad": "#ff8391",
        "firstLevelElements": WHITE, "secondLevelElements": FAINT, "thirdLevelElements": FAINT,
        "fourthLevelElements": LINE, "secondaryBackground": SURFACE,
        "textClasses": {
            "callout": {"fontFace": "Segoe UI", "fontSize": 25, "color": WHITE},
            "title": {"fontFace": "Segoe UI", "fontSize": 12, "color": WHITE},
            "header": {"fontFace": "Segoe UI", "fontSize": 11, "color": WHITE},
            "label": {"fontFace": "Segoe UI", "fontSize": 10, "color": FAINT},
        },
        "visualStyles": {"*": {"*": {
            "background": [{"show": True, "color": {"solid": {"color": SURFACE}}, "transparency": 0}],
            "border": [{"show": True, "color": {"solid": {"color": LINE}}, "radius": 8}],
        }}, "textbox": {"*": {"border": [{"show": False}]}}},
    }


def write_bookmarks(definition, pages, report, scope_filter):
    folder = definition / "bookmarks"
    items = []
    for name, values in (("NovaTech Scope", PRIME_CORE), ("All Brands", ALL_SCOPES)):
        key = identifier(report, name)
        items.append({"name": key})
        f = col("Account", "Reporting Scope")
        state = {"name": scope_filter["name"], "type": scope_filter["type"], "howCreated": 1,
                 "filter": filter_expression(f, values), "expression": scope_filter["field"]}
        sections = {}
        for page in pages:
            visual_states = {}
            for slicer in page.slicers:
                objects = slicer["visual"]["objects"]
                if "general" in objects:
                    visual_states[slicer["name"]] = {"singleVisual": {"visualType": "slicer",
                                                                      "objects": {"merge": {"general": objects["general"]}}}}
            sections[page.name] = {"visualContainers": visual_states}
        write_json(folder / f"{key}.bookmark.json", {
            "$schema": schema("bookmark"), "name": key, "displayName": name,
            "options": {"suppressActiveSection": True, "suppressDisplay": True, "suppressData": False},
            "explorationState": {"version": "1.3", "activeSection": pages[0].name,
                                 "filters": {"byExpr": [state]}, "sections": sections},
        })
    write_json(folder / "bookmarks.json", {"$schema": schema("bookmarksMetadata"), "items": items})


def build_report(out, report, backend):
    report_dir = out / f"{report}.Report"
    definition = report_dir / "definition"
    resources = report_dir / "StaticResources" / "RegisteredResources"
    pages = [factory(report, backend) for factory in (make_performance, make_product, make_okr)]
    if not backend:
        pages += [make_billing(report), make_lifecycle(report)]
    write_json(out / f"{report}.pbip", {
        "$schema": f"{FABRIC_SCHEMA}/pbip/pbipProperties/1.0.0/schema.json",
        "version": "1.0", "artifacts": [{"report": {"path": report_dir.name}}],
        "settings": {"enableAutoRecovery": True},
    })
    write_json(report_dir / "definition.pbir", {
        "$schema": f"{FABRIC_SCHEMA}/item/report/definitionProperties/2.0.0/schema.json",
        "version": "4.0", "datasetReference": {"byPath": {"path": f"../{MODEL}"}},
    })
    write_json(definition / "version.json", {"$schema": schema("versionMetadata"), "version": "2.0.0"})
    write_json(definition / "pages" / "pages.json", {
        "$schema": schema("pagesMetadata"), "pageOrder": [page.name for page in pages], "activePageName": pages[0].name,
    })
    scope_filter = categorical(f"Filter{identifier(report, 'scope-default')}", col("Account", "Reporting Scope"), PRIME_CORE)
    theme_versions = {"visual": "2.7.0", "page": "2.1.0", "report": "3.3.0"}
    items = [{"name": THEME_FILE, "path": THEME_FILE, "type": "CustomTheme"}]
    items.extend({"name": page.background, "path": page.background, "type": "Image"} for page in pages)
    write_json(definition / "report.json", {
        "$schema": schema("report"),
        "themeCollection": {
            "baseTheme": {"name": BASE_THEME, "reportVersionAtImport": theme_versions, "type": "SharedResources"},
            "customTheme": {"name": THEME_FILE, "reportVersionAtImport": theme_versions, "type": "RegisteredResources"},
        },
        "filterConfig": {"filters": [scope_filter]},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": BASE_THEME, "path": f"BaseThemes/{BASE_THEME}.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources", "items": items},
        ],
        "settings": {"defaultDisplayUnitsToNone": True},
    })
    write_json(resources / THEME_FILE, theme())
    for page in pages:
        page.write(definition, resources)
    write_bookmarks(definition, pages, report, scope_filter)


def build(out, data):
    build_model(out, data)
    build_report(out, "NovaTech", backend=False)
    build_report(out, "NovaTech Backend", backend=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "powerbi")
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    build(args.out, args.data)
    print(f"Generated two PBIP reports and one shared semantic model in {args.out}")
