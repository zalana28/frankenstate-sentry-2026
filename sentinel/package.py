"""Build a single, private offline review ZIP and an extracted review folder."""
from pathlib import Path
from hashlib import sha256
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
OLD=ROOT/"submission/Frankenstate-720"


def add(z,filename,content):
    info=zipfile.ZipInfo(str(filename),(2026,12,27,21,44,0))
    info.external_attr=0o100644 << 16
    z.writestr(info,content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=7)


def kit(out):
    paths=["experiment/agent.py","experiment/model.py","submission/evidence/sentry-720.jsonl",
           "submission/evidence/decisions.csv"]
    paths+=["sentinel/"+k for k in ("pilot.py","guard.py","research.py","telemetry.py","monitor.py","audit_export.py",
                    "verify_pilot.py","schedules.json","pilot.sha256","test_guard.py","test_research.py",
                    "test_pilot.py","PLANS.md","GUARD.md","RESEARCH.md","TELEMETRY.md","test_telemetry.py")]
    paths+=["sentinel/data/"+k for k in ["pilot.json","research.json","logs.jsonl","trace-index.json",
                                        "sentry-pilot.jsonl","diagnosis.json"]]
    with zipfile.ZipFile(out/"Sentinel-kit.zip","w") as z:
        add(z,"README.md",(HERE/"KIT.md").read_bytes())
        for f in sorted(paths):
            add(z,f,(ROOT/f).read_bytes())


def assemble(out):
    for script in ("ui/build.py","build_pilot.py","verify_pilot.py"):
        subprocess.run([sys.executable,"-B",str(HERE/script)],check=True,stdout=subprocess.DEVNULL)
    for name in ("DecisionLab.html","Cover.png","Same-score.png","Frankenstate.mp4","Walkthrough.md","Evidence-kit.zip"):
        shutil.copyfile(OLD/name,out/name)
    shutil.copytree(OLD/"screenshots",out/"screenshots")
    for name in ("Intro.mp4","Intro.vtt","DEV.md"):
        shutil.copyfile(HERE/"story"/name,out/name)
    for name in ("Sentinel.html","Pilot.html"):
        shutil.copyfile(HERE/"ui"/name,out/name)
    text=["# A decision that expired\n"]
    for cue in (out/"Intro.vtt").read_text().strip().split("\n\n")[1:]:
        _,t,*lines=cue.splitlines()
        text.append("**"+t[3:10]+"** "+" ".join(lines)+"\n")
    (out/"Intro.md").write_text("\n".join(text))
    helper=(OLD/"prepare-dev.py").read_text().replace("!=18","!=21")
    (out/"prepare-dev.py").write_text(helper)
    kit(out)
    subprocess.run([sys.executable,"-B",str(HERE/"preview.py"),str(out)],check=True)
    (out/"Buka-dulu.txt").write_text("""FRANKENSTATE · Sentinel
Draf privat. Belum diunggah ke DEV. Jangan unggah seluruh folder ini.

1. Buka Preview.html untuk artikel dan video 38 detik.
2. Di Sentinel.html pilih Check approval, Replay, lalu Check stock. Ubah Read budget.
3. Buka DecisionLab.html untuk bukti asli 720 span dan perbandingan kedua prompt.
4. Di Pilot.html coba Last unit, Restored access lalu Replay one recheck. Lihat Missing spans.
5. Sentinel-kit.zip berisi alat verifikasi pilot. Evidence-kit.zip untuk eksperimen 720 span.

Bukti pilot terpisah. 198 dari 206 span terkonfirmasi. Seluruh 24 log cocok. Empat trace hanya memiliki bukti lokal untuk dua pembacaan pertama masing-masing. Hasil 22/24 adalah simulasi lanjutan. Hasil yang dicatat saat transaksi adalah 20/24.

Publikasi menunggu persetujuan. DEV.md masih menggunakan tautan lokal. Tentukan aset dan ID trace sintetis yang boleh dibagikan. Setelah ada alamat HTTPS untuk aset tersebut, prepare-dev.py dapat membuat salinan draf bertautan lengkap secara lokal. Skrip tidak mengunggah atau menerbitkan apa pun.
""")
    files=sorted(p for p in out.rglob("*") if p.is_file())
    (out/"SHA256SUMS").write_text("".join(f"{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out)}\n" for p in files))


if __name__=="__main__":
    dest=Path(sys.argv[1]).resolve()
    dest.mkdir(exist_ok=True,parents=True)
    folder=dest/"Frankenstate-Sentinel"
    archive=dest/"Frankenstate-Sentinel-Privat.zip"
    with tempfile.TemporaryDirectory() as tmp:
        stage=Path(tmp)
        assemble(stage)
        for f in stage.rglob("*"):
            t=folder/f.relative_to(stage)
            if t.is_file() and f.is_file() and t.read_bytes()!=f.read_bytes():
                old=folder/"SHA256SUMS"
                if f.name!="SHA256SUMS" and (not old.exists() or
                    f"{sha256(t.read_bytes()).hexdigest()}  {f.relative_to(stage)}" not in old.read_text().splitlines()):
                    raise ValueError("An edited file would be replaced. Use a fresh output directory.")
        shutil.copytree(stage,folder,dirs_exist_ok=True)
        with zipfile.ZipFile(archive,"w") as z:
            for f in sorted(stage.rglob("*")):
                if f.is_file():
                    add(z,Path(folder.name)/f.relative_to(stage),f.read_bytes())
    print(archive,archive.stat().st_size)
