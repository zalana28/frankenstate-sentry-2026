from pathlib import Path
import html,re,markdown
import sys
root=Path(__file__).resolve().parent.parent/'submission/src'
out=Path(sys.argv[1]).resolve()
fontdir=root/'font'
raw=(out/'DEV.md').read_text()
assert 'published: false' in raw
title=html.escape(re.search(r'^title: "(.*)"$',raw,re.M)[1])
body=raw.split('---\n',2)[2].strip()
render=lambda v:markdown.markdown(v,extensions=['tables','fenced_code'])
article=render(body)
article=article.replace('<table>','<div class="hscroll" role="region" aria-label="Experiment table" tabindex="0"><table>').replace('</table>','</table></div>').replace('<pre>','<pre tabindex="0">')
article=article.replace('<a href="DecisionLab.html','<a class="lab-open" href="DecisionLab.html')
article=article.replace('href="Evidence-kit.zip"','href="Evidence-kit.zip" download')
def pic(m):
 src=m[2];alt=m[1]
 return f'<figure><a href="{src}" aria-label="Open full-size image. {alt}"><img alt="{alt}" src="{src}"></a><figcaption><a href="{src}">Full size ↗</a></figcaption></figure>'
article,n=re.subn(r'<p><img alt="([^"]+)" src="([^"]+)" /></p>',pic,article)
assert n==9,n
for name,txt in [('Frankenstate','Walkthrough'),('Intro','Intro')]:
 rawtext=(out/(txt+'.md')).read_text().split('\n',1)[1].strip()
 transcript=render(rawtext).replace('<h2>','<h3>').replace('</h2>','</h3>')
 track=f'<track kind="captions" src="{name}.vtt" srclang="en" label="English captions">'
 poster=' poster="Poster.png"' if name=='Frankenstate' else ''
 def video(m):
    return f'<figure id="film-{name}"><video{poster} aria-label="{m[1]}" controls playsinline preload="metadata" src="{name}.mp4">{track}</video><figcaption><a href="{name}.mp4">{m[1]} ↗</a></figcaption><details class="playback"><summary>Read the transcript</summary>{transcript}</details></figure>'
 article,n=re.subn(r'<p><a href="'+name+r'\.mp4">([^<]+)</a></p>',video,article)
 assert n==1
article=article.replace('<a href="Sentinel.html"','<a class="lab-open" href="Sentinel.html"').replace('<a href="Pilot.html"','<a class="lab-open" href="Pilot.html"')
for url in ("Try.html","Recovery.html"):
 article=article.replace(f'<a href="{url}"',f'<a class="lab-open" href="{url}"')
article=article.replace(' <a href="https://',' <a rel="noreferrer" href="https://')
css=(fontdir/'font.css').read_text()+'\n'+(root/'preview.css').read_text()
lic=(fontdir/'OFL.txt').read_text()
assert '</style' not in css+lic
src=f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'self' file: data:; style-src 'unsafe-inline'; font-src data:; media-src 'self' file:; form-action 'none'; base-uri 'none'">
<title>{title} · FRANKENSTATE</title>
<style>{css}
article>p:nth-child(2){{font-weight:650}}
article>p:nth-child(3){{font-weight:475}}
#film-Frankenstate{{scroll-margin-top:114px}}
@media(max-width:580px){{#film-Frankenstate{{scroll-margin-top:86px}}}}
figure a[href="screenshots/S-036-value.png"] img{{max-width:440px;margin:auto}}
.top .watch{{margin-left:auto;margin-right:12px;text-decoration:underline;text-underline-offset:4px}}
@media(max-width:520px){{.top .watch{{order:3;width:100%;margin:0;padding:6px 0 0;border-top:1px solid #b6c6b8}}}}

/*{lic}*/</style></head><body>
<header class="top"><a href="#article"><svg class="logo" viewBox="0 0 36 32" aria-hidden="true" stroke-width="4"><path d="M3 4H29M3 28H29" stroke="currentColor"/><path d="M10 16H34" stroke="#dc742d"/></svg>FRANKENSTATE</a><a class="watch" href="#film-Frankenstate">Watch the film · 1:58 ↓</a><a class="cta" href="Recovery.html">Inspect S-036 →</a></header>
<main id="article"><div class="intro"><div class="sub"><span>Sentry Agent Tracing Challenge</span><span>Field notes</span></div><h1>{title}</h1></div>
<article>{article}</article></main>
<footer><a href="#article">Back to the top ↑</a><a href="Sentinel-kit.zip" download>Sentinel kit ↓</a><a class="cta" href="Try.html">Try your trace →</a></footer>
</body></html>'''
dest=out
dest.mkdir(exist_ok=True)
(dest/'Preview.html').write_text(src)
refs=[s for s in re.findall(r'\]\((.*?)\)',raw)if not s.startswith('https://')]
if len(set(refs))!=29 or not all((out/link.split("#")[0]).is_file() for link in refs):
    raise ValueError("Broken article link inventory")
