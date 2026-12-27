"""Offline Python 3.9+ check. One binary decision per case and policy.

python3 audit_inputs.py
python3 audit_inputs.py --compare my_144_roots.csv

Optional input is an independent projection of the original Explore root
samples. Use unshortened values for these six columns, with or without the
frankenstate. prefix (trace_id may be named trace):
    case_id, policy, trace_id, evidence_digest, action, correct
Only these 144 records are accepted. This verifies equality to the bundled
run log, not how the CSV was obtained. No account, network or inference.
"""
from __future__ import annotations
import argparse
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path
from check_rows import read_csv, audit, require, OTHER

ROOT = Path(__file__).resolve().parent


def boolean(value):
    require(isinstance(value, str) and value.strip().lower() in ('true', 'false'), 'Expected a Boolean')
    return value.strip().lower() == 'true'


def compare_roots(path, rows):
    """Reject omitted, repeated, unmatched or truncated roots, even if aggregate counts agree."""
    seen = set()
    fields = ('case_id', 'policy', 'trace_id', 'evidence_digest', 'action', 'correct')
    with path.open(encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source)
        headers = reader.fieldnames or []
        columns = {}
        for f in fields:
            matches = [h for h in headers if h.strip() in (f, 'frankenstate.'+f)
                       or (f == 'trace_id' and h.strip() == 'trace')]
            require(len(matches) == 1, 'Supply one full '+f+' column')
            columns[f] = matches[0]
        for n, raw in enumerate(reader, 2):
            why = f'Invalid or unmatched root on CSV line {n}'
            require(None not in raw and None not in raw.values(), why)
            item = {field:raw[name].strip() for field, name in columns.items()}
            key = p, cid = item['policy'], item['case_id']
            require(key not in seen and cid in rows.get(p, {}), why)
            item['correct'] = boolean(item['correct'])
            require(all(item[k] == rows[p][cid][k] for k in fields), why)
            seen.add(key)
    require(seen == {(p,c) for p, policy in rows.items() for c in policy}, 'Incomplete root set')
    return len(seen)


def stress_file(path):
    policies = {p:{} for p in ['sql0','sql1','sql2']}
    required = {f'ST-{i:03}-{side}' for i in range(1,65) for side in 'AB'}
    truth = {}
    with path.open(encoding='utf-8-sig', newline='') as src:
        reader = csv.DictReader(src)
        require(reader.fieldnames == 'case_id policy evidence_digest action correct mixed_revisions'.split(), 'Stress columns')
        for n,r in enumerate(reader, 2):
            why = f'Invalid stress row {n}'
            require(None not in r and None not in r.values(), why)
            c,p = r['case_id'], r['policy']
            require(c in required and p in policies and c not in policies[p], why)
            require(re.fullmatch('[a-f0-9]{64}', r['evidence_digest']) and r['action'] in OTHER, why)
            r['correct'] = boolean(r['correct'])
            r['mixed_revisions'] = boolean(r['mixed_revisions'])
            expected = r['action'] if r['correct'] else OTHER[r['action']]
            require(truth.setdefault(c,expected) == expected, why)
            policies[p][c] = r
    require(all(set(data) == required for data in policies.values()), 'Incomplete stress set')
    require(all(not r['mixed_revisions'] for r in policies['sql2'].values()), 'Mixed snapshot')
    return policies


def frontier(records, flag=False):
    """Return the maximum eligible recommendations for each bound on unsafe ones.

    A fixed rule can recommend every member of an input group or defer the
    entire group. Adding a group gains all its eligible members and consumes
    one unit per ineligible member. Each group may be added only once.
    """
    grouped = defaultdict(Counter)
    accepted = unsafe = 0
    for r in records.values():
        act = r['action']
        target = act if r['correct'] else OTHER[act]
        grouped[(r['evidence_digest'], flag and r['mixed_revisions'])][target] += 1
        if act == 'recommend':
            accepted += int(r['correct'])
            unsafe += int(not r['correct'])
    total = sum(x['recommend'] for x in grouped.values())
    negatives = len(records)-total
    best = [0]*(negatives+1)
    for counts in grouped.values():
        cost, gain = counts['defer'], counts['recommend']
        prior = best.copy()
        for cap in range(cost, negatives+1):
            best[cap] = max(prior[cap], prior[cap-cost]+gain)
    ceiling = sum(max(x.values()) for x in grouped.values())
    min_risk = sum(x['defer'] for x in grouped.values() if x['recommend'] > x['defer'])
    require(ceiling == max(negatives-i+v for i,v in enumerate(best)), 'Score disagreement')
    require(ceiling == negatives-min_risk+best[min_risk], 'Tie-break disagreement')
    require(best[0] == sum(x['recommend'] for x in grouped.values() if not x['defer']), 'Zero-risk disagreement')
    require(best[-1] == total and best == sorted(best), 'Invalid frontier')
    return dict(groups=len(grouped), eligible=total, ineligible=negatives, ceiling=ceiling,
                risk_at_ceiling=min_risk, best=best,
                observed=None if flag else [accepted,unsafe])


def main():
    parser=argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--compare', type=Path)
    opts=parser.parse_args()
    initial=read_csv(ROOT/'decisions.csv')
    audit(initial)
    if opts.compare:
        print(compare_roots(opts.compare,initial), 'matching root records from the supplied CSV.')
    stress=stress_file(ROOT/'stress-decisions.csv')
    print('Input | Max score | Min unsafe at max | Eligible at zero unsafe | Observed eligible / unsafe')
    for data in [initial,stress]:
        for p,runs in data.items():
            for flag in ([False,True] if p.endswith('0') else [False]):
                z=frontier(runs,flag)
                label=p+(' + mixed bit' if flag else '')
                print(label, str(z['ceiling'])+'/'+str(len(runs)),z['risk_at_ceiling'],
                      str(z['best'][0])+'/'+str(z['eligible']),
                      'unmeasured' if flag else ' / '.join(map(str,z['observed'])),sep=' | ')
    print('Bounds use hindsight on each synthetic sample. The SQLite write guard is outside this comparison.')


if __name__=='__main__':
    main()
