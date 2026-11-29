"""Validate generated Power BI artifacts without a tabular engine."""
from __future__ import annotations

import base64
import gzip
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from build_model import MEASURES, MODEL, RELATIONSHIPS, TABLES, column
from build_powerbi import build
from data_files import PUBLIC_FILES

POWERBI = ROOT / "powerbi"
DEFINITION = POWERBI / MODEL / "definition"
EXPECTED_PAGES = ("Client Performance", "Product Detail", "OKR Tracking", "Monthly Billing", "Client Lifecycle")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def field_references(node):
    if isinstance(node, dict):
        for kind in ("Column", "Measure"):
            if kind in node and isinstance(node[kind], dict):
                item = node[kind]
                source = item.get("Expression", {}).get("SourceRef", {}).get("Entity")
                if source:
                    yield source, item["Property"], kind
        for value in node.values():
            yield from field_references(value)
    elif isinstance(node, list):
        for item in node:
            yield from field_references(item)


class PowerBITests(unittest.TestCase):
    def test_project_regeneration_is_deterministic(self):
        with tempfile.TemporaryDirectory() as path:
            output = Path(path)
            build(output, ROOT / "data")
            files = {file.relative_to(output) for file in output.rglob("*") if file.is_file()}
            committed = {
                file.relative_to(POWERBI) for file in POWERBI.rglob("*")
                if file.is_file() and ".pbi" not in file.parts
            }
            self.assertEqual(files, committed)
            for relative in files:
                generated = (output / relative).read_bytes()
                checked_in = (POWERBI / relative).read_bytes()
                if relative.name == "expressions.tmdl":
                    # Compression libraries can emit different valid byte streams.
                    generated = re.sub(rb'(?:\t{3}"[A-Za-z0-9+/=]+",?\n)+', b"<fixture>\n", generated)
                    checked_in = re.sub(rb'(?:\t{3}"[A-Za-z0-9+/=]+",?\n)+', b"<fixture>\n", checked_in)
                self.assertEqual(generated, checked_in, relative)

    def test_pbip_shortcuts_and_report_model_paths_resolve(self):
        expected = {"NovaTech": EXPECTED_PAGES, "NovaTech Backend": EXPECTED_PAGES[:3]}
        self.assertEqual(list(POWERBI.glob("*.SemanticModel")), [POWERBI / MODEL])
        for name, page_list in expected.items():
            with self.subTest(report=name):
                shortcut = read(POWERBI / f"{name}.pbip")
                [artifact] = shortcut["artifacts"]
                report = POWERBI / artifact["report"]["path"]
                by_path = read(report / "definition.pbir")["datasetReference"]["byPath"]["path"]
                self.assertEqual((report / by_path).resolve(), (POWERBI / MODEL).resolve())
                self.assertTrue((report / by_path / "definition.pbism").is_file())
                folder = report / "definition" / "pages"
                metadata = read(folder / "pages.json")
                self.assertEqual(metadata["activePageName"], metadata["pageOrder"][0])
                self.assertEqual(len(set(metadata["pageOrder"])), len(page_list))
                self.assertEqual(tuple(read(folder / page / "page.json")["displayName"] for page in metadata["pageOrder"]),
                                 page_list)

    def test_every_visual_filter_and_sort_field_exists_in_tmdl(self):
        known = set()
        for table_path in (DEFINITION / "tables").glob("*.tmdl"):
            for match in re.finditer(r"^\t(column|measure) (?:'([^']+)'|([^ \t\n]+))", table_path.read_text(), re.M):
                kind, quoted, simple = match.groups()
                known.add((table_path.stem, quoted or simple, kind.title()))
        self.assertEqual({name for table, name, kind in known if table == "Measures" and kind == "Measure"}, set(MEASURES))
        self.assertGreater(len(known), 100)
        for path in POWERBI.rglob("*.json"):
            if "definition" not in path.parts:
                continue
            for reference in field_references(read(path)):
                self.assertIn(reference, known, path)

    def test_relationships_and_time_dimension_have_the_expected_endpoints(self):
        expected = set()
        for child, fk, parent, pk in RELATIONSHIPS:
            expected.add((child, column(child, fk), parent, column(parent, pk)))
        lines = (DEFINITION / "relationships.tmdl").read_text()
        pairs = set(re.findall(r"fromColumn: '([^']+)'.'([^']+)'\n\ttoColumn: '([^']+)'.'([^']+)'", lines))
        self.assertEqual(pairs, expected)
        self.assertEqual(lines.count("relationship "), len(expected))
        self.assertNotIn("bothDirections", lines)
        self.assertRegex((DEFINITION / "tables" / "Date.tmdl").read_text(), r"dataCategory: Time")
        self.assertNotIn("product_id", (DEFINITION / "tables" / "Account Daily.tmdl").read_text())

    def test_embedded_m_fixtures_match_checked_in_csvs(self):
        text = (DEFINITION / "expressions.tmdl").read_text()
        self.assertIn('expression DataFolder = "" meta', text)
        matches = re.findall(r'ReadFixture\("([a-z_]+)\.csv", \{(.*?)\n\s*\},', text, flags=re.S)
        self.assertEqual({name for name, _ in matches}, set(PUBLIC_FILES))
        for name, chunks in matches:
            with self.subTest(table=name):
                payload = "".join(re.findall(r'"([a-zA-Z0-9+/=]+)"', chunks))
                with (ROOT / "data" / f"{name}.csv").open("rb") as file:
                    self.assertEqual(gzip.decompress(base64.b64decode(payload, validate=True)), file.read())
        for source, table in TABLES.items():
            with self.subTest(partition=table):
                partition = (DEFINITION / "tables" / f"{table}.tmdl").read_text()
                self.assertIn(f"source = {source}_import", partition)
                self.assertIn(f"expression {source}_import =", text)

    def test_visuals_fit_the_canvas_and_registered_resources_resolve(self):
        for report in POWERBI.glob("*.Report"):
            definition = report / "definition"
            resources = read(definition / "report.json")["resourcePackages"]
            [registered] = [p for p in resources if p["type"] == "RegisteredResources"]
            for item in registered["items"]:
                path = report / "StaticResources" / "RegisteredResources" / item["path"]
                self.assertTrue(path.is_file(), path)
                if path.suffix == ".svg":
                    self.assertEqual(ET.parse(path).getroot().tag, "{http://www.w3.org/2000/svg}svg")
            for page_file in (definition / "pages").glob("*/page.json"):
                page = read(page_file)
                self.assertEqual(page["name"], page_file.parent.name)
                visual_paths = list(page_file.parent.glob("visuals/*/visual.json"))
                self.assertGreaterEqual(len(visual_paths), 6)
                orders = set()
                for path in visual_paths:
                    visual = read(path)
                    self.assertEqual(visual["name"], path.parent.name)
                    pos = visual["position"]
                    self.assertGreaterEqual(min(pos["x"], pos["y"]), 0)
                    self.assertLessEqual(pos["x"] + pos["width"], page["width"])
                    self.assertLessEqual(pos["y"] + pos["height"], page["height"])
                    self.assertNotIn(pos["tabOrder"], orders)
                    orders.add(pos["tabOrder"])

    def test_scope_bookmarks_reference_current_pages_and_report_filter(self):
        for report in POWERBI.glob("*.Report"):
            definition = report / "definition"
            folder = definition / "bookmarks"
            page_ids = set(read(definition / "pages" / "pages.json")["pageOrder"])
            [scope_filter] = read(definition / "report.json")["filterConfig"]["filters"]
            bookmarks = {}
            for item in read(folder / "bookmarks.json")["items"]:
                bookmark = read(folder / f"{item['name']}.bookmark.json")
                self.assertEqual(bookmark["name"], item["name"])
                state = bookmark["explorationState"]
                self.assertIn(state["activeSection"], page_ids)
                self.assertEqual(set(state["sections"]), page_ids)
                [scope] = state["filters"]["byExpr"]
                self.assertEqual(scope["name"], scope_filter["name"])
                self.assertEqual(scope["expression"], scope_filter["field"])
                values = scope["filter"]["Where"][0]["Condition"]["In"]["Values"]
                bookmarks[bookmark["displayName"]] = {v[0]["Literal"]["Value"] for v in values}
                for page, page_state in state["sections"].items():
                    for visual in page_state["visualContainers"]:
                        self.assertTrue((definition / "pages" / page / "visuals" / visual / "visual.json").is_file())
            self.assertEqual(bookmarks, {"NovaTech Scope": {"'Prime'", "'Core'"},
                                         "All Brands": {"'Prime'", "'Core'", "'Refer'", "'SkyLink'"}})


if __name__ == "__main__":
    unittest.main()
