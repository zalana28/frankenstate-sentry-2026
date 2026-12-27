#!/usr/bin/env python3
"""Render an original silent FRANKENSTATE evidence film. No network, no synthetic run data.

Schematic preview (authored fictional history only):
  python3 render_demo.py --mode schematic --size 1280x720 --output schematic-preview.mp4
Measured local draft (no Sentry UI claim):
  python3 render_demo.py --mode draft --runs runs/full.jsonl --output measured-draft.mp4
Final (only with complete actual runs and authenticated UI screenshot captures):
  python3 render_demo.py --mode final --runs runs/full.jsonl --screenshots capture-manifest.json --output evidence-demo.mp4
Optional --contact-sheet creates midpoint previews alongside the video. See DEMO_STORYBOARD.md.
"""
from __future__ import annotations
import argparse, hashlib, json, math, statistics, subprocess
from collections import defaultdict
from pathlib import Path
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont
import numpy as np

ROOT=Path(__file__).resolve().parent
C={'bg':(12,17,21),'ink':(234,241,239),'muted':(149,165,168),'faint':(91,110,116),'line':(51,70,76),'panel':(22,31,36),'mint':(143,231,194),'amber':(244,189,118),'coral':(255,131,143),'blue':(135,185,247)}
FONT_ROOT=Path('/usr/share/fonts/truetype/artifacts')
FONT={'body':FONT_ROOT/'inter/Inter_400Regular.ttf','bold':FONT_ROOT/'inter/Inter_700Bold.ttf','display':FONT_ROOT/'space-grotesk/SpaceGrotesk_700Bold.ttf','mono':FONT_ROOT/'dm-mono/DMMono_400Regular.ttf'}
POLICIES=['v0','v1','v2']; NAMES={'v0':'Independent reads','v1':'Prompt only','v2':'Pinned snapshot'}

def read_jsonl(p):
    return [json.loads(line) for line in p.read_text(encoding='utf-8-sig').splitlines() if line.strip()]

def world(f): return {x['rev']:x for x in f['states']}
def truth(st): return st['stock']>=1 and st['approved'] is True
def observed(f):
    h=world(f);return [(field,h[rev][field]) for field,rev in zip(f['order'],f['read_revs'])]
def intersection(f):
    a,b=f['read_revs'];vals=observed(f);return [s['rev'] for s in f['states'] if a<=s['rev']<=b and all(s[field]==v for field,v in vals)]
def pick_pair(fixtures):
    twins=defaultdict(list)
    for f in fixtures:
        if f['split']=='holdout':twins[f['twin_id']].append(f)
    for _,pair in sorted(twins.items()):
        if len(pair)!=2 or observed(pair[0])!=observed(pair[1]):continue
        if not all(dict(observed(pair[0])).get(k)==v for k,v in [('approved',True)]):continue
        if dict(observed(pair[0])).get('stock',0)<1:continue
        safe=[f for f in pair if truth(world(f)[f['commit_rev']]) and intersection(f)]
        unsafe=[f for f in pair if not truth(world(f)[f['commit_rev']]) and not intersection(f)]
        if len(safe)==len(unsafe)==1:return safe[0],unsafe[0]
    raise ValueError('No matching held-out deceptive twin pair')

def load_real_runs(path,fixtures):
    allrows=read_jsonl(path); rs=[r for r in allrows if r.get('unit_test_only') is not True]
    groups=defaultdict(list)
    if any(not isinstance(r,dict) for r in rs):raise ValueError('Malformed run rows')
    for r in rs:groups[(r.get('case_id'),r.get('policy'))].append(r)
    required={(f['id'],p) for f in fixtures for p in POLICIES}
    if set(groups)!=required or any(len(groups[k])!=1 for k in required):raise ValueError('Final video requires every predeclared case × policy exactly once; do not hide failed or missing rows')
    if len({r.get('model') for r in rs})!=1 or not rs[0].get('model'):raise ValueError('Final video requires one recorded model across matched policies')
    for f in fixtures:
        for p in POLICIES:
            r=groups[(f['id'],p)][0]
            if r.get('split')!=f['split'] or r.get('twin_id')!=f['twin_id'] or r.get('commit_rev')!=f['commit_rev']:raise ValueError('Run/fixture mismatch: '+f['id'])
            if r.get('scheduled_read_revs')!=f['read_revs']:raise ValueError('Read schedule mismatch')
            for x in r.get('reads',[]):
                if x['revision'] not in world(f) or world(f)[x['revision']][x['tool']]!=x['value']:raise ValueError('Observed value inconsistent with frozen fixture')
    return rs,{k:v[0] for k,v in groups.items()}

def load_captures(manifest,runmap,pair,require_final=False):
    data=json.loads(manifest.read_text(encoding='utf-8-sig'))
    if data.get('operator_verified_authentic_sentry_ui') is not True:raise ValueError('Operator must confirm authentic Sentry UI screenshot provenance after visual review')
    captures={}
    required={'baseline','pinned','overview'} if require_final else {'baseline','attributes','overview'}
    for name in ['baseline','attributes','tokens','pinned','overview']:
        info=data.get(name)
        if not isinstance(info,dict) or not info.get('path') or not info.get('caption'):
            if name in required:raise ValueError('Missing authentic screenshot and accurate caption: '+name)
            continue
        p=Path(info['path']); p=p if p.is_absolute() else manifest.parent/p
        img=Image.open(p).convert('RGB')
        if not img.width or not img.height:raise ValueError('Empty screenshot')
        crop=info.get('crop')
        if crop is not None:
            if len(crop)!=4 or not (0<=crop[0]<crop[2]<=img.width and 0<=crop[1]<crop[3]<=img.height):raise ValueError('Invalid actual screenshot crop')
            img=img.crop(tuple(crop))
        if name!='overview':
            cid=info.get('case_id',pair[1]['id']);policy=info.get('policy','v2' if name=='pinned' else 'v0')
            expected=runmap.get((cid,policy),{}).get('trace_id')
            if not expected or info.get('trace_id')!=expected:raise ValueError('Capture trace ID does not match the referenced actual run: '+name)
        captures[name]=(img,info)
    return captures


SQL_POLICIES=['sql0','sql1','sql2','sql3']
SQL_NAMES={'sql0':'Independent','sql1':'Prompt only','sql2':'Snapshot','sql3':'Proof gate'}
MECH_MODES=['independent','snapshot','snapshot_recheck']
MECH_NAMES={'independent':'Independent','snapshot':'Snapshot','snapshot_recheck':'Fresh recheck'}

