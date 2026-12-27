from local_qa import *
import subprocess as sub
captures=qa/'tour';captures.mkdir(exist_ok=True)
scenes=[]
def frame(t,key,caption):
 ready(pg);visible(pg,1366)
 path=captures/(key+'.png')
 pg.screenshot(path=path,animations='disabled')
 scenes.append((path,t,caption))
with sync_playwright() as pl:
 b=browser(pl,'chromium')
 try:
  errors=[];pg=page(b,1366,800,errors);pg.set_default_timeout(5000)
  pg.goto((out/'DecisionLab.html').as_uri())
  pg.focus('#ship')
  frame(3,'start','Two tools report five units and approval for both orders. Would you ship?')
  pg.click('#ship')
  assert 'No row has both' in pg.inner_text('#commits')
  frame(4,'read','A qualified. B had five units before approval. By the time approval arrived, B had sold out.')
  pg.click('#peek')
  pg.wait_for_selector('dialog[open]')
  frame(4,'sentry','Four Sentry read spans for B. The original stock came from revision 1004. Approval came from 1005.')
  pg.keyboard.press('Escape');pg.click('#mask')
  assert 'withheld' in pg.inner_text('#caseVerdict')
  frame(2.5,'gap','Hide one read. The checker withholds the diagnosis.')
  pg.click('#pin');pg.click('#pin')
  assert 'r1005' in pg.inner_text('#caseVerdict')
  frame(3.5,'repair','Read both at revision 1005. One digit in the prompt changes. The agent now defers B.')
  pg.click('#pin');pg.click('#gRaw')
  assert pg.inner_text('#gUnsafe')=='12'
  frame(3,'model','A separate SQLite experiment on 128 orders. Qwen alone made twelve unsafe recommendations.')
  pg.click('#gOn')
  frame(3.5,'guard','In the same transaction the guard checks the current row and writes a harmless receipt. All twelve are blocked.')
  pg.click('#gPass')
  frame(3,'pass','All 63 valid recommendations pass. This order is approved and still has stock.')
  pg.click('#gLoss')
  frame(3.5,'defer','One eligible order is still missed. A veto cannot rescue a defer.')
  assert not errors,errors
 finally:b.close()
assert sum(x[1]for x in scenes)==30
(captures/'frames.txt').write_text(''.join(f"file '{item.name}'\nduration {t}\n"for item,t,_ in scenes)+f"file '{scenes[-1][0].name}'\n")
def ts(n):return f'00:00:{n:06.3f}'
vtt='WEBVTT\n\n';md='# Two orders in 30 seconds\n\nSilent walkthrough of the offline demo. These are recorded calls and synthetic orders. The last four scenes use a separate SQLite experiment.\n\n'
pos=0
for j,(path,t,caption)in enumerate(scenes,1):
 vtt+=f'{j}\n{ts(pos)} --> {ts(pos+t)}\n{caption}\n\n'
 md+=f'**{pos:g} s** · {caption}\n\n'
 pos+=t
(qa/'Tour.vtt').write_text(vtt)
(qa/'Tour.md').write_text(md)
sub.run(['ffmpeg','-v','error','-nostdin','-y','-f','concat','-safe','0','-i',str(captures/'frames.txt'),'-vf','fps=24,format=yuv420p','-c:v','libx264','-threads','2','-preset','veryfast','-crf','15','-t','30','-movflags','+faststart',str(qa/'Tour.mp4')],check=True)
sub.run(['ffmpeg','-v','error','-nostdin','-y','-threads','1','-i',str(qa/'Tour.mp4'),'-vf','fps=1/3.33:start_time=0.5,scale=380:-2,tile=3x3','-frames:v','1',str(qa/'tour-sheet.jpg')],check=True)
print('30 sec, nine browser states. Local only.',flush=True)

