"""Draw the prospective challenge once. No policy, oracle scores or inference here."""
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
import platform
import random
import secrets
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
BASE="2c618ecc5ce9c9af5ed3d5e111f6fed320e931a4"
FAMILIES=("restock","permission","split","verification","late","retry")
PINNED=("experiment/agent.py","experiment/model.py","sentinel/guard.py","sentinel/pilot.py",
        "sentinel/research.py","sentinel/preflight.py","sentinel/telemetry.py","sentinel/confirm/run.py",
        "sentinel/schedules.json")
TEST_FILES=("design.py","run.py","judge.py","PROTOCOL.md")
RUNTIME={"seed":42,"max_tokens":12,"threads":4,"temperature":0,"top_p":1,"cache_prompt":False,
         "model":"Qwen2.5-1.5B-Instruct-Q4_K_M","n_gpu_layers":0,"context":4096}
WEIGHT="6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"


def insist(ok, label):
    if not ok:
        raise ValueError(label)


def digest(path):
    with open(path,"rb") as f:
        return __import__("hashlib").file_digest(f,"sha256").hexdigest()


def dump(data):
    return json.dumps(data,sort_keys=True,separators=(",",":"))+"\n"


def code(row):
    return 2*int(row[0]>0)+int(row[1])


def signature(r):
    return tuple(tuple(map(code,r[k])) for k in ("initial","between","before","after","late"))


def prior():
    out=set()
    for _,_,a,b,c,d in json.loads((HERE.parent/"schedules.json").read_text()):
        out.add(((code(a),),(code(b),) if b else (),(code(c),) if c else (),tuple(map(code,d)),()))
    return out


def paths(family,first,eligible):
    # State codes 0 = neither, 1 = permission only, 2 = availability only, 3 = both.
    # Windows: seed, between tool reads, after proposal, before write, after retry read.
    states=range(4)
    def emit(a,b=None,c=None,d=(),e=None):
        return ((a,), (b,) if b is not None else (), (c,) if c is not None else (),
                tuple(d), (e,) if e is not None else ())
    if family in ("restock","permission"):
        # Restore one missing fact, or both, between reads. An independent later
        # revision can revoke eligibility or preserve it with a fresh stamp.
        starts=(1,0) if family=="restock" else (2,0)
        for start in starts:
            if eligible:
                yield emit(start,3)
                yield emit(start,3,3)
                yield emit(start,3,None,(3,))
                for v in range(3):
                    yield emit(start,3,None,(v,3))
            else:
                for v in range(3):
                    yield emit(start,3,v)
                    yield emit(start,3,None,(v,))
    elif family=="split":
        a,b=(2,1) if first=="stock" else (1,2)
        # Neither initial revision qualifies. Some orders become eligible later.
        for c in (None,0,1,2,3):
            for d in [(),(3,),(0,),(1,),(2,)]:
                if ((d[-1] if d else c if c is not None else b)==3)==eligible:
                    yield emit(a,b,c,d)
    elif family=="verification":
        # This family changes the record after inference without a later race.
        for a in states:
            for b in (None,*states):
                for c in states:
                    if (c==3)==eligible:
                        yield emit(a,b,c)
    elif family=="late":
        # The state qualifies during verification. It changes before the first write.
        for a,b in [(3,None),(3,3),(2,3),(1,3),(0,3)]:
            for v in range(3):
                if eligible:
                    yield emit(a,b,None,(v,3))
                else:
                    yield emit(a,b,None,(v,))
                    yield emit(a,b,None,(3,v))
                    yield emit(a,b,None,(v,3,v))
    elif family=="retry":
        # A qualifying verification is followed by a stale write and a fresh
        # revision after the retry observation, even on matching field values.
        for a,b in [(3,None),(3,3),(2,3),(1,3)]:
            for d,e in product(states,repeat=2):
                if (e==3)==eligible:
                    yield emit(a,b,None,(d,),e)


def generate(seed):
    rng=random.Random(seed)
    used=prior()
    rows=[]
    for family in FAMILIES:
        strata=list(product(("warehouse","booking"),("stock","approved"),(False,True)))
        rng.shuffle(strata)
        for i,(domain,first,eligible) in enumerate(strata):
            options=[s for s in paths(family,first,eligible) if s not in used]
            insist(options,"No distinct path in stratum")
            path=rng.choice(options)
            used.add(path)
            def expand(v):
                return [rng.randint(1,97) if v&2 else 0,bool(v&1)]
            timeline={k:[expand(v) for v in seq] for k,seq in
                      zip(("initial","between","before","after","late"),path)}
            rows.append(dict(family=family,domain=domain,first=first,
                             order="AB" if i%2==0 else "BA",**timeline))
    rng.shuffle(rows)
    for i,row in enumerate(rows,49):
        row["case"]=f"S-{i:03}"
    check_design(rows)
    return rows


def check_design(rows):
    keys={signature(r) for r in rows}
    insist(len(rows)==len(keys)==len({r["case"] for r in rows})==48,"Duplicates")
    insist(keys.isdisjoint(prior()),"Previously seen schedule")
    for name in FAMILIES:
        group=[r for r in rows if r["family"]==name]
        last=lambda r: next(r[k][-1] for k in ("late","after","before","between","initial") if r[k])
        strata={(r["domain"],r["first"],code(last(r))==3) for r in group}
        insist(len(strata)==len(group)==8 and Counter(r["order"] for r in group)=={"AB":4,"BA":4},name)


def pinned():
    return {f:digest(ROOT/f) for f in (*PINNED,*("sentinel/holdout/"+f for f in TEST_FILES))}


def load():
    m=json.loads((HERE/"lock.json").read_text())
    insist(m["hashes"]==pinned() and m["base"]==BASE and m["runtime"]==RUNTIME,"Frozen files changed")
    insist(m["manifest"]==digest(HERE/"manifest.json"),"Changed manifest")
    rows=json.loads((HERE/"manifest.json").read_text())
    insist(generate(m["seed"])==rows,"Draw differs from seed")
    return rows,m


def environment():
    import sentry_sdk
    return {"weights":digest(os.environ["FRANKENSTATE_MODEL_PATH"]),
            "server":digest(os.environ["FRANKENSTATE_LLAMA_SERVER_BIN"]),
            "python":platform.python_version(),"sentry_sdk":sentry_sdk.VERSION}


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT).decode().strip()


def seal():
    insist(not git("status","--porcelain"),"Commit protocol and start clean")
    insist(not git("diff",BASE,"HEAD","--",*PINNED),"Policy or prompt changed")
    env=environment()
    insist(env["weights"]==WEIGHT and env["sentry_sdk"]=="3.1.0","Runtime mismatch")
    insist(not (HERE/"lock.json").exists() and not (HERE/"manifest.json").exists(),"Already drawn")
    seed=secrets.token_hex(16)
    cases=generate(seed)
    with (HERE/"manifest.json").open("x") as f:
        f.write(json.dumps(cases,sort_keys=True,indent=2)+"\n")
    meta=dict(base=BASE,protocol_commit=git("rev-parse","HEAD"),hashes=pinned(),seed=seed,
              generated_at=datetime.now(timezone.utc).isoformat(),runtime=RUNTIME,environment=env,
              manifest=digest(HERE/"manifest.json"))
    with (HERE/"lock.json").open("x") as f:
        f.write(json.dumps(meta,sort_keys=True,indent=2)+"\n")
    print("48 structurally distinct cases, no archived signatures. Manifest",meta["manifest"])


if __name__=="__main__":
    if sys.argv[1:]==["--seal"]:
        seal()
    else:
        print(len(load()[0]),"verified schedules")
