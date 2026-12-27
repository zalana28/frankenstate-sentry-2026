# Build and test the 720-span edition

Run the commands below from the repository root. The checks use the captured records. They make no new model calls and do not send events to Sentry. Generated copies and test results go to `submission/build/`.

## Original data and experiment

Use Python 3.10+ with the dependency in [requirements-tracing.txt](../../experiment/tools/requirements-tracing.txt) for the real SDK serialization tests. The export checks themselves use the standard library.

```sh
python3 -B submission/src/compile720.py
(
  set -e
  cd experiment
  for suite in . audit sqlite_extension stress_extension
  do
    python3 -B -m unittest discover -s "$suite" -p 'test_*.py' -q
  done
)
```

Each test suite runs separately because the warehouse and stress experiments have different fixture modules. The compiler verifies the original log and each record hash, joins the three exports, and compares the reconstructed JSON and both CSVs byte for byte.

## Demo and article

The checked-in article is [DEV.md](../Frankenstate-720/DEV.md). The demo builds from the evidence directory. To reproduce the HTML previews, use Python with `Markdown==3.11.5`.

```sh
python3 -B submission/src/lab/build.py
python3 -B submission/src/article.py
cmp submission/build/DecisionLab.html submission/Frankenstate-720/DecisionLab.html
cmp submission/build/Preview.html submission/Frankenstate-720/Preview.html
```

## Browser and archive checks

Tested with Playwright 1.66.1 for Python, Chromium, WebKit, Node.js 18+, FFmpeg and shasum. The archive test serves a temporary copy on 127.0.0.1 and closes the server when finished. The optional `FRANKENSTATE_CHROMIUM` and `FRANKENSTATE_WEBKIT` environment variables select existing browser executables.

```sh
python3 -B submission/src/tests/qa720.py
python3 -B submission/src/tests/qa_tour.py
python3 -B submission/src/tests/playback.py
python3 -B submission/src/tests/verify_zip.py
```

To render the short tour again, run `python3 -B submission/src/tests/tour.py`. Its output stays under `submission/build/qa/`.

After changing the article, demo or live loop, run `python3 -B submission/src/pack.py` to rebuild the evidence kit, checksums and ZIP files.
