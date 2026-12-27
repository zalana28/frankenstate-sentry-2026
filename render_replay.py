#!/usr/bin/env python3
"""Embed real runner JSONL/JSON into a standalone FRANKENSTATE replay HTML.

Usage: python3 render_replay.py runs.jsonl evidence.html
This is a local-format transformation only. It does not synthesize or run data.
"""
import argparse
import json
from pathlib import Path

MARKER = '<script type="application/json" id="embedded-runs">[]</script>'
FIXTURE_MARKER = '<script type="application/json" id="embedded-fixtures">[]</script>'

def load_records(path: Path):
    data = path.read_text(encoding='utf-8-sig').strip()
    if not data:
        return []
    try:
        raw = json.loads(data)
    except json.JSONDecodeError:
        raw = []
        for i, line in enumerate(data.splitlines(), 1):
            if line.strip():
                try:
                    raw.append(json.loads(line))
                except json.JSONDecodeError as exc:
                    raise ValueError(f'Malformed JSONL line {i}: {exc}') from exc
    if isinstance(raw, dict):
        raw = raw.get('runs', [raw])
    if not isinstance(raw, list):
        raise ValueError('Input must be an array of run objects, a run object, or JSONL records')
    for i, record in enumerate(raw, 1):
        if not isinstance(record, dict) or not record.get('case_id') or not record.get('policy'):
            raise ValueError(f'Run {i}: case_id and policy required')
    return raw

def inject_json(html, marker, data):
    if html.count(marker) != 1:
        raise ValueError('Template must contain exactly one expected blank marker')
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    payload = payload.replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    return html.replace(marker, marker.replace('>[]</script>', '>'+payload+'</script>'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('input', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--fixtures', type=Path, help='Optional authored fixture JSON array for the oracle-only history lane')
    p.add_argument('--template', type=Path, default=Path(__file__).with_name('replay.html'))
    args = p.parse_args()
    if args.output.resolve() in {args.input.resolve(), args.template.resolve()}:
        p.error('Refusing to overwrite input or template')
    records = load_records(args.input)
    html = args.template.read_text(encoding='utf-8')
    html = inject_json(html, MARKER, records)
    if args.fixtures:
        if args.output.resolve() == args.fixtures.resolve():
            p.error('Refusing to overwrite fixture manifest')
        fixtures = json.loads(args.fixtures.read_text(encoding='utf-8-sig'))
        if not isinstance(fixtures, list) or any(not isinstance(f, dict) or not f.get('id') or not isinstance(f.get('states'), list) for f in fixtures):
            raise ValueError('Fixture manifest must be an array of cases with id and states')
        html = inject_json(html, FIXTURE_MARKER, fixtures)
    args.output.write_text(html, encoding='utf-8')
    print(f'Embedded {len(records)} recorded run(s) into {args.output.name}.')

if __name__ == '__main__':
    main()
