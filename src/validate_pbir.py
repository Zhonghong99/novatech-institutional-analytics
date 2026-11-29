"""Validate schema-bearing Power BI project JSON using Microsoft's public schemas."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

from generate_data import ROOT

SCHEMA_PREFIX = "https://developer.microsoft.com/json-schemas/"


def validate(project, schema_root=None):
    try:
        from jsonschema import Draft7Validator
        from referencing import Registry, Resource
    except ImportError as error:
        raise SystemExit("Install the optional validator with python -m pip install jsonschema") from error

    cache = {}

    def resource(uri):
        if not uri.startswith(SCHEMA_PREFIX):
            raise ValueError(f"Unexpected schema location: {uri}")
        if uri not in cache:
            if schema_root is None:
                with urlopen(uri, timeout=20) as response:
                    raw = response.read()
            else:
                raw = (schema_root / uri.removeprefix(SCHEMA_PREFIX)).read_bytes()
            cache[uri] = Resource.from_contents(json.loads(raw))
        return cache[uri]

    registry = Registry(retrieve=resource)
    passed, failed = Counter(), 0
    for path in sorted(project.rglob("*")):
        if path.suffix not in {".json", ".pbip", ".pbir", ".pbism"} or ".pbi" in path.parts:
            continue
        instance = json.loads(path.read_text(encoding="utf-8"))
        uri = instance.get("$schema")
        if not uri:
            continue
        errors = list(Draft7Validator(resource(uri).contents, registry=registry).iter_errors(instance))
        if errors:
            failed += 1
            for error in errors:
                print(f"{path.relative_to(project)} {error.json_path} {error.message}")
        else:
            passed[uri.split("/")[-3]] += 1
    if not passed and not failed:
        raise SystemExit(f"No schema-bearing Power BI files found in {project}")
    for kind, count in sorted(passed.items()):
        print(f"{kind}: {count} valid")
    print(f"Validated {sum(passed.values()) + failed} files, {failed} invalid.")
    return failed == 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, default=ROOT / "powerbi")
    parser.add_argument("--schema-root", type=Path, help="Optional local checkout of microsoft/json-schemas")
    args = parser.parse_args()
    raise SystemExit(0 if validate(args.project, args.schema_root) else 1)