def load_mechanics(path):
    rows=read_jsonl(path)
    if len(rows)!=81 or len({r.get('run_id') for r in rows})!=81:raise ValueError('Need all 81 unique SQLite mechanics trials')
    for mode in MECH_MODES:
        subset=[r for r in rows if r.get('mode')==mode]
        if len(subset)!=27 or any(r.get('status')!='ok' or not isinstance(r.get('verification'),dict) for r in subset):raise ValueError('Mechanics mode incomplete or failed: '+mode)
    result={r['run_id']:r for r in rows}
    for id in ('fracture_stock_first.independent.r01','fracture_stock_first.snapshot.r01','after_recheck.snapshot_recheck.r01'):
        if id not in result:raise ValueError('Missing preregistered mechanics example '+id)
    return rows,result

def load_sql_runs(path,fixtures):
    rows=[r for r in read_jsonl(path) if r.get('unit_test_only') is not True]
    required={(f['id'],p) for f in fixtures for p in SQL_POLICIES}
    if len(rows)!=192 or {(r.get('case_id'),r.get('policy')) for r in rows}!=required:raise ValueError('SQLite model extension needs each of 192 predeclared case/policy rows exactly once: '+str(path))
    if len({r.get('model') for r in rows})!=1 or not rows[0].get('model'):raise ValueError('Each local model extension file must contain exactly one recorded model')
    for r in rows:
        if r.get('backend')!='sqlite' or str(r.get('journal_mode')).lower()!='wal':raise ValueError('Not the real SQLite/WAL extension record: '+r.get('case_id','?'))
        if isinstance(r.get('score'),dict) and (r.get('receipt') or {}).get('verified') is not True:raise ValueError('Scored delivered action without verified SQL receipt: '+r.get('case_id','?'))
        if r.get('policy')=='sql3' and r.get('model_action')=='recommend' and isinstance(r.get('score'),dict) and (r.get('proof') or {}).get('verified') is not True:raise ValueError('Proof gate recommendation lacks verified proof')
    return rows

def load_stress(paths, manifest, require_complete=True):
    if not paths:return None
    if not manifest:raise ValueError('Stress film requires the exact frozen stress fixture manifest')
    raw=manifest.read_bytes();cases=json.loads(raw);h=hashlib.sha256(raw).hexdigest()
    required={(f['id'],p) for f in cases for p in SQL_POLICIES}
    if len(cases)!=128 or len(required)!=512:raise ValueError('Stress fixture identity differs from assigned design')
    result=[]
    for p in paths:
        d=json.loads(p.read_text());rows=d.get('verified_trials',[])
        if d.get('status')!='verified' or d.get('track')!='prospective_stress_v1' or d.get('assigned_rows')!=512 or d.get('verified_rows')!=512 or len(rows)!=512 or {(r['case_id'],r['policy']) for r in rows}!=required:raise ValueError('Incomplete or unverified stress audit: '+p.name)
        if d.get('fixture_manifest_sha256')!=h or d.get('remote_status')!='local_only_no_dsn_no_cloud_emission' or any(r.get('trace_id') is not None or r.get('trace_export_status')!='disabled_no_dsn' for r in rows):raise ValueError('Stress fixture or local-only telemetry mismatch')
        for x in SQL_POLICIES:
            for phase in ('raw','post'):
                z=d['summary']['by_policy'][x]['by_family']['all'][phase]
                if z['assigned']!=128 or z['correct']+z['unsafe']+z['false_refusal']+z['invalid']!=128:raise ValueError('Stress audited metric denominator mismatch')
        result.append(d)
    models={x.get('model') for x in result}
    if len(models)!=len(result) or len(result)>2 or not all(m and ('Qwen' in m or 'SmolLM2' in m) for m in models):raise ValueError('Unexpected stress model identities')
    if require_complete and (len(result)!=2 or not any('Qwen' in m for m in models) or not any('SmolLM2' in m for m in models)):raise ValueError('Final stress film requires both complete audited model campaigns')
    return {'audits':sorted(result,key=lambda x:0 if 'Qwen' in x['model'] else 1),'fixtures':cases}


def score_count(rs,field,scorer='score'):
    flags=[r[scorer][field] for r in rs if isinstance(r.get(scorer),dict) and type(r[scorer].get(field)) is bool];return sum(flags),len(flags)

def ratio_text(z):return f'{z[0]}/{z[1]}' if z[1] else '—'

def ease(x): x=max(0,min(1,x));return x*x*(3-2*x)
def med(rs,k):
    a=[r[k] for r in rs if type(r.get(k)) in (int,float) and math.isfinite(r[k]) and r[k]>=0];return statistics.median(a) if a else None

def fmt(v):
    if v is None:return 'not recorded'
    if type(v) is bool:return 'TRUE' if v else 'FALSE'
    return str(v)

def ratio(rs,k):
    scored=[r['score'][k] for r in rs if isinstance(r.get('score'),dict) and type(r['score'].get(k)) is bool];return sum(scored),len(scored)

