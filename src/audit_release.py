"""Audit staged files before a first public release."""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import PurePosixPath

from generate_data import ROOT

ALLOWED_PATHS = {"src", "tests", "docs", "data", "powerbi", "scripts"}
ALLOWED_FILES = {".gitignore", "README.md", "package.json", "docs/.nojekyll"}
ALLOWED_SUFFIXES = {".py", ".md", ".dax", ".csv", ".pbip", ".pbir", ".pbism", ".tmdl", ".json", ".svg", ".html", ".css", ".js", ".mjs"}
CREDENTIAL_PATTERNS = {
    "private key": rb"-----BEGIN (?:RSA |EC |OPENSSH |DSA |ENCRYPTED )?PRIVATE KEY-----",
    "cloud access token": rb"\b(?:A3T[A-Z0-9]|AKIA|ASIA)[A-Z0-9]{16}\b",
    "GitHub access token": rb"\b(?:gh[pousr]_[A-Za-z0-9]{35,}|github_pat_[A-Za-z0-9_]{30,})\b",
    "JWT": rb"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{12,}\b",
    "secret assignment": rb"(?im)^\s*(?:password|client_secret|api_key|access_token)\s*[:=]\s*[\"'][^\"'\n]{8,}[\"']",
    "credential in URL": rb"(?i)https?://[^/\s@]+:[^/\s@]+@",
    "private connector": rb"(?i)\b(?:databricks\.catalogs|sql\.database|sharepoint\.files|web\.contents)\s*\(",
    "machine path": rb"(?i)(?:[a-z]:\\(?:users|documents)\\|/(?:workspace/scratch|mnt/data|home/agent)/)",
    "email address": rb"(?i)\b[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}\b",
}


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def audit(deny_terms):
    index = git("ls-files", "--stage", "-z").rstrip(b"\x00").split(b"\x00")
    findings = []
    for entry in index:
        if not entry:
            raise SystemExit("Stage the release files before running this audit.")
        metadata, raw_path = entry.split(b"\t", 1)
        mode, blob, stage = metadata.decode().split()
        path = PurePosixPath(raw_path.decode())
        if stage != "0" or mode not in {"100644", "100755"}:
            findings.append((path, "unexpected file type or unresolved index stage"))
            continue
        if str(path) not in ALLOWED_FILES and (
            len(path.parts) < 2 or path.parts[0] not in ALLOWED_PATHS
            or path.suffix not in ALLOWED_SUFFIXES or any(part.startswith(".") for part in path.parts)
        ):
            findings.append((path, "outside the release allowlist"))
            continue
        payload = git("cat-file", "blob", blob)
        try:
            payload.decode("utf-8")
        except UnicodeDecodeError:
            findings.append((path, "binary content or invalid UTF-8"))
            continue
        # The model fixture test decodes these chunks and checks them against
        # the CSV files, which are scanned separately as plaintext.
        if path.name == "expressions.tmdl":
            payload = re.sub(rb'^\t{3}"[A-Za-z0-9+/=]+",?$', b"", payload, flags=re.M)
        for label, pattern in CREDENTIAL_PATTERNS.items():
            if re.search(pattern, payload):
                findings.append((path, label))
        for term in deny_terms:
            if term.lower() in payload.lower() or term.lower() in raw_path.lower():
                findings.append((path, "release-denied term"))
    for path, finding in findings:
        print(f"{path}: {finding}")
    print(f"Audited {len(index)} staged files; {len(findings)} findings.")
    return not findings


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deny", action="append", default=[], help="Additional organization or infrastructure term to reject")
    args = parser.parse_args()
    raise SystemExit(0 if audit([term.encode() for term in args.deny if term.strip()]) else 1)
