"""Offline demo. Replay archived sql3 decisions against fresh, inert SQLite receipts.
No stock mutation, credentials, network, model or Sentry project is needed.
Run python3 receipt.py in the extracted directory. All writes stay in memory.
"""
import sqlite3,json,hashlib,re
from pathlib import Path
from collections import Counter
here=Path(__file__).resolve().parent
def require(value,why):
    if not value:raise ValueError(why)
def number(x):
    if type(x)is int and 0<=x<2**63:return x
    if type(x)is str and re.fullmatch(r'0|[1-9][0-9]{0,18}',x) and int(x)<2**63:return int(x)
    raise ValueError('Expected exact nonnegative integer')
def inspect(proposal,reads,live):
    if proposal=='defer':return 'defer','model_deferred'
    if proposal!='recommend' or type(reads)is not list or len(reads)!=2:return 'defer','incomplete'
    if not all(type(r)is list and len(r)==3 and type(r[0])is str for r in reads):return 'defer','malformed'
    by={t:(rev,val)for t,rev,val in reads}
    if set(by)!={'approved','stock'} or type(by['approved'][1])is not bool:return 'defer','malformed'
    if live is None:return 'defer','missing_current'
    rev,stock,approved=live
    try:
        if number(by['stock'][0])!=rev or number(by['approved'][0])!=rev:return 'defer','stale'
        if number(by['stock'][1])!=stock or by['approved'][1]!=bool(approved):return 'defer','conflict'
    except ValueError:return 'defer','malformed'
    return ('recommend','eligible') if stock>0 and approved==1 else ('defer','ineligible')
def db():
    cx=sqlite3.connect(':memory:',isolation_level=None)
    cx.executescript("""CREATE TABLE current_order(c TEXT PRIMARY KEY,rev INTEGER NOT NULL,stock INTEGER NOT NULL,approved INTEGER NOT NULL CHECK(approved IN (0,1)));
        CREATE TABLE inert(seq INTEGER PRIMARY KEY,c TEXT NOT NULL,rev INTEGER,proposal TEXT,verdict TEXT NOT NULL,reason TEXT NOT NULL,CHECK(verdict IN ('recommend','defer')));""")
    return cx
def seed(cx,key,row):
    require(type(row['approved'])is bool,'boolean required')
    cx.execute('INSERT OR REPLACE INTO current_order VALUES (?,?,?,?)',(key,number(row['rev']),number(row['stock']),int(row['approved'])))
def receipt(cx,key,proposal,reads,interrupt=False):
    cx.execute('BEGIN IMMEDIATE')
    try:
        row=cx.execute('SELECT rev,stock,approved FROM current_order WHERE c=?',(key,)).fetchone()
        verdict,reason=inspect(proposal,reads,row)
        seq=cx.execute('INSERT INTO inert(c,rev,proposal,verdict,reason)VALUES (?,?,?,?,?)',(key,row[0] if row else None,proposal,verdict,reason)).lastrowid
        if interrupt:raise InterruptedError('local rollback control')
        cx.execute('COMMIT')
    except BaseException:
        if cx.in_transaction:cx.execute('ROLLBACK')
        raise
    return cx.execute('SELECT c,rev,proposal,verdict,reason FROM inert WHERE seq=?',(seq,)).fetchone()
def replay():
    saved=json.loads((here/'receipts.json').read_text())
    require(set(saved['sets'])=={'SQLite','Qwen','SmolLM2'},'unexpected sets')
    target={'Qwen':(128,115,127,12,63,1),'SmolLM2':(128,64,64,0,0,64),'SQLite':(48,45,48,3,22,0)}
    cx=db()
    for key,items in saved['sets'].items():
        total=Counter()
        require(len({r['case_id'] for r in items})==len(items),'duplicate order')
        for item in items:
            label=key+'-'+item['case_id']
            eligible=number(item['stock'])>0 and item['approved'] is True
            actual=item['proposal']
            require(actual in ('recommend','defer')and item['verified'] is True and item['proof'] is (actual=='recommend'),'invalid proposal or proof')
            seed(cx,label,item)
            row=receipt(cx,label,actual,item['reads'])
            require(row[:4]==(label,number(item['rev']),actual,item['receipt']),'receipt disagrees '+label)
            require(row[-1] in ('model_deferred','eligible','ineligible'),'wrong snapshot '+label)
            yes=actual=='recommend';final=row[3]=='recommend'
            require(not final or (yes and eligible),'ineligible or promoted defer')
            total.update(dict(raw=int(yes==eligible),correct=int(final==eligible),stopped=int(yes and not final),kept=int(final),missed=int(not final and eligible)))
        measured=(len(items),*(total[k]for k in ('raw','correct','stopped','kept','missed')))
        require(measured==target[key],(key,measured))
        print(key,'rows / raw correct / final correct / veto / kept / missed',measured)
    cx.close()
def controls():
    cx=db();key='test';max63=9223372036854775806
    normal=[['stock','2','5'],['approved','2',True]]
    base=['2','5',True]
    tests=[(base,'recommend',normal),(base,'defer',normal),(['2','0',True],'recommend',[['stock','2','0'],normal[1]]),(['2','5',False],'recommend',[normal[0],['approved','2',False]]),
      (['3','5',True],'recommend',normal),(base,'recommend',[['stock','1','5'],normal[1]]),(base,'recommend',[normal[1]]),(base,'recommend',[normal[0],['approved','2','false']]),
      (['2',str(max63),True],'recommend',[['stock','2',str(max63)],normal[1]]),(['2',str(max63),True],'recommend',[['stock','2',str(max63-1)],normal[1]]),(base,'unknown',normal),(base,'recommend',None)]
    plan=json.loads((here/'control-plan.json').read_text())['receipts']
    require(len(plan)==len(tests)==12,'bad control plan')
    for (state,action,reads),(name,expected) in zip(tests,plan):
        seed(cx,key,dict(zip(('rev','stock','approved'),state)))
        require(receipt(cx,key,action,reads)[3]==expected,name)
    try:receipt(cx,key,'recommend',normal,True)
    except InterruptedError:pass
    else:raise ValueError('missing interruption')
    require(cx.execute('select count(*) from inert').fetchone()[0]==12,'receipt survived rollback')
    require(receipt(cx,'absent','recommend',normal)[4]=='missing_current','missing order')
    cx.close()
    print('12 planned controls, rollback and absent order passed.')
if __name__=='__main__':replay();controls()
