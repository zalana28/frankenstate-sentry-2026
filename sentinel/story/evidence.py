"""Validate the source identifiers and publish exact rectangular excerpts of native captures."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

STORY = Path(__file__).resolve().parent
DATA = STORY.parent/"confirm"
# Origin and extent in the original 2880 × 1800 viewport. Only the crop is applied.
CROPS = {
    "S-036-before": ("pre", 560, 516, 1144, 496, "verified", "S-036", "2e8161684b074266972c1814ab4ebe1e"),
    "S-036-after": ("post", 560, 516, 1144, 496, "current", "S-036", "2eb2f316457a42aba176bcbe956d7ce8"),
    "S-036-before-timing": ("pre", 560, 516, 2296, 496, "verified", "S-036", "2e8161684b074266972c1814ab4ebe1e"),
    "S-036-after-timing": ("post", 560, 516, 2296, 496, "current", "S-036", "2eb2f316457a42aba176bcbe956d7ce8"),
    "S-036-value": ("filtered", 1958, 530, 886, 954, "current", "S-036", "2eb2f316457a42aba176bcbe956d7ce8"),
    "S-048": ("seat", 560, 516, 1144, 496, "current", "S-048", "2c7d8a8fb923486680ddbec143eecc1e"),
    "S-033": ("lost", 560, 516, 1144, 544, "current", "S-033", "4f79f830fa2b464eba62820b09ffd202"),
    "Decision-reliability": ("dash", 522, 434, 2208, 1036, "current", None, None),
}

def build(folder):
    folder.mkdir(exist_ok=True, parents=True)
    info = {}
    for name,(src,x,y,w,h,batch,case,trace) in CROPS.items():
        raw=STORY/"native"/(src+".jpg")
        out=folder/(name+".png")
        if case:
            rows=[s for s in map(json.loads,(DATA/batch/"spans.jsonl").read_text().splitlines())
                  if s["frankenstate.case_id"]==case]
            assert {s["trace"] for s in rows}=={trace}
            assert len(rows)==(10 if case=="S-033" else 9)
            if src=="filtered":
                [read]=[s for s in rows if s["id"]=="9e801e3a41180e29"]
                assert read["frankenstate.observed_revision"]==2 and read["frankenstate.tool_value"]==3
        else:
            widgets=json.loads((DATA/batch/"dashboard.json").read_text())["widgets"]
            assert [w["data"]["value"] for w in widgets[:6]]==[24,12,0,6,2,8]
        subprocess.run(["ffmpeg","-v","error","-xerror","-y","-i",str(raw),"-vf",
                        f"crop={w}:{h}:{x}:{y}:exact=1,format=rgb24","-frames:v","1",
                        "-map_metadata","-1",str(out)],check=True)
        info[name]=dict(file=raw.name,sha256=sha256(raw.read_bytes()).hexdigest(),
                        rect=[x,y,w,h],case=case,trace=trace,run="confirm-02" if batch=="verified" else "confirm-03")
    return info

if __name__=="__main__":
    result=build(Path(sys.argv[1]))
    print(json.dumps(result,indent=2))
