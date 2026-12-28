"""Negative controls on copies of the recorded evidence. No new calls or telemetry."""
import json
from pathlib import Path
from shutil import copytree
import sys
import tempfile
import unittest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from verify import validate
from judge import evaluate


class Evidence(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=copytree(HERE/"data",Path(tmp.name)/"data")

    def edit(self,name,fn):
        path=self.folder/(name+".jsonl")
        rows=list(map(json.loads,path.read_text().splitlines()))
        fn(rows)
        path.write_text("".join(json.dumps(v)+"\n" for v in rows))

    def test_missing_child(self):
        def remove(rows):
            rows.remove(next(r for r in rows if r["span.op"]=="gen_ai.execute_tool"))
        self.edit("spans",remove)
        _,remote=validate(self.folder)
        self.assertFalse(remote["complete"])
        self.assertEqual(len(remote["missing_spans"]),1)

    def test_mismatched_token(self):
        def change(rows):
            chat=next(r for r in rows if r["span.op"]=="gen_ai.chat")
            chat["gen_ai.usage.input_tokens"]+=1
        self.edit("spans",change)
        with self.assertRaisesRegex(ValueError,"remote span value mismatch"):
            validate(self.folder)

    def test_unsealed_receipt(self):
        def change(rows):
            rows[0]["final"]="unknown"
        self.edit("records",change)
        with self.assertRaisesRegex(ValueError,"Unsealed records"):
            evaluate(self.folder)


if __name__=="__main__":
    unittest.main()
