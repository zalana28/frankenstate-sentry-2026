"""Copy the live loop into the evidence kit, then rebuild the checksums and three ZIP files."""
from hashlib import sha256
from pathlib import Path
import shutil,zipfile
base=Path(__file__).resolve().parents[1]
pack,kit,exp=base/'Frankenstate-720',base/'evidence',base.parent/'experiment'
LIVE=('PROTOCOL.md','FROZEN.sha256','cases.py','loop.py','summary.py','test_loop.py','dev.jsonl','test.jsonl')
def files(root):
    return sorted(p for p in root.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name not in ('SHA256SUMS','DEV-linked-draft.md'))
def sums(root):
    (root/'SHA256SUMS').write_text(''.join(f'{sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}\n' for p in files(root)))
def archive(dest,items):
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for path,name in items:z.write(path,name)
    with zipfile.ZipFile(dest) as z:assert z.testzip() is None
(kit/'live_loop').mkdir(exist_ok=True)
for name in LIVE:shutil.copyfile(exp/'live_loop'/name,kit/'live_loop'/name)
for name in ('agent.py','tracing.py'):shutil.copyfile(exp/name,kit/name)
for name in ('DecisionLab.html','Preview.html'):shutil.copyfile(base/'build'/name,pack/name)
sums(kit)
archive(pack/'Evidence-kit.zip',[(p,p.relative_to(kit).as_posix()) for p in files(kit)+[kit/'SHA256SUMS']])
sums(pack)
private={'Buka-dulu.txt','DEV.md','Preview.html','prepare-dev.py'}
archive(base/'Frankenstate-720-Privat.zip',[(p,'Frankenstate-720/'+p.relative_to(pack).as_posix()) for p in files(pack)+[pack/'SHA256SUMS']])
archive(base/'Frankenstate-720-Site.zip',[(p,p.relative_to(pack).as_posix()) for p in files(pack) if p.name not in private]+[(pack/'DecisionLab.html','index.html')])
print('Packed',*(p.name for p in sorted(base.glob('*.zip'))))
