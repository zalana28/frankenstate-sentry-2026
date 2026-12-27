"""Create a local DEV draft with absolute asset URLs. Never uploads or publishes."""
import re,sys
from pathlib import Path
from urllib.parse import urlparse,urljoin
here=Path(__file__).resolve().parent
def render(base):
    u=urlparse(base)
    if u.scheme!='https' or u.username or u.password or not u.hostname or u.query or u.fragment or u.params or not re.fullmatch(r'https://[a-zA-Z0-9._/-]+',base) or '..' in base:
        raise ValueError('Supply only the final HTTPS directory URL, without credentials or query parameters.')
    base=base.rstrip('/')+'/'
    text=(here/'DEV.md').read_text(encoding='utf-8')
    if text.count('published: false')!=1:raise ValueError('Only an unpublished draft can be processed.')
    changed=[]
    def link(m):
        value=m[1]
        if value.startswith('https://'):return m[0]
        dest=value.split('#')[0]
        if not re.fullmatch(r'[A-Za-z0-9._/-]+',dest) or '..' in dest or dest.startswith('/') or not (here/dest).is_file():
            raise ValueError('Missing local asset')
        changed.append(value)
        return ']('+urljoin(base,value)+')'
    result=re.sub(r'\]\(([^)\n]+)\)',link,text)
    if len(changed)!=18 or len(set(changed))!=18:raise ValueError('Check the article link inventory.')
    return result
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Supply the approved HTTPS directory URL as the single argument.')
    path=here/'DEV-linked-draft.md'
    draft=render(sys.argv[1])
    with path.open('x',encoding='utf-8')as f:f.write(draft)
    print('Created DEV-linked-draft.md on this device. It is still unpublished. Check the links when hosting is available.')

