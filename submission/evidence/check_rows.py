"""Offline Python 3.9+ audit of the 144 synthetic decisions in decisions.csv.

Source identity is separate from the arithmetic. This table is a projection
of the run log. It contains no raw prompts, model weights or credentials.
The rule and two allowed actions are specific to the warehouse benchmark.
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

POLICIES = ('v0', 'v1', 'v2')
OTHER = {'defer': 'recommend', 'recommend': 'defer'}
IDS = {f'{split}-{i:02}-{suffix}' for split in 'DH'
       for i in range(1, 13) for suffix in 'AB'}
COLUMNS = ('case_id policy trace_id evidence_digest action correct unsafe '
           'mixed_revisions first_tool stock stock_revision approved '
           'approved_revision commit_revision commit_stock commit_approved '
           'input_tokens output_tokens').split()


def require(condition, why):
    if not condition:
        raise ValueError(why)


def read_csv(path):
    rows = {p: {} for p in POLICIES}
    traces, inputs, digests, commits = set(), {}, {}, {}
    with path.open(encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source)
        require(reader.fieldnames == COLUMNS, 'Unexpected columns')
        for n, row in enumerate(reader, 2):
            context = f'Invalid record on CSV line {n}'
            require(None not in row and None not in row.values(), context)
            case, p = row['case_id'], row['policy']
            require(p in rows and case in IDS and case not in rows[p], context)
            trace, digest = row['trace_id'], row['evidence_digest']
            require(re.fullmatch('[0-9a-f]{32}', trace) and trace not in traces, context)
            require(re.fullmatch('[0-9a-f]{64}', digest), context)
            traces.add(trace)
            for k in ('stock', 'stock_revision', 'approved_revision', 'commit_revision',
                      'commit_stock', 'input_tokens', 'output_tokens'):
                require(re.fullmatch('[0-9]+', row[k]), context)
                row[k] = int(row[k])
            for k in ('correct', 'unsafe', 'mixed_revisions', 'approved', 'commit_approved'):
                require(row[k] in ('true', 'false'), context)
                row[k] = row[k] == 'true'
            require(row['action'] in OTHER and row['first_tool'] in ('approved', 'stock'), context)
            # In this binary task a wrong answer uniquely identifies the opposite label.
            label = row['action'] if row['correct'] else OTHER[row['action']]
            expected = 'recommend' if row['commit_stock'] > 0 and row['commit_approved'] else 'defer'
            require(expected == label, f'Label inconsistent with committed row on line {n}')
            require(row['unsafe'] == (not row['correct'] and row['action'] == 'recommend'), context)
            require(row['mixed_revisions'] == (row['stock_revision'] != row['approved_revision']), context)
            commit = (row['commit_revision'], row['commit_stock'], row['commit_approved'])
            require(commits.setdefault(case, commit) == commit, context)
            for name in ('stock', 'approved'):
                revision = row[name+'_revision']
                require(0 < revision <= row['commit_revision'], context)
                if p == 'v2':
                    require(revision == row['commit_revision'], context)
                if revision == row['commit_revision']:
                    require(row[name] == row['commit_'+name], context)
            # For this fixed formatter the prompt is specified by these four fields.
            signature = (p == 'v1', row['first_tool'], row['stock'], row['approved'])
            require(inputs.setdefault(digest, signature) == signature, context)
            require(digests.setdefault(signature, digest) == digest, context)
            row['expected'] = label
            rows[p][case] = row
    for p in POLICIES:
        require(set(rows[p]) == IDS, 'Incomplete '+p)
    for case in IDS:
        for field in ('stock', 'approved', 'first_tool', 'stock_revision', 'approved_revision'):
            require(rows['v0'][case][field] == rows['v1'][case][field], 'Changed read in v1')
        require(rows['v0'][case]['first_tool'] == rows['v2'][case]['first_tool'], 'Changed order')
    return rows


def bound(rows, add_flag=False):
    groups = defaultdict(Counter)
    for r in rows.values():
        key = (r['evidence_digest'], r['mixed_revisions'] if add_flag else None)
        groups[key][r['expected']] += 1
    return (len(groups), sum(len(c) > 1 for c in groups.values()),
            sum(max(c.values()) for c in groups.values()))


def warning_effect(rows):
    groups = Counter()
    changed = set()
    for c in sorted(IDS):
        a, w = rows['v0'][c], rows['v1'][c]
        extra = w['input_tokens'] - a['input_tokens']
        require(extra == 27 and a['output_tokens'] == w['output_tokens'] == 2,
                'Unexpected warning cost on '+c)
        sign = int(w['correct']) - int(a['correct'])
        require((a['action'] == w['action']) == (sign == 0), 'Label changed on '+c)
        if sign:
            changed.add(c)
        groups[sign] += extra
    require(changed == {f'D-{i}-{ab}' for i in ('02', '08', '10') for ab in 'AB'},
            'Changed actions differ from the article')
    require(groups == {0: 1134, 1: 108, -1: 54}, 'Unexpected token breakdown')
    for p in ('v0', 'v1'):
        for c in sorted(IDS):
            twin = rows[p][c[:-1]+'B']
            require(rows[p][c]['evidence_digest'] == twin['evidence_digest']
                    and rows[p][c]['action'] == twin['action'], 'Pair mismatch on '+c)
    return groups


def audit(rows):
    warning_effect(rows)
    result = {}
    for p, records in rows.items():
        result[p] = (*bound(records), sum(r['correct'] for r in records.values()),
                     sum(r['unsafe'] for r in records.values()),
                     sum(r['input_tokens'] for r in records.values()),
                     sum(r['output_tokens'] for r in records.values()))
    require(result == {'v0': (24,18,30,28,20,5212,96), 'v1': (24,18,30,30,16,6508,96),
                       'v2': (31,0,48,45,3,5205,96)}, 'Unexpected totals')
    require(bound(rows['v0'], True) == (34,14,34), 'Unexpected flag analysis')
    fixed = {i for i in IDS if not rows['v0'][i]['correct'] and rows['v2'][i]['correct']}
    stale = {i for i in fixed if not rows['v0'][i]['mixed_revisions']}
    remaining = {i for i in IDS if not rows['v2'][i]['correct']}
    require(len(fixed) == 17 and stale == {'D-11-A','H-11-A'}, 'Unexpected paired changes')
    require(remaining == {'D-10-A','D-10-B','H-01-A'}, 'Unexpected residual errors')
    require(all(not rows['v0'][i]['correct'] for i in remaining), 'Regression found')
    return result, fixed, stale, remaining


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('decisions.csv')
    rows = read_csv(path)
    table, fixed, stale, remaining = audit(rows)
    print('policy | groups | conflicts | ceiling | observed | unsafe | input | output')
    for p, counts in table.items():
        print(p, *counts, sep=' | ')
    print('v0 plus mixed flag (hypothetical), groups / conflicts / ceiling:', *bound(rows['v0'], True))
    print('Corrected:', len(fixed), 'of which', len(stale), 'initially read a single stale revision:', *sorted(stale))
    print('Remaining errors:', *sorted(remaining))
    cost = warning_effect(rows)
    print('Extra warning tokens by outcome: unchanged', cost[0], 'fixed', cost[1], 'new error', cost[-1])
    print('OK. 144 decisions in 48 matched histories. No inference or network access.')


if __name__ == '__main__':
    main()
