from pathlib import Path
from playwright.sync_api import sync_playwright
base=Path(__file__).resolve().parent
import os
out=base.parents[1]/'Frankenstate-720'
evidence=base.parents[1]/'evidence'
qa=base.parents[1]/'build'/'qa'
qa.mkdir(parents=True,exist_ok=True)
def browser(p,name):
    return getattr(p,name).launch(executable_path=os.getenv('FRANKENSTATE_'+name.upper()),timeout=90000)
def page(b,w,h,problems):
    pg=b.new_page(viewport=dict(width=w,height=h),offline=True,reduced_motion='reduce',accept_downloads=True)
    pg.set_default_timeout(30000)
    pg.on('pageerror',lambda err:problems.append(str(err)[:350]))
    pg.on('console',lambda e:problems.append(e.text[:300]) if e.type=='error' else None)
    pg.on('request',lambda r:problems.append(r.url[:100]) if r.url.startswith(('http:','https:')) else None)
    return pg
def ready(pg):
    pg.evaluate('document.fonts.ready')
    pg.evaluate('Promise.all([...document.images].filter(i=>i.getAttribute("src")).map(i=>i.decode()))')
def visible(pg,w):
    t=pg.evaluate('''()=>[document.documentElement.scrollWidth,document.documentElement.scrollHeight, [...document.querySelectorAll("a,button,select,summary")].filter(i=>i.offsetWidth && i.offsetHeight&&i.getBoundingClientRect().right>innerWidth+1).map(i=>i.textContent.slice(0,22))]''')
    assert t[0]<=w and not t[2],(w,t)
    return t
