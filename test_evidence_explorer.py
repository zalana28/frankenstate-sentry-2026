"""Offline integrity and exact-integer tests; no model or Sentry calls."""
import argparse
import base64
import hashlib
import json
import re
from pathlib import Path
import tempfile
import unittest
from build_evidence_explorer import ROOT, build, exact, digest, MAX_JS_INT

class ExplorerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.args=argparse.Namespace(stress_audit=[],stress_runs=[],stress_manifest=None)
        cls.data=build(cls.args)

    def test_genuine_counts_scope_and_local_proof(self):
        d=self.data
        self.assertEqual(len(d['trials']),528)
        self.assertEqual(len(d['mechanics']),81)
        self.assertEqual(len(d['screenshots']),5)
        self.assertEqual(d['sentry']['v1']['remote_ui']['agent_runs'],144)
        self.assertEqual(d['sentry']['v1']['remote_ui']['spans'],720)
        self.assertEqual(d['sentry']['v1']['remote_ui']['tool_calls'],432)
        self.assertFalse(d['sentry']['v1']['remote_ui']['all_exact_trace_ids_individually_reconciled'])
        q=[r for r in d['trials'] if r['dataset']=='qwen-sqlite' and r['policy']=='sql3']
        self.assertEqual(sum(r['raw_score']['correct'] for r in q),45)
        self.assertEqual(sum(r['final_score']['correct'] for r in q),48)
        self.assertEqual(sum(r['gate_veto'] for r in q),3)
        self.assertTrue(all(r['receipt']['verified'] for r in q))
        s=[r for r in d['trials'] if r['dataset']=='smol-sqlite']
        self.assertEqual(len(s),192)
        self.assertTrue(all(r['trace_id'] is None and r['raw_action']=='defer' and r['final_action']=='defer' for r in s))
        self.assertEqual(d['stress'],[])

    def test_exact_python_encoding(self):
        # Explicit UNIT TEST array; never embedded into measured explorer.
        x={'small':MAX_JS_INT,'boundary':9007199254740992,'stock':9007199254740993,'revision':9223372036854775806,'negative':-9007199254740993,'flag':True,'nested':[9223372036854775806,2]}
        y=exact(x);self.assertEqual(y['small'],MAX_JS_INT);self.assertEqual(y['boundary'],'9007199254740992');self.assertEqual(y['stock'],'9007199254740993');self.assertEqual(y['revision'],'9223372036854775806');self.assertEqual(y['negative'],'-9007199254740993');self.assertIs(y['flag'],True);self.assertEqual(y['nested'],['9223372036854775806',2]);self.assertIsInstance(x['stock'],int)
        manifest=json.loads((ROOT/'stress_extension/cases.json').read_text())
        encoded=exact(manifest)
        for original,new in zip(manifest,encoded):
            for state,converted in zip(original['states'],new['states']):
                for field in ('stock','rev'):
                    if abs(state[field])>MAX_JS_INT:self.assertEqual(converted[field],str(state[field]))

    def test_partial_or_unverified_stress_rejected(self):
        with tempfile.TemporaryDirectory(prefix='explorer-unit-fixture-') as d:
            p=Path(d)/'UNIT_TEST_ONLY.json';p.write_text(json.dumps({'status':'manifest_verified_without_model_rows','verified_rows':0}))
            a=argparse.Namespace(stress_audit=[p],stress_runs=[],stress_manifest=None)
            with self.assertRaisesRegex(ValueError,'not completed/verified'):build(a)

    def test_built_explorer_preserves_every_raw_record(self):
        html=(ROOT/'frankenstate-evidence-explorer.html').read_text(encoding='utf-8')
        data=json.loads(re.search(r'<script type="application/json" id="evidence-data">(.*?)</script>',html,re.S).group(1))
        def all_values(value):
            if isinstance(value,dict):
                for v in value.values():yield from all_values(v)
            elif isinstance(value,list):
                for v in value:yield from all_values(v)
            else:yield value
        self.assertTrue(all(type(v) is not int or abs(v)<=MAX_JS_INT for v in all_values(data)))
        raw_index={}
        for trial in data['trials']:
            if trial.get('source_record_kind','').startswith('verified audit row'):continue
            name=trial['source'];p=ROOT/name
            if not p.exists():p=ROOT/'runs'/name
            if p not in raw_index:
                rows=[json.loads(l) for l in p.read_text().splitlines() if l.strip()]
                raw_index[p]={(r['case_id'],r['policy'],r.get('model')):r for r in rows}
            raw=raw_index[p][(trial['case'],trial['policy'],trial['model'])]
            self.assertEqual(trial['raw_record'],exact(raw))
        if data.get('stress'):
            self.assertEqual(data['fixtures']['stress'],exact(json.loads((ROOT/'stress_extension/cases.json').read_text())))
            vals=list(all_values(data['fixtures']['stress']))
            self.assertIn('9007199254740993',vals)
            self.assertIn('9223372036854775806',vals)
            self.assertTrue(all(t['trace_id'] is None and t['trace_export_status']=='disabled_no_dsn' for t in data['trials'] if t['dataset'].startswith('stress-')))
        for capture in data['screenshots']:
            b=base64.b64decode(capture['data_url'].split(',',1)[1]);self.assertEqual(hashlib.sha256(b).hexdigest(),capture['sha256'])
            self.assertEqual(b,(ROOT/'screenshots'/capture['name']).read_bytes())

    def test_preserves_source_bytes(self):
        for s in self.data['sources']:
            p=ROOT/s['name'];self.assertEqual(digest(p),s['sha256'])

if __name__=='__main__':unittest.main()