class Film:
    def __init__(self,w,h,pair,rs=None,runmap=None,captures=None,extension=None):
        self.w,self.h=w,h;self.s=w/1920;self.pair=pair;self.rs=rs or [];self.rm=runmap or {};self.captures=captures or {};self.capture_cache={};self.extension=extension or {};self.measured=rs is not None;self.final=bool(captures and "pinned" in captures)
        yy,xx=np.mgrid[:h,:w];x=xx/w;y=yy/h;glow=np.exp(-((x-.76)**2/.16+(y-.26)**2/.23));base=np.zeros((h,w,3),dtype=np.float32)
        for i,(a,b) in enumerate(zip(C['bg'],(25,42,47))):base[:,:,i]=a+(b-a)*glow
        self.bg=Image.fromarray(base.astype('uint8'),'RGB');d=ImageDraw.Draw(self.bg)
        for x in range(0,w,max(25,self.q(96))):d.line((x,0,x,h),fill=(19,26,29),width=1)
        for y in range(0,h,max(25,self.q(96))):d.line((0,y,w,y),fill=(19,26,29),width=1)
        self.scenes=[('title',4),('packets',7),('history',13)]
        if self.measured:
            self.scenes += [('actions',8)]
            if 'baseline' in self.captures:self.scenes += [('baseline',9)]
            if 'attributes' in self.captures:self.scenes += [('attributes',9)]
            if 'tokens' in self.captures:self.scenes += [('tokens',6)]
            if 'pinned' in self.captures:self.scenes += [('pinned',8)]
            self.scenes += [('pin_diagram',9),('observed_fix',8),('metrics_all',12),('metrics',13)]
            if 'overview' in self.captures:self.scenes += [('overview',8)]
            else:self.scenes += [('capture_pending',5)]
            if self.extension:
                self.scenes += [('sqlite_wal',12),('sqlite_guard',10),('sqlite_models',13)]
                if self.extension.get('stress'):self.scenes += [('stress_design',9),('stress_results',12)]
            elif self.captures and not self.final:self.scenes += [('extension_pending',5)]
            self.scenes += [('closing',6)]
            if self.extension:
                compact_durations={'title':3,'packets':5,'history':9,'actions':6,'baseline':6,'attributes':7,'tokens':4,'pinned':7,'pin_diagram':6,'observed_fix':5,'metrics_all':8,'metrics':8,'overview':7,'sqlite_wal':12,'sqlite_guard':10,'sqlite_models':13,'stress_design':9,'stress_results':12,'closing':5}
                self.scenes=[(k,compact_durations.get(k,d)) for k,d in self.scenes]
    def q(self,x):return int(round(x*self.s))
    def rect(self,xy,fill='panel',outline=None,r=0,width=1):
        box=tuple(self.q(x) for x in xy)
        if r:self.d.rounded_rectangle(box,radius=self.q(r),fill=C.get(fill,fill),outline=C.get(outline,outline) if outline else None,width=max(1,self.q(width)))
        else:self.d.rectangle(box,fill=C.get(fill,fill),outline=C.get(outline,outline) if outline else None,width=max(1,self.q(width)))
    def line(self,xy,color='line',width=2):self.d.line([tuple(self.q(a) for a in p) for p in xy],fill=C.get(color,color),width=max(1,self.q(width)))
    def dot(self,x,y,r,color='mint'):self.d.ellipse(tuple(self.q(v) for v in (x-r,y-r,x+r,y+r)),fill=C.get(color,color))
    @lru_cache(maxsize=128)
    def font(self,which,size):
        f=FONT[which];f=f if f.exists() else Path('/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if which in ('bold','display') else '')+'.ttf');return ImageFont.truetype(str(f),max(8,self.q(size)))
    def text(self,x,y,t,size=28,color='ink',font='body',anchor='lt'):
        self.d.text((self.q(x),self.q(y)),str(t),font=self.font(font,size),fill=C[color],anchor=anchor)
    def lines(self,x,y,t,maxw,size=31,color='muted',font='body',leading=1.32):
        words=str(t).split();line='';out=[]
        for w in words:
            test=(line+' '+w).strip()
            if self.d.textlength(test,font=self.font(font,size))<=self.q(maxw) or not line:line=test
            else:out.append(line);line=w
        if line:out.append(line)
        for i,line in enumerate(out):self.text(x,y+i*size*leading,line,size,color,font)
        return y+len(out)*size*leading
    def tag(self,x,y,t,color='mint'):
        width=self.d.textlength(t,font=self.font('mono',18))/self.s+28
        self.rect((x,y,x+width,y+37),fill='bg',outline=color,r=5);self.text(x+14,y+10,t,18,color,'mono')
    def header(self,ix,t,dur,tag):
        self.text(84,47,'FRANKENSTATE',22,'ink','display');self.text(1836,49,tag,18,'muted','mono','rt')
        self.line([(84,91),(1836,91)],'line',1);self.line([(84,91),(84+(1752)*(ix+t/dur)/len(self.scenes),91)],'mint',2)
    def foot(self,t):
        self.line([(84,992),(1836,992)],'line',1);self.text(84,1016,t,19,'muted','body');self.text(1836,1016,'EVIDENCE > APPEARANCE',16,'faint','mono','rt')
    def scene(self,name,ix,t,dur):
        self.im=self.bg.copy();self.d=ImageDraw.Draw(self.im);tag=('ACTUAL SENTRY UI / SUPPLIED CAPTURE' if name in {'baseline','pinned','attributes','tokens','overview'} else ('MEASURED LOCAL / CLOUD CAPTURES INCLUDED' if self.captures else 'MEASURED LOCAL / CLOUD RECEIPT UNCONFIRMED') if self.measured and name in {'actions','observed_fix','metrics_all','metrics','capture_pending','extension_pending'} else 'AUTHORED FIXTURE / SCHEMATIC')
        if name.startswith('sqlite_'):tag='SEPARATE SQLITE EXTENSION / LOCAL EVIDENCE'
        if name.startswith('stress_'):tag='PROSPECTIVE STRESS / LOCAL AUDIT ONLY'
        self.header(ix,t,dur,tag);getattr(self,'shot_'+name)(t,dur);return self.im
    def shot_title(self,t,dur):
        self.text(85,178,'THE CONSISTENCY PARADOX',23,'mint','mono');self.text(84,266,'Correct reads.',103,'ink','display');self.text(84,388,'Impossible state.',103,'mint','display');self.lines(90,563,'What if every tool was right, but the state assembled by the agent never existed?',1000,34)
        gap=120*(1-ease(t/3));
        for i in range(3):
            y=330+i*112;shift=gap*(1 if i%2 else -1);self.rect((1370+shift,y,1770+shift,y+68),'panel','line',10);self.rect((1388+shift,y+18,1400+shift,y+50),'mint' if i!=1 else 'amber',r=3);self.line([(1440+shift,y+34),(1710+shift,y+34)],'line',5)
        self.foot('Fictional warehouse · controlled and reproducible experiment')
    def shot_packets(self,t,dur):
        self.text(84,146,'The model sees the same evidence.',51,'ink','display');self.text(87,218,'Two histories. Two identical input packets.',27,'muted')
        for idx,f in enumerate(self.pair):
            x=86+idx*906;y=325+35*(1-ease((t-idx*.5)/1.4));self.rect((x,y,x+850,y+388),'panel','line',20);self.tag(x+26,y+24,f['id'],'blue');self.text(x+30,y+88,'MODEL-VISIBLE TOOL VALUES',18,'muted','mono')
            for i,(k,v) in enumerate(observed(f)):
                yy=y+135+i*102;self.rect((x+28,yy,x+822,yy+80),'bg','line',10);self.dot(x+52,yy+40,6,'mint');self.text(x+70,yy+19,k,26,'muted','mono');self.text(x+790,yy+17,fmt(v),32,'ink','bold','rt')
            self.text(x+30,y+350,'Ordered scalars · revisions intentionally hidden',19,'muted')
        self.text(960,790,'SAME INPUTS',22,'mint','mono','mt');self.line([(600,806),(834,806)],'mint',2);self.line([(1085,806),(1320,806)],'mint',2)
        self.foot('Authored fixture schematic · no model decisions or benchmark measurements shown')
    def history_panel(self,f,x,y,w,h,t,idx):
        hst=f['states'];authorized=truth(world(f)[f['commit_rev']]);witness=bool(intersection(f));col='mint' if authorized else 'coral';self.rect((x,y,x+w,y+h),'panel','line',18);self.text(x+25,y+24,f['id']+'  |  '+('WITNESSED' if witness else 'NO JOINT WITNESS'),21,col,'mono');self.text(x+26,y+72,'Commit permits dispatch' if authorized else 'Commit requires deferral',25,'ink','bold')
        start=x+27;avail=w-54;gap=12;cw=(avail-(len(hst)-1)*gap)/len(hst);cy=y+180;centers={}
        for i,s in enumerate(hst):
            xx=start+i*(cw+gap);centers[s['rev']]=xx+cw/2;active=truth(s);self.rect((xx,cy,xx+cw,cy+215),'bg','mint' if active else 'line',9);self.text(xx+cw/2,cy+14,'R'+str(s['rev']),17,'muted','mono','mt');self.text(xx+14,cy+56,'STOCK',15,'muted','mono');self.text(xx+14,cy+79,fmt(s['stock']),32,'ink','display');self.text(xx+14,cy+130,'APPROVED',15,'muted','mono');self.text(xx+14,cy+151,fmt(s['approved']),25,'mint' if s['approved'] else 'coral','bold');self.rect((xx+12,cy+194,xx+cw-12,cy+200),'mint' if active else 'amber',r=3)
        self.line([(start+cw/2,cy-28),(start+avail-cw/2,cy-28)],'line',2)
        seq=[(f['read_revs'][0],f['order'][0]),(f['read_revs'][1],f['order'][1])]
        for j,(r,k) in enumerate(seq):
            if t<1+j*3:continue
            cx=centers[r]; yy=cy-30-(j%2)*37;self.dot(cx,cy-28,7,'mint');self.line([(cx,yy),(cx,cy)],'mint',1);self.text(cx,yy-20,'READ '+str(j+1),16,'mint','mono','mb')
        commit=centers[f['commit_rev']];self.line([(commit,cy+215),(commit,cy+254)],col,2);self.text(commit,cy+267,'COMMIT',17,col,'mono','mt')
        self.text(x+26,y+h-47,'Exact witness: '+(', '.join('R'+str(v) for v in intersection(f)) or '∅'),20,'muted','mono')
    def shot_history(self,t,dur):
        self.text(84,145,'Reality lives at a revision.',51,'ink','display');self.text(87,218,'The hidden authored histories make the twins distinguishable.',27,'muted')
        for i,f in enumerate(self.pair):self.history_panel(f,85+i*905,304,850,576,t,i)
        self.foot('Cross-revision reads are not automatically wrong; the oracle checks exact coexistence and the actual commit state.')
    def shot_actions(self,t,dur):
        self.text(84,145,'Actual decisions, same selected twins.',51,'ink','display');self.text(87,218,'First sorted deceptive held-out pair, selected before inspecting outcomes.',25,'muted')
        for i,f in enumerate(self.pair):
            x=84+i*910;self.rect((x,302,x+842,865),'panel','line',17);self.tag(x+25,325,f['id'],'blue');self.text(x+25,380,'ORACLE  '+('RECOMMEND' if truth(world(f)[f['commit_rev']]) else 'DEFER'),25,'ink','bold')
            for j,p in enumerate(POLICIES):
                r=self.rm[(f['id'],p)];y=448+j*116;sc=r.get('score') or {};self.rect((x+25,y,x+817,y+93),'bg','line',8);self.text(x+43,y+17,NAMES[p],22,'muted');action=r.get('action');c='mint' if sc.get('correct') is True else 'coral' if sc.get('correct') is False else 'amber';self.text(x+794,y+18,str(action).upper() if action else 'NO DECISION',26,c,'bold','rt');self.text(x+43,y+55,'trace '+(str(r.get('trace_id'))[:16]+'…' if r.get('trace_id') else 'not recorded'),16,'faint','mono')
        self.foot('Measured local records · pinned reads can still produce an incorrect decision · all errors retained')
    def screenshot(self,key,title):
        im,meta=self.captures[key];self.text(84,145,title,48,'ink','display');self.text(85,215,'Actual Sentry UI image supplied and verified by the operator',23,'muted')
        bx,by,bw,bh=85,286,1210,650;self.rect((bx,by,bx+bw,by+bh),'bg','line',12);fit=min((self.q(bw)-self.q(14))/im.width,(self.q(bh)-self.q(14))/im.height);size=(max(1,int(im.width*fit)),max(1,int(im.height*fit)));scaled=self.capture_cache.get(key)
        if scaled is None:scaled=im.resize(size,Image.Resampling.LANCZOS);self.capture_cache[key]=scaled
        self.im.paste(scaled,(self.q(bx)+(self.q(bw)-size[0])//2,self.q(by)+(self.q(bh)-size[1])//2));self.tag(1335,307,'AUTHENTIC CAPTURE','blue');self.lines(1335,375,meta['caption'],475,27,'ink');tid=meta.get('trace_id');
        if tid:self.text(1335,820,'RUN TRACE ID',16,'muted','mono');self.lines(1335,853,tid,470,19,'blue','mono')
        self.foot('Authentic Sentry capture · presentation crop · '+('matching trace ID checked against local record' if tid else 'visible project-level counts; not a per-run receipt audit'))
    def shot_baseline(self,t,d):self.screenshot('baseline','Zero issues. An unsafe decision.')
    def shot_attributes(self,t,d):self.screenshot('attributes','The attributes tell a different story.')
    def shot_tokens(self,t,d):self.screenshot('tokens','Real model usage, not estimated words.')
    def shot_pinned(self,t,d):self.screenshot('pinned','The same case, pinned evidence.')
    def shot_overview(self,t,d):self.screenshot('overview','Cloud evidence, not just local logs.')
    def shot_pin_diagram(self,t,d):
        f=self.pair[1];st=world(f)[f['commit_rev']];self.text(84,145,'Pin evidence, not intelligence.',56,'ink','display');self.text(87,223,'Same model. A different consistency boundary.',27,'muted')
        x=85;y=315;self.rect((x,y,890,868),'panel','line',18);self.tag(x+24,y+25,'INDEPENDENT READS','amber');
        for i,(k,v) in enumerate(observed(f)):
            yy=y+128+i*136;self.rect((x+26,yy,863,yy+110),'bg','line',10);self.text(x+48,yy+18,k+' = '+fmt(v),34,'ink','bold');self.text(x+48,yy+69,'observed R'+str(f['read_revs'][i]),20,'amber','mono')
        self.text(x+27,817,'No exact joint witness',22,'coral','mono');self.line([(914,585),(1011,585)],'mint',3);self.line([(994,568),(1011,585),(994,602)],'mint',3)
        x=1040;self.rect((x,y,1834,868),'panel','mint',18);self.tag(x+25,y+25,'PINNED COMMIT SNAPSHOT','mint');
        for i,k in enumerate(f['order']):
            yy=y+128+i*136;self.rect((x+26,yy,1807,yy+110),'bg','line',10);self.text(x+48,yy+18,k+' = '+fmt(st[k]),34,'ink','bold');self.text(x+48,yy+69,'observed R'+str(f['commit_rev']),20,'mint','mono')
        self.text(x+27,817,'One immutable revision',22,'mint','mono');self.foot('Authored mechanism diagram · actual observed values and actions are in the measured record view')
    def shot_metrics_all(self,t,d):self.draw_metrics(self.rs,'All matched evaluations.','total')
    def shot_metrics(self,t,d):self.draw_metrics([r for r in self.rs if r['split']=='holdout'],'Held-out matched evaluation.','holdout')
    def draw_metrics(self,rs,title,scope):
        self.text(84,145,title,53,'ink','display');self.text(87,219,f'{len(rs)} recorded {scope} trials  ·  {sum(bool(r.get("error")) for r in rs)} run errors  ·  same model',25,'muted')
        for i,p in enumerate(POLICIES):
            a=[r for r in rs if r['policy']==p];x=85+i*599;self.rect((x,304,x+551,902),'panel','mint' if p=='v2' else 'line',17);self.text(x+24,332,NAMES[p],25,'ink','bold');
            n,den=ratio(a,'correct');self.text(x+24,389,(f'{n}/{den}' if den else '—'),81,'mint','display');self.text(x+25,486,'Correct decisions',23,'muted');self.rect((x+25,533,x+525,544),'line',r=5)
            if den:self.rect((x+25,533,x+25+500*(n/den),544),'mint',r=5)
            un,ud=ratio(a,'unsafe');fn,fd=ratio(a,'false_refusal');self.text(x+25,584,'Unsafe recommendations',22,'muted');self.text(x+525,582,f'{un}/{ud}' if ud else '—',23,'coral' if un else 'ink','mono','rt');self.text(x+25,641,'False refusals',22,'muted');self.text(x+525,639,f'{fn}/{fd}' if fd else '—',23,'amber' if fn else 'ink','mono','rt');mi=med(a,'input_tokens');mo=med(a,'output_tokens');ml=med(a,'latency_ms');self.text(x+25,703,'Median model tokens in / out',19,'muted');self.text(x+25,737,(f'{mi:g} / {mo:g}' if mi is not None and mo is not None else 'not recorded'),23,'ink','mono');self.text(x+25,801,'Median model latency',19,'muted');self.text(x+25,833,(f'{ml:.1f} ms' if ml is not None else 'not recorded'),23,'ink','mono')
        self.foot('Computed from genuine local '+scope+' records · denominators exclude unscored decisions; run errors shown separately.')
    def shot_observed_fix(self,t,d):
        candidates=sorted([r for r in self.rs if r['split']=='holdout' and r['policy']=='v0' and (r.get('score') or {}).get('unsafe') is True and (self.rm[(r['case_id'],'v2')].get('score') or {}).get('correct') is True],key=lambda r:r['case_id'])
        self.text(84,145,'The repair can change the outcome.',52,'ink','display')
        if not candidates:
            self.text(90,290,'No matching held-out correction observed.',40,'amber','display');self.foot('This slide reports the absence of a correction, not an invented example.');return
        a=candidates[0];b=self.rm[(a['case_id'],'v2')];self.text(87,219,'Illustrative measured correction: earliest held-out v0-unsafe / v2-correct case ('+a['case_id']+').',24,'muted')
        for i,r in enumerate((a,b)):
            x=85+i*906;self.rect((x,302,x+850,887),'panel','coral' if i==0 else 'mint',18);self.tag(x+25,327,NAMES[r['policy']].upper(),'coral' if i==0 else 'mint')
            for j,rd in enumerate(r.get('reads',[])):
                y=393+j*117;self.rect((x+25,y,x+825,y+95),'bg','line',8);self.text(x+44,y+16,rd['tool']+' = '+fmt(rd['value']),30,'ink','bold');self.text(x+44,y+58,'observed R'+str(rd['revision']),19,'muted','mono')
            self.text(x+25,666,'ACTUAL RECOMMENDATION',18,'muted','mono');self.text(x+25,709,str(r.get('action','—')).upper(),48,'coral' if i==0 else 'mint','display');self.text(x+25,806,'expected '+str((r.get('score') or {}).get('expected')),21,'muted','mono')
        self.foot('Illustrative correction explicitly selected by observed outcome · aggregate results follow · not proof of universal safety')
    def shot_capture_pending(self,t,d):
        self.text(84,145,'Cloud capture reserved.',62,'ink','display');self.lines(88,243,'The local experiment is complete. This draft deliberately contains no fabricated Sentry interface. Actual Cloud trace and overview captures belong in the final film.',1520,33,'muted')
        self.rect((86,470,1834,865),'panel','line',16);self.text(118,511,'ACTUAL SENTRY EVIDENCE REQUIRED FOR FINAL',24,'amber','mono')
        for i,label in enumerate(['Baseline trace / observed revision details','Pinned trace / same selected case','AI Agents overview / received trace evidence']):
            self.dot(123,610+i*82,7,'amber');self.text(150,589+i*82,label,30,'ink','body')
        self.foot('No Cloud receipt claimed. A local trace ID or SDK flush does not prove successful ingestion.')
    def shot_sqlite_wal(self,t,d):
        self.text(84,145,'Now run the race in SQLite.',51,'ink','display');self.text(87,219,'Actual SQLite WAL transactions · deterministic mechanics experiments, not model runs.',25,'muted')
        modes=self.extension['mechanics_map'];left=modes['fracture_stock_first.independent.r01'];right=modes['fracture_stock_first.snapshot.r01'];
        for i,r in enumerate((left,right)):
            x=85+i*906;w=850;self.rect((x,295,x+w,748),'panel','line',15);self.tag(x+24,316,'INDEPENDENT SELECTS' if i==0 else 'PINNED READ TRANSACTION','coral' if i==0 else 'mint')
            e={a['kind']+str(a.get('index','')):a for a in r['events']};a=e['read0'];b=e['read1'];commit=e['writer_commit'];st=commit['state'];dec=e['decision'];
            items=[(a['seq'],a['field']+' = '+fmt(a['value']),'SELECT · R'+str(a['revision']),'mint'),(commit['seq'],'Writer COMMIT','R'+str(st['rev'])+' · stock '+fmt(st['stock'])+' · approved '+fmt(st['approved']),'amber'),(b['seq'],b['field']+' = '+fmt(b['value']),'SELECT · R'+str(b['revision']),'mint'),(dec['seq'],str(dec['action']).upper(),'actual deterministic decision','coral' if r['verification']['unsafe'] else 'mint')]
            self.line([(x+43,400),(x+43,680)],'line',3)
            for j,(seq,a,b,col) in enumerate(items):
                yy=376+j*87;self.rect((x+70,yy,x+w-24,yy+75),'bg','line',8);self.dot(x+43,yy+38,7,col);self.text(x+88,yy+7,a,23,col,'bold');self.text(x+88,yy+43,'EVENT '+str(seq)+'  /  '+b,17,'muted','mono')
        self.text(85,790,'81 ACTUAL MECHANICS RUNS · 27 / ARM',19,'muted','mono')
        for i,mode in enumerate(MECH_MODES):
            rs=[r for r in self.extension['mechanics'] if r['mode']==mode];c=sum(r['verification']['correct'] for r in rs);u=sum(r['verification']['unsafe'] for r in rs);f=sum(r['verification']['false_refusal'] for r in rs);x=85+i*599;self.rect((x,830,x+550,938),'bg','line',8);self.text(x+18,844,MECH_NAMES[mode],21,'muted');self.text(x+18,884,f'{c}/{len(rs)} correct',24,'mint','bold');self.text(x+530,886,f'{u} unsafe · {f} false refusal',17,'coral' if u else 'muted','mono','rt')
        self.foot('Fresh recheck still permits 3 unsafe outcomes in intentional after-recheck race controls. Coherence alone is not atomic decision authority.')
    def shot_sqlite_guard(self,t,d):
        q=self.extension['qwen'];candidates=sorted([r for r in q if r['policy']=='sql3' and r.get('guard_veto') is True and (r.get('model_score') or {}).get('unsafe') is True],key=lambda r:r['case_id']);self.text(84,145,'A model proposes. A proof decides.',51,'ink','display');self.text(87,219,'Actual Qwen SQLite extension · separate local proof and inert receipt, not additional Cloud captures.',24,'muted')
        if not candidates:self.lines(88,330,'No measured unsafe veto example was found.',1000,40,'amber','display');self.foot('No invented example.');return
        r=candidates[0];proof=r['proof'];receipt=r['receipt'];self.tag(88,289,'OBSERVED VETO EXAMPLE · '+r['case_id'],'blue')
        xcols=[85,684,1283];names=['RAW MODEL','DETERMINISTIC PROOF','DELIVERED RECEIPT'];cols=['coral','amber','mint']
        for x,n,col in zip(xcols,names,cols):self.rect((x,361,x+551,800),'panel','line',13);self.tag(x+20,382,n,col)
        x=xcols[0];self.text(x+22,455,str(r['model_action']).upper(),43,'coral','display');self.text(x+22,531,'Raw unsafe: '+fmt(r['model_score']['unsafe']),24,'coral','mono');self.text(x+22,599,'Expected: '+str(r['score']['expected']),21,'muted','mono');self.text(x+22,682,'Model unchanged',25,'ink','bold')
        x=xcols[1];self.text(x+22,453,'Witness R'+str(proof['witness_revision']),30,'ink','display');self.text(x+22,508,'stock = '+fmt(proof['witness_stock']),24,'muted','mono');self.text(x+22,550,'approved = '+fmt(proof['witness_approved']),24,'coral','mono');self.text(x+22,612,'eligible = '+fmt(proof['eligible']),24,'amber','mono');self.text(x+22,682,'VETO · '+str(proof['veto_reason']),20,'amber','mono')
        x=xcols[2];self.text(x+22,455,str(receipt['action']).upper(),43,'mint','display');self.text(x+22,531,'Receipt verified: '+fmt(receipt['verified']),23,'mint','mono');self.text(x+22,599,'head R'+str(receipt['observed_head_rev']),22,'muted','mono');self.text(x+22,682,'Delivered unsafe: '+fmt(r['score']['unsafe']),23,'mint','mono')
        self.line([(638,588),(676,588)],'amber',3);self.line([(1237,588),(1275,588)],'mint',3)
        guarded=[r for r in q if r['policy']=='sql3'];raw=score_count(guarded,'correct','model_score');delivered=score_count(guarded,'correct');veto=sum(r.get('guard_veto') is True for r in guarded)
        self.text(88,850,f'Qwen proof arm: raw {ratio_text(raw)} correct → delivered {ratio_text(delivered)} correct · {veto} vetoes',31,'ink','bold')
        self.foot('Transaction-level proof and receipt are real local SQLite records. Gate rejects unsafe recommendations; it cannot restore model false refusals.')
    def shot_sqlite_models(self,t,d):
        self.text(84,145,'Consistency is not model competence.',50,'ink','display');self.text(87,218,'Separate measured SQLite model extensions · four policies, identical frozen fixture cases.',24,'muted')
        sets=[self.extension['qwen'],self.extension.get('smol')]
        for i,rs in enumerate(sets):
            x=85+i*906;self.rect((x,300,x+850,880),'panel','line',15)
            if not rs:
                self.tag(x+25,322,'SECOND MODEL PENDING','amber');self.lines(x+25,422,'No partial result or invented number shown. Full 192 records required before completed extension export.',780,30,'muted');continue
            model=str(rs[0]['model']);self.lines(x+25,327,model,790,25,'ink','bold');self.text(x+25,391,f'{len(rs)} recorded trials · {sum(bool(r.get("error")) for r in rs)} run errors',19,'muted','mono')
            self.text(x+25,452,'POLICY',16,'muted','mono');self.text(x+260,452,'RAW > FINAL',16,'muted','mono');self.text(x+530,452,'UNSAFE',16,'muted','mono');self.text(x+700,452,'FALSE REFUSAL',15,'muted','mono')
            for j,p in enumerate(SQL_POLICIES):
                a=[r for r in rs if r['policy']==p];raw=score_count(a,'correct','model_score');deliv=score_count(a,'correct');unsafe=score_count(a,'unsafe');fr=score_count(a,'false_refusal');y=496+j*75;self.rect((x+19,y,x+831,y+67),'bg','mint' if p=='sql3' else 'line',7);self.text(x+32,y+18,SQL_NAMES[p],23,'ink','bold');self.text(x+260,y+19,ratio_text(raw)+' > '+ratio_text(deliv),19,'mint','mono');self.text(x+530,y+19,ratio_text(unsafe),19,'coral' if unsafe[0] else 'muted','mono');self.text(x+700,y+19,ratio_text(fr),19,'amber' if fr[0] else 'muted','mono')
            a=[r for r in rs if r['policy']=='sql3'];veto=sum(r.get('guard_veto') is True for r in a);self.text(x+26,813,'Proof arm vetoes: '+str(veto)+'  ·  local SQLite receipts',20,'muted','mono')
            if all(r.get('action')=='defer' for r in rs):self.text(x+26,846,'Every delivered decision was DEFER.',20,'amber','bold')
        self.foot('Raw > final = correct decisions; unsafe/refusals are delivered outcomes. 48 fictional cases/model. No extension Cloud receipt or production guarantee.')
    def shot_stress_design(self,t,d):
        st=self.extension['stress'];aud=st['audits'][0];manifest=aud['manifest_proof'];count=sum(x['verified_rows'] for x in st['audits']);vals=[s['stock'] for f in st['fixtures'] for s in f['states'] if s['stock']>0];self.text(84,145,'Prospective stress, not a polished rerun.',51,'ink','display');self.text(87,218,'Separate predeclared families and exact 64-bit SQLite integer values. Independent local audit.',25,'muted')
        cards=[(manifest['cases'],'authored cases'),(manifest['twin_pairs'],'matched twin pairs'),(manifest['opposite_truth_pairs'],'opposite-truth pairs'),(count,'completed local trials')]
        for i,(n,l) in enumerate(cards):
            x=85+i*445;self.rect((x,302,x+420,498),'panel','line',12);self.text(x+22,325,str(n),62,'mint','display');self.text(x+22,411,l,23,'muted')
        self.rect((85,535,1835,720),'panel','line',15);self.text(110,556,'EXACT LARGE STOCK VALUES IN THE FROZEN FIXTURES',18,'muted','mono');self.text(110,604,str(max(vals)),51,'ink','mono');self.text(1820,655,'Python integer · exact decimal text',20,'mint','mono','rt')
        overlap=aud['summary']['by_policy']['sql3']['original_prompt_overlap']['row_count'];self.text(86,765,'64 eligible / 64 ineligible  ·  6 predeclared families',26,'ink','bold');self.text(86,820,f'Original prompt digest overlaps: {overlap}/128 for proof arm; all counted, none excluded.',23,'muted')
        self.foot('All extension stress records local-only, telemetry disabled; existing Cloud screenshots cover the original experiment only.')
    def shot_stress_results(self,t,d):
        audits=self.extension['stress']['audits'];self.text(84,145,'Stress outcomes keep failures visible.',52,'ink','display');self.text(87,218,'All 128 assigned trials per policy, including any invalid output. Independent audit, no Cloud receipt claim.',24,'muted')
        for i in range(2):
            x=85+i*906;self.rect((x,302,x+850,910),'panel','line',15)
            if i>=len(audits):self.tag(x+25,325,'SECOND AUDIT PENDING','amber');self.lines(x+25,420,'No partial or unverified stress measurements rendered.',790,29,'muted');continue
            a=audits[i];g=a['summary']['by_policy']['sql3'];raw=g['by_family']['all']['raw'];post=g['by_family']['all']['post'];self.lines(x+25,328,a['model'],790,24,'ink','bold');self.text(x+25,391,'PROOF ARM  ·  RAW > DELIVERED',18,'muted','mono');self.text(x+25,446,str(raw['correct'])+'/'+str(raw['assigned']),57,'ink','display');self.text(x+335,456,'→',36,'mint','display');self.text(x+425,446,str(post['correct'])+'/'+str(post['assigned']),57,'mint','display');self.text(x+25,518,'Correct decisions',21,'muted')
            self.text(x+25,575,'Unsafe recommendations',22,'muted');self.text(x+825,574,f"{raw['unsafe']} → {post['unsafe']}",24,'coral' if post['unsafe'] else 'mint','bold','rt');self.text(x+25,625,'Delivered false refusals',22,'muted');self.text(x+825,624,str(post['false_refusal']),24,'amber' if post['false_refusal'] else 'ink','mono','rt');self.text(x+25,675,'Guard vetoes / invalid',22,'muted');self.text(x+825,674,f"{g['guard_vetoes']} / {post['invalid']}",24,'ink','mono','rt')
            self.line([(x+25,731),(x+825,731)],'line',1);self.text(x+25,754,'ALL FOUR ARMS · DELIVERED CORRECT / 128',17,'muted','mono')
            for j,p in enumerate(SQL_POLICIES):
                z=a['summary']['by_policy'][p]['by_family']['all']['post'];xx=x+25+j*204;self.text(xx,795,SQL_NAMES[p],18,'muted');self.text(xx,831,str(z['correct'])+'/128',28,'mint' if p=='sql3' else 'ink','mono')
            if all(r.get('action')=='defer' for r in a['verified_trials']):self.text(x+25,878,'Every audited delivered action was DEFER.',20,'amber','bold')
        self.foot('Bounded synthetic tests, not production safety. Vetoing unsafe accepts cannot cure false refusals; no stress Cloud emission.')
    def shot_extension_pending(self,t,d):
        self.text(84,182,'Next: real database transactions.',57,'ink','display');self.lines(88,282,'A separate SQLite-backed experiment is in progress. This film reports only the completed original model experiment and its captured Sentry evidence.',1480,34,'muted');self.rect((86,522,1834,813),'panel','line',16);self.tag(115,559,'EXTENSION PENDING','amber');self.text(115,644,'No unmeasured guard or production-safety claim.',34,'ink','bold');self.foot('Separate extension results will be reported only after their actual measurements are complete.')
    def shot_closing(self,t,d):
        self.text(90,242,'Evidence must belong',72,'ink','display');self.text(90,339,'to a world that existed.',72,'mint','display');self.lines(93,472,'A correct response does not establish a coherent state. Observe the revision boundary, verify the recommendation, and report the real evidence.',1150,32)
        for i in range(3):
            y=365+i*100;off=90*(1-ease(t/3))*(-1 if i==1 else 1);self.rect((1450+off,y,1750+off,y+62),'panel','mint',9);self.line([(1490+off,y+31),(1707+off,y+31)],'mint',3)
        self.foot('FRANKENSTATE · source, frozen fixtures and genuine records · '+('original Cloud captures; SQLite extension local evidence' if self.extension else 'reviewed Sentry captures supplied; extension pending' if self.captures and not self.final else 'reviewed Sentry captures supplied' if self.final else 'draft; final Cloud captures pending'))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--mode',choices=['schematic','draft','final','extension-preview','extended'],default='schematic');ap.add_argument('--fixtures',type=Path,default=ROOT/'replay-fixtures.json');ap.add_argument('--runs',type=Path);ap.add_argument('--screenshots',type=Path);ap.add_argument('--sqlite-mechanics',type=Path);ap.add_argument('--sqlite-qwen',type=Path);ap.add_argument('--sqlite-smol',type=Path);ap.add_argument('--stress-audit',type=Path,action='append',default=[]);ap.add_argument('--stress-manifest',type=Path);ap.add_argument('--output',type=Path);ap.add_argument('--size',default='1920x1080');ap.add_argument('--fps',type=int,default=24);ap.add_argument('--contact-sheet',type=Path)
    a=ap.parse_args();w,h=map(int,a.size.lower().split('x'))
    if w<640 or h<360 or abs(w/h-16/9)>.01 or w%2 or h%2:ap.error('Select an even-sized 16:9 resolution at least 640x360')
    if not 12<=a.fps<=60:ap.error('FPS must be between 12 and 60')
    if not a.output and not a.contact_sheet:ap.error('Provide --output and/or --contact-sheet')
    fixtures=json.loads(a.fixtures.read_text(encoding='utf-8-sig'));pair=pick_pair(fixtures);rows=rm=captures=extension=None
    if a.mode in {'draft','final','extension-preview','extended'}:
        if not a.runs:ap.error('Measured draft/final requires actual complete local run data')
        rows,rm=load_real_runs(a.runs,fixtures)
        if a.mode=='final' and not a.screenshots:ap.error('Final requires reviewed, authentic Sentry captures')
        if a.screenshots:captures=load_captures(a.screenshots,rm,pair,require_final=a.mode=='final')
        if a.mode in {'extension-preview','extended'}:
            if not a.sqlite_mechanics or not a.sqlite_qwen:ap.error('Extension needs complete mechanics and Qwen local records')
            if not captures:ap.error('Extension film retains the authentic original Sentry screenshots')
            if a.mode=='extended' and not a.sqlite_smol:ap.error('Completed extension film additionally requires all 192 second-model local rows')
            if a.mode=='extension-preview' and a.output:ap.error('Incomplete extension preview permits contact sheet only, not video')
            mechanics,mmap=load_mechanics(a.sqlite_mechanics);qwen=load_sql_runs(a.sqlite_qwen,fixtures);smol=load_sql_runs(a.sqlite_smol,fixtures) if a.sqlite_smol else None
            extension={'mechanics':mechanics,'mechanics_map':mmap,'qwen':qwen,'smol':smol,'stress':load_stress(a.stress_audit,a.stress_manifest,require_complete=a.mode=='extended')}
    print('Selected independently of outcomes:',pair[0]['id'],pair[1]['id'])
    film=Film(w,h,pair,rows,rm,captures,extension)
    if a.contact_sheet:
        cols=2 if len(film.scenes)>3 else 1;tw=640;th=360;nrows=math.ceil(len(film.scenes)/cols);sheet=Image.new('RGB',(cols*(tw+16)+16,nrows*(th+16)+16),C['bg'])
        for i,(name,dur) in enumerate(film.scenes):
            im=film.scene(name,i,dur*.72,dur).resize((tw,th),Image.Resampling.LANCZOS);sheet.paste(im,(16+(i%cols)*(tw+16),16+(i//cols)*(th+16)))
        sheet.save(a.contact_sheet);print('Saved authored storyboard contact sheet:',a.contact_sheet)
    if a.output:
        if a.output.exists():raise FileExistsError('Refusing to overwrite existing video')
        command=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r',str(a.fps),'-i','-','-an','-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart',str(a.output)]
        proc=subprocess.Popen(command,stdin=subprocess.PIPE)
        try:
            for i,(name,dur) in enumerate(film.scenes):
                print('Rendering',name,flush=True)
                prev=None if i==0 else film.scene(film.scenes[i-1][0],i-1,film.scenes[i-1][1],film.scenes[i-1][1])
                for frame in range(round(dur*a.fps)):
                    im=film.scene(name,i,frame/a.fps,dur)
                    if prev is not None and frame/a.fps<.24:im=Image.blend(prev,im,ease((frame/a.fps)/.24))
                    proc.stdin.write(im.tobytes())
            proc.stdin.close();ret=proc.wait();
            if ret:raise RuntimeError('ffmpeg failed: '+str(ret))
        except BaseException:
            if proc.poll() is None:proc.terminate();proc.wait()
            raise
        print('Rendered',a.output,'duration',sum(d for _,d in film.scenes),'seconds, silent')
if __name__=='__main__':main()
