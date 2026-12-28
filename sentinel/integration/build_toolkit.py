"""Build the small standalone ZIP from the same guard and SDK adapter as the pilot."""
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent


def build():
    files = {name: (HERE / name).read_bytes()
             for name in ("README.md", "demo.py", "test_demo.py", "replay.jsonl")}
    files["review.cjs"] = (b'"use strict";\n' + (HERE.parent/"adopt/inspect.js").read_bytes()
                           + b"\n" + (HERE/"review.cjs.in").read_bytes())
    files["sentinel/__init__.py"] = b""
    for name in ("guard.py", "test_guard.py", "telemetry.py", "preflight.py", "test_preflight.py"):
        files["sentinel/" + name] = (HERE.parent / name).read_bytes()
    with ZipFile(HERE / "Toolkit.zip", "w") as archive:
        for name, payload in sorted(files.items()):
            info = ZipInfo("Toolkit/" + name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, payload, compress_type=ZIP_DEFLATED)


if __name__ == "__main__":
    build()
