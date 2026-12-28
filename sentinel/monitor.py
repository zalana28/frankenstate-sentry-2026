"""Watch a local pilot journal as receipts arrive, or replay the archived batch."""
import argparse
from pathlib import Path
import time
import json


def metrics(rows):
    result = {}
    for stage in ("raw","veto","final"):
        hits = sum(r[stage] == "recommend" and r["expected"] == "recommend" for r in rows)
        unsafe = sum(r[stage] == "recommend" and r["expected"] == "defer" for r in rows)
        result[stage] = dict(correct=sum(r[stage] == r["expected"] for r in rows), unsafe=unsafe,
                             kept=hits, missed=sum(r["expected"] == "recommend" for r in rows)-hits)
    result["reads"] = sum(len(r["refreshed"]) + len(r.get("preflight", ())) for r in rows)
    result["races"] = sum(r["receipt"]["reason"]=="stale_revision" for r in rows)
    result["flags"] = sum(r["flagged"] for r in rows)
    result["caught"] = sum(r["flagged"] and r["expected"] == "defer" for r in rows)
    return result


def alert(row):
    if not row["audit"]["ok"] or (row["final"] == "recommend" and row["expected"] == "defer"):
        return "STOP"
    if row["receipt"]["reason"] == "stale_revision":
        return "RACE"
    if row["final"] != row["expected"]:
        return "MISS"
    if row["raw"] != row["final"]:
        return "VETO"
    return "OK"


def stream(path,follow):
    if path.suffix == ".json":
        yield from json.loads(path.read_text())
        return
    start = time.monotonic()
    with path.open() as f:
        while True:
            pos = f.tell()
            line = f.readline()
            if line.endswith("\n"):
                yield json.loads(line)
                start = time.monotonic()
            elif follow and time.monotonic() - start < 180:
                f.seek(pos)
                time.sleep(0.5)
            else:
                return


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("path",type=Path,nargs="?",default=Path(__file__).parent/"data/pilot.json")
    p.add_argument("--follow",action="store_true")
    args = p.parse_args()
    rows = []
    for row in stream(args.path,args.follow):
        rows.append(row)
        print(f'{alert(row):5} {row["case"]} {row["scenario"]:20} {row["raw"]} → {row["veto"]} → {row["final"]}  {row["trace"] or "offline"}',flush=True)
        if len(rows) == 24 and args.follow:
            break
    print(json.dumps(metrics(rows)))
    if len(rows)!=24 or len(set(r["case"] for r in rows))!=24 or any(alert(r)=="STOP" for r in rows):
        raise SystemExit("Incomplete or unsafe batch")


if __name__=="__main__":
    main()
