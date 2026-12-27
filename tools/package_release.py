#!/usr/bin/env python3
"""Read-only audit / explicit ZIP build for the FRANKENSTATE release.

Never downloads models, sends telemetry, reads unlisted secrets, uses directory
walks, imports research runners, or archives generated private environments.
A complete attempt set is not an all-success or verified cloud-ingestion claim.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys
import zipfile
import zlib

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = ROOT / "tools/release_allowlist.json"
MAX_FILE = 20 * 1024 * 1024
FORBIDDEN_PARTS = {".local-model", ".sentry-deps", ".git", ".venv", "venv", "__pycache__", ".codex", ".ssh", ".config"}
BAD_SUFFIXES = (".gguf", ".pt", ".bin", ".whl", ".db", ".db-wal", ".db-shm", ".sqlite", ".sqlite3", ".sqlite3-wal", ".sqlite3-shm", ".pem", ".key", ".p12", ".pfx", ".pyc", ".log", ".zip", ".tar.gz", ".tgz")
PRIVATE_NAME = re.compile(r"(^|[._-])(credentials?|passwords?|secrets?|auth[_-]?token|api[_-]?key)([._-]|$)", re.I)
SECRET_PATTERNS = {
    "Sentry DSN-like credential URL": re.compile(rb"https?://[A-Za-z0-9_-]{16,}@[A-Za-z0-9.-]+(?::[0-9]+)?/") ,
    "Sentry auth token-like string": re.compile(rb"\b(?:sntrys_|sntryu_)[A-Za-z0-9_-]{20,}"),
    "GitHub token-like string": re.compile(rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})"),
    "API key-like string": re.compile(rb"\bsk-(?:proj-)?[A-Za-z0-9_-]{24,}"),
    "AWS access key-like string": re.compile(rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "private key block": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"),
    "Bearer credential-like string": re.compile(rb"(?i)\bBearer\s+[A-Za-z0-9_./+=-]{32,}"),
}
SECRET_KEYS = {"dsn", "sentry_dsn", "auth_token", "sentry_auth_token", "api_key", "access_token", "refresh_token", "password", "credentials", "private_key", "authorization", "cookie", "session_cookie"}
TEXT_SUFFIXES = {".json", ".jsonl", ".html", ".md", ".txt", ".py", ".sh", ".sha256", ".timestamp_utc"}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_relative(rel: str) -> PurePosixPath:
    if not isinstance(rel, str) or not rel or "\\" in rel or "\x00" in rel:
        raise ValueError("invalid allowlist path")
    p = PurePosixPath(rel)
    if p.is_absolute() or str(p) != rel or any(x in {"", ".", ".."} for x in p.parts):
        raise ValueError("non-canonical allowlist path")
    if any(x in FORBIDDEN_PARTS or x == ".env" or x.startswith(".env.") or PRIVATE_NAME.search(x) for x in p.parts):
        raise ValueError("private/config directory or filename is forbidden")
    if p.name.lower().endswith(BAD_SUFFIXES) or p.name.lower() in {".sentryclirc", ".netrc", ".pypirc"}:
        raise ValueError("forbidden file type or config")
    return p


def read_listed(rel: str) -> bytes:
    p = safe_relative(rel)
    here = ROOT
    for x in p.parts:
        here = here / x
        if stat.S_ISLNK(here.lstat().st_mode):
            raise ValueError("symlink in allowlist path")
    meta = here.lstat()
    if not stat.S_ISREG(meta.st_mode) or meta.st_size > MAX_FILE:
        raise ValueError("not regular or file exceeds release cap")
    return here.read_bytes()


def check_secrets(rel: str, data: bytes) -> None:
    # Heuristics only. Images are not inspected by this checker.
    if Path(rel).suffix not in TEXT_SUFFIXES and rel != ".gitignore":
        return
    for category, pattern in SECRET_PATTERNS.items():
        # Exclude our own *regex pattern source*, but do not exempt other files.
        if rel == "tools/package_release.py":
            continue
        if pattern.search(data):
            raise ValueError(f"potential secret detected ({category}); inspect privately, do not archive")
    if Path(rel).suffix in {".json", ".jsonl"}:
        def walk(v):
            if isinstance(v, dict):
                for k, val in v.items():
                    if k.lower() in SECRET_KEYS and val not in (None, "", False, "[redacted]", "<redacted>"):
                        raise ValueError("potential populated credential/authorization JSON field")
                    walk(val)
            elif isinstance(v, list):
                for x in v: walk(x)
        if Path(rel).suffix == ".json":
            walk(json.loads(data))
        else:
            for line in data.splitlines():
                if line.strip(): walk(json.loads(line))


def check_attempts(rel, data, spec, issues, statuses):
    rows = [json.loads(line) for line in data.splitlines() if line.strip()]
    if any(not isinstance(r, dict) for r in rows):
        issues.append(f"{rel}: malformed non-object row")
        return
    total = spec["rows"]
    status = {"path": rel, "rows": len(rows), "expected": total, "errors_recorded": sum(bool(x.get("error")) for x in rows)}
    if len(rows) != total:
        issues.append(f"{rel}: incomplete attempt set ({len(rows)}/{total})")
    if spec.get("preflight"):
        if any(r.get("not_benchmark_case") is not True for r in rows):
            issues.append(f"{rel}: preflight rows must be separately classified")
    elif spec.get("mechanics"):
        ids = [r.get("run_id") for r in rows]
        if len(set(ids)) != len(ids) or None in ids:
            issues.append(f"{rel}: duplicate/missing mechanics run ID")
        status["trial_status_counts"] = dict(Counter(str(r.get("status")) for r in rows))
    else:
        ids = [(r.get("case_id"), r.get("policy")) for r in rows]
        if len(set(ids)) != len(ids) or any(c is None or p not in spec["policies"] for c, p in ids):
            issues.append(f"{rel}: missing/duplicate/unexpected case-policy identity")
        counts = Counter(p for _, p in ids)
        if len(rows) == total and any(counts[p] != spec["cases"] for p in spec["policies"]):
            issues.append(f"{rel}: incorrect policy coverage")
        if any(r.get("unit_test_only") is not False or r.get("model") != spec["model"] for r in rows):
            issues.append(f"{rel}: non-empirical row or unexpected model")
        if len(set(c for c, _ in ids)) != spec["cases"] and len(rows) == total:
            issues.append(f"{rel}: unexpected distinct case count")
        status["policies"] = dict(counts)
        status["trace_export_status_counts"] = dict(Counter(str(r.get("trace_export_status")) for r in rows))
    statuses.append(status)


def check_freezes(config, contents, issues, skipped):
    external = config["excluded_external_artifacts"]
    for rel, base in config["freeze_manifests"]:
        if rel not in contents: continue
        for i, line in enumerate(contents[rel].decode("utf-8").splitlines(), 1):
            match = re.fullmatch(r"([0-9a-f]{64})\s+(.+)", line)
            if not match: continue
            wanted, sub = match.groups()
            name = (PurePosixPath(base) / sub).as_posix()
            if name in external:
                if wanted != external[name]: issues.append(f"{rel}:{i}: external artifact digest disagrees")
                skipped.add(name)
            elif name not in contents:
                issues.append(f"{rel}:{i}: freeze path is absent from allowlist")
            elif digest(contents[name]) != wanted:
                issues.append(f"{rel}:{i}: source/config digest mismatch for {name}")


def check_package(reviewed_media=False, reviewed_results=False):
    config = json.loads(read_listed("tools/release_allowlist.json"))
    if config.get("format_version") != 1 or config.get("archive_root") != "FRANKENSTATE":
        raise ValueError("unexpected package manifest format")
    selected = list(config["required_paths"])
    if reviewed_media: selected += config["reviewed_media_paths"]
    if reviewed_results:
        for rel in config["optional_reviewed_result_paths"]:
            safe_relative(rel)
            if (ROOT / rel).exists(): selected.append(rel)
    issues, statuses, skipped = [], [], set()
    if len(set(selected)) != len(selected): issues.append("duplicate paths in release manifest")
    contents = {}
    for rel in sorted(set(selected)):
        try:
            data = read_listed(rel)
            check_secrets(rel, data)
            contents[rel] = data
        except (OSError, ValueError, TypeError, UnicodeError) as e:
            # Never echo raw data or error bodies potentially containing secrets.
            msg = str(e) if isinstance(e, ValueError) and str(e).startswith(("potential ", "private/", "forbidden ", "not regular", "symlink", "invalid allowlist", "non-canonical")) else type(e).__name__
            issues.append(f"{rel}: {msg}")
    for rel, spec in config["complete_attempts"].items():
        if rel not in contents: continue
        try: check_attempts(rel, contents[rel], spec, issues, statuses)
        except (KeyError, TypeError, ValueError): issues.append(f"{rel}: malformed result schema")
    check_freezes(config, contents, issues, skipped)
    for rel, expected in config.get("evidence_sha256", {}).items():
        if rel not in contents or digest(contents[rel]) != expected:
            issues.append(f"{rel}: finalized evidence digest mismatch or file absent")
    if reviewed_media:
        for rel, expected in config.get("reviewed_evidence_sha256", {}).items():
            if rel not in contents or digest(contents[rel]) != expected:
                issues.append(f"{rel}: reviewed media digest mismatch or file absent")
    try:
        reference = {json.loads(line)["case_id"] for line in contents["runs/full.jsonl"].splitlines() if line.strip()}
        for rel in ("runs/sqlite-full-qwen.jsonl", "runs/sqlite-full-smollm2-local.jsonl"):
            if rel in contents:
                other = {json.loads(line)["case_id"] for line in contents[rel].splitlines() if line.strip()}
                if other != reference:
                    issues.append(f"{rel}: case ID set does not match original frozen experiment")
    except (KeyError, TypeError, ValueError):
        issues.append("could not compare registered case IDs across model experiments")
    if reviewed_media and "screenshots/SHA256SUMS.txt" in contents:
        for line in contents["screenshots/SHA256SUMS.txt"].decode().splitlines():
            m = re.fullmatch(r"([0-9a-f]{64})\s+(.+)", line)
            if m:
                expected, filename = m.groups()
                path = filename if filename.startswith("screenshots/") else "screenshots/" + filename
                if path not in contents or digest(contents[path]) != expected:
                    issues.append("reviewed screenshot checksum mismatch or missing capture")
    # Estimate compressed content in memory; this does not construct an archive.
    uncompressed = sum(len(v) for v in contents.values())
    compressed = sum(len(zlib.compress(v, 9)) + 160 + len(k)*2 for k, v in contents.items())
    report = {"release_ready": not issues, "files_checked": len(contents), "files_requested": len(selected),
              "bytes_uncompressed": uncompressed, "estimated_zip_bytes": compressed,
              "attempt_sets": statuses, "external_weights_and_runtime_excluded": sorted(skipped),
              "reviewed_media_included": reviewed_media, "reviewed_optional_results_included": reviewed_results,
              "issues": issues, "note": "Complete attempts and local data only; no cloud-ingestion verdict or image redaction guarantee."}
    return config, contents, report


def zip_bytes(z, rel, data, root):
    info = zipfile.ZipInfo(f"{root}/{rel}", date_time=(2026, 12, 27, 0, 0, 0))
    info.create_system = 3
    mode = 0o755 if rel.endswith(".sh") else 0o644
    info.external_attr = (stat.S_IFREG | mode) << 16
    info.compress_type = zipfile.ZIP_DEFLATED
    z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def build_archive(output, root, contents):
    if output.suffix.lower() != ".zip": raise ValueError("output must be a new .zip file")
    if output.exists() or output.is_symlink(): raise FileExistsError("refusing to overwrite output")
    manifest = "".join(f"{digest(contents[p])}  {p}\n" for p in sorted(contents)).encode()
    data = dict(contents, **{"PACKAGE_SHA256SUMS.txt": manifest})
    opened = False
    try:
        with output.open("xb") as f:
            opened = True
            with zipfile.ZipFile(f, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
                for rel in sorted(data): zip_bytes(z, rel, data[rel], root)
        with zipfile.ZipFile(output) as z:
            expected = {f"{root}/{rel}" for rel in data}
            if set(z.namelist()) != expected or len(z.namelist()) != len(expected) or z.testzip() is not None:
                raise ValueError("ZIP verify failed")
            if any(z.read(f"{root}/{rel}") != v for rel, v in data.items()):
                raise ValueError("ZIP bytes differ from audited snapshot")
    except BaseException:
        if opened and output.exists(): output.unlink()
        raise
    return {"archive": output.name, "bytes": output.stat().st_size, "sha256": digest(output.read_bytes())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="read-only check; never writes archive")
    mode.add_argument("--build", action="store_true", help="write new ZIP only if every release check passes")
    parser.add_argument("--output", type=Path, help="new ZIP path, only with --build")
    parser.add_argument("--reviewed-media", action="store_true", help="assert you have reviewed listed captures for the intended audience")
    parser.add_argument("--reviewed-results", action="store_true", help="include only existing explicitly allowed reviewed optional results")
    args = parser.parse_args()
    if args.build != (args.output is not None): parser.error("--output is required only for --build")
    config, contents, report = check_package(args.reviewed_media, args.reviewed_results)
    print(json.dumps(report, indent=2, sort_keys=True))
    if not report["release_ready"]: return 2
    if args.build:
        print(json.dumps(build_archive(args.output, config["archive_root"], contents), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
