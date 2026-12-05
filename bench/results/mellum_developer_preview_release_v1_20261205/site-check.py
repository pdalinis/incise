from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit,unquote
import xml.etree.ElementTree as ET
import json,hashlib,subprocess,datetime,posixpath
root=Path.cwd();out=Path(__file__).resolve().parent;site=root/'site'
class Page(HTMLParser):
 def __init__(self,text):super().__init__();self.ids=[];self.links=[];self.headings=0;self.feed(text)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if 'id'in a:self.ids.append(a['id'])
  if tag=='h1':self.headings+=1
  for k in ['href','src']:
   if k in a:self.links.append(a[k])
pages={p.relative_to(site).as_posix():Page(p.read_text()) for p in site.rglob('*.html')};issues=[]
for name,page in pages.items():
 if len(page.ids)!=len(set(page.ids)):issues.append([name,'duplicate ID'])
 for link in page.links:
  u=urlsplit(link)
  if u.scheme or u.netloc:continue
  path=unquote(u.path)
  target=path.removeprefix('/incise/') if path.startswith('/incise/') else posixpath.normpath(posixpath.join(posixpath.dirname(name),path)) if path else name
  if (site/target).is_dir() or target.endswith('/'):target=posixpath.join(target,'index.html')
  if not (site/target).is_file():issues.append([name,'missing file',link])
  elif u.fragment and target in pages and unquote(u.fragment) not in pages[target].ids:issues.append([name,'missing fragment',link])
assert not issues,issues
model=(site/'models/mellum-2-1-instruct/index.html').read_text();assert 'Experimental developer preview' in model and '24/28'in model and 'two incorrect documents'in model and 'three false completion'in model and '200/200'not in model and 'pi install npm:pi-incise@0.10.0-preview.2'in model
checks=[];binary='/private/tmp/incise-dev-preview-010p2-build-20261205/release/incise'
for n in ['README.md','MELLUM.md','plugins/pi/README.md','plugins/hermes/README.md','.github/release-notes/v0.10.0-preview.2.md']:
 r=json.loads(subprocess.check_output([binary,'check',n,'--json'],text=True));assert r['hash']==hashlib.sha256((root/n).read_bytes()).hexdigest();assert all(f['code']=='table.ragged_alignment' and f['repair_class']=='explicit' for f in r['findings']);checks.append(r)
urls=[e.text for e in ET.parse(site/'sitemap.xml').findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')];assert len(urls)==len(set(urls)) and 'https://pdalinis.github.io/incise/models/mellum-2-1-instruct/'in urls
r={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'html_pages':len(pages),'local_link_and_fragment_issues':issues,'markdown_checks':checks,'visual_browser_QA':False,'visual_QA_note':'BrowserOS neo tools are not connected in this session;no alternate browser automation used. Existing site design retained.','qualified_release_gate':False};(out/'site-verification.json').write_text(json.dumps(r,indent=2)+'\n');print({'pages':len(pages),'link_errors':len(issues),'markdown_checks':len(checks)})
