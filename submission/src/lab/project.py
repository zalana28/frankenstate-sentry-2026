"""Build an answer-free checker input from the 720 actual Sentry rows."""
from pathlib import Path
import json,sys
def projection(out):
    sys.path.insert(0,str(out))
    import verify720 as v
    v.check_files([out/'sentry-720.jsonl'])
    rows,_=v.merge([out/'sentry-720.jsonl'])
    data,trees,_,_=v.audit(rows)
    assert len(data['roots'])==len(trees)==144 and len(data['observations'])==288
    assert len({r['span']for r in data['observations']})==288
    assert all(x['source']=='sentry'for x in data['roots']+data['observations'])
    s=json.dumps(data,separators=(',',':'))
    assert not any(k in s for k in ('commit_stock','commit_approved','correct','mixed_revisions','unsafe','false_refusal','expected','truth_intersection','<','>'))
    assert s+'\n'==(out/'trace-inputs.json').read_text()
    return s
if __name__=='__main__':projection(Path(__file__).resolve().parents[2]/'evidence')
