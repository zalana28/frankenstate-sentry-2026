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
    paths+=["sentinel/"+k for k in ("pilot.py","guard.py","preflight.py","test_preflight.py","research.py","telemetry.py","monitor.py","audit_export.py",
                    "verify_pilot.py","schedules.json","pilot.sha256","test_guard.py","test_research.py",
                    "test_pilot.py","PLANS.md","GUARD.md","RESEARCH.md","TELEMETRY.md","test_telemetry.py")]
    paths+=["sentinel/data/"+k for k in ["pilot.json","research.json","logs.jsonl","trace-index.json",
                                        "sentry-pilot.jsonl","diagnosis.json"]]
    paths+=["sentinel/confirm/"+k for k in ("__init__.py","run.py","evaluate.py","history.py","check.py",
                                          "README.md","test_confirm.py","measured/pilot.json","measured/logs.jsonl",
                                          "measured/trace-index.json","measured/spans.jsonl")]
    paths+=["sentinel/confirm/delivery.py","sentinel/confirm/timing.py","sentinel/confirm/control.py"]
    paths+=["sentinel/confirm/"+k for k in ("retry_race.py","retry-race.json","race-plan.json")]
    paths+=["sentinel/confirm/current/"+k for k in ("control.json","pilot.json","trace-index.json","logs.jsonl","spans.jsonl",
                                                    "dashboard.json")]
    paths+=["sentinel/confirm/verified/"+k for k in ("pilot.json","trace-index.json","logs.jsonl","spans.jsonl",
                                                      "outcomes.json","dashboard.json")]
    paths+=["sentinel/holdout/"+k for k in ("design.py","run.py","judge.py","verify.py","test_evidence.py","PROTOCOL.md",
                "manifest.json","lock.json","data/records.jsonl","data/sdk.json","data/spans.jsonl","data/logs.jsonl")]
    with zipfile.ZipFile(out/"Sentinel-kit.zip","w") as z:
        add(z,"README.md",(HERE/"KIT.md").read_bytes())
        for f in sorted(paths):
            add(z,f,(ROOT/f).read_bytes())


def assemble(out):
    for script in ("ui/build.py","adopt/build.py","integration/build_toolkit.py","build_pilot.py","verify_pilot.py"):
        subprocess.run([sys.executable,"-B",str(HERE/script)],check=True,stdout=subprocess.DEVNULL)
    for name in ("DecisionLab.html","Evidence-kit.zip"):
        shutil.copyfile(OLD/name,out/name)
    subprocess.run([sys.executable,"-B",str(HERE/"final/results.py"),str(out)],check=True)
    for name in ("frankenstate-D-01-roots.png","frankenstate-D-01-B-reads.png","frankenstate-model-token-proof.jpg"):
        shutil.copyfile(OLD/"screenshots"/name,out/"screenshots"/name)
    for name in ("Intro.mp4","Intro.vtt","DEV.md","Frankenstate.mp4","Frankenstate.vtt","Walkthrough.md","Cover.png","Poster.png"):
        shutil.copyfile(HERE/"story"/name,out/name)
    for name in ("Sentinel.html","Pilot.html"):
        shutil.copyfile(HERE/"ui"/name,out/name)
    shutil.copyfile(HERE/"adopt/Try.html",out/"Try.html")
    shutil.copyfile(HERE/"integration/Toolkit.zip",out/"Toolkit.zip")
    text=["# A decision that expired\n"]
    for cue in (out/"Intro.vtt").read_text().strip().split("\n\n")[1:]:
        _,t,*lines=cue.splitlines()
        text.append("**"+t[3:10]+"** "+" ".join(lines)+"\n")
    (out/"Intro.md").write_text("\n".join(text))
    helper=(OLD/"prepare-dev.py").read_text().replace("!=18","!=29")
    (out/"prepare-dev.py").write_text(helper)
    kit(out)
    subprocess.run([sys.executable,"-B",str(HERE/"preview.py"),str(out)],check=True)
    (out/"Buka-dulu.txt").write_text("""FRANKENSTATE · Sentinel
Draf privat. Belum diunggah ke DEV. Jangan unggah seluruh folder ini.

1. Buka Preview.html untuk artikel dan video utama 1 menit 58 detik. Transkrip dan teks Inggris tersedia. Tur singkat terpisah berdurasi 38 detik.
2. Di Recovery.html pilih Holdout untuk 48 riwayat baru. Bandingkan ketiga pendekatan dan pilih kasus yang masih gagal. Di Sentinel.html pilih Check approval, Replay, lalu Check stock. Ubah Read budget.
3. Buka DecisionLab.html untuk bukti asli 720 span dan perbandingan kedua prompt.
4. Di Recovery.html pilih Restock dan Seats. Buka Timing untuk membandingkan hasilnya. Pilih See S-036 in Sentry untuk melihat dua waterfall dan nilai alat. Buka Dashboard untuk melihat tangkapan layar asli.
5. Buka Try.html untuk mengecek JSONL lokal. Ekstrak Toolkit.zip dan muat replay.jsonl dari folder Toolkit.
6. Sentinel-kit.zip berisi pemeriksa untuk uji transaksi dan 32 skenario SQLite terpisah. Evidence-kit.zip untuk 720 span awal.

Uji regresi confirm-03 mencatat 24/24 benar dan nol rekomendasi berbahaya pada 24 kasus sintetis. Bandingkan S-036 dan S-048 di bagian Timing. Seluruh 218 span, 30 transaksi dan 24 log cocok dengan Sentry. Di Recovery.html buka bagian "Why did 14 reads disappear?" untuk membandingkan 14 ID yang tidak ditemukan di ekspor lama dengan bukti uji baru. Halaman memuat hasil dari dashboard Sentry privat. Tautan dashboard akun tidak diperlukan untuk mencoba demo.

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
