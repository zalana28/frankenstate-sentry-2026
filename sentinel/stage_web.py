"""Make a separate local static bundle. No upload and no repository visibility changes."""
from pathlib import Path
from hashlib import sha256
import re
import sys
import zipfile
from package import add
from check_package import Assets, scan

PAGES={"Preview.html","Recovery.html","Try.html","DecisionLab.html","Pilot.html","Sentinel.html"}
EXTRAS={"Frankenstate.mp4","Frankenstate.vtt","Intro.mp4","Intro.vtt","Poster.png","Cover.png",
        "Sentry-dashboard.json","Toolkit.zip","Evidence-kit.zip","Sentinel-kit.zip"}
STILLS={"S-036-before.png","S-036-after.png","S-036-value.png","S-036-before-timing.png",
        "S-036-after-timing.png","S-048.png","S-033.png","Decision-reliability.png",
        "frankenstate-D-01-roots.png","frankenstate-D-01-B-reads.png","frankenstate-model-token-proof.jpg"}
FILES=PAGES|EXTRAS|{"screenshots/"+x for x in STILLS}


def build(folder, dest):
    sums={k:h for h,k in (line.split("  ",1) for line in (folder/"SHA256SUMS").read_text().splitlines())}
    page=(folder/"DEV.md").read_text()
    assert page.count("published: false")==1
    refs=[v for v in re.findall(r"\]\(([^)]+)\)",page) if not v.startswith("https://")]
    assert len(refs)==len(set(refs))==28
    for name in PAGES:
        links=Assets((folder/name).read_text()).urls
        refs.extend(v for v in links if not v.startswith(("#","https://","data:")))
    assert set(v.split("#")[0] for v in refs)<=FILES
    with zipfile.ZipFile(dest,'w') as z:
        for name in sorted(FILES):
            data=(folder/name).read_bytes()
            if sums.get(name)!=sha256(data).hexdigest():
                raise ValueError("Unverified file "+name)
            add(z,name,data)
            if name=="Preview.html":
                add(z,"index.html",data)
    scan(dest.read_bytes())
    print("Local static bundle only.",len(FILES)+1,"files.",dest)


if __name__=="__main__":
    base=Path(sys.argv[1]).resolve()
    build(base/"Frankenstate-Sentinel",base/"Frankenstate-Sentinel-Web.zip")
