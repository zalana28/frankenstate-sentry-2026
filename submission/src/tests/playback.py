from local_qa import *
from pathlib import Path
folder=out
with sync_playwright()as pl:
 for engine in ('chromium','webkit'):
    b=browser(pl,engine)
    try:
        errors=[];p=page(b,1120,780,errors);p.set_default_timeout(5000)
        p.goto((folder/'Preview.html').as_uri());ready(p)
        for j,(name,dur,t) in enumerate([('Tour',30,9),('Frankenstate',118,76)]):
            player=p.locator('video').nth(j)
            player.scroll_into_view_if_needed()
            result=player.evaluate("""async (v,target)=>{
              v.muted=true;
              const wait=(event)=>new Promise((ok,no)=>{const id=setTimeout(()=>no(Error(event+' timeout')),4500);v.addEventListener(event,()=>{clearTimeout(id);ok()},{once:true})});
              if(v.readyState<1)await wait('loadedmetadata');
              const seek=wait('seeked');v.currentTime=target;await seek;
              const run=wait('timeupdate');await v.play();await run;v.pause();
              return [v.duration,v.currentTime,v.videoWidth,v.videoHeight,v.error?.message||'']
            }""",t)
            print(engine,name,result,flush=True)
            assert abs(result[0]-dur)<.1 and result[1]>t and result[2]>=1280 and not result[-1]
            if engine=='chromium':player.screenshot(path=qa/('preview-'+name+'.png'))
        assert not errors,errors
        p.close()
    finally:b.close()
