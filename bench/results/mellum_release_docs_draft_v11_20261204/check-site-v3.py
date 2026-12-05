import hashlib,json,posixpath
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit,unquote
import xml.etree.ElementTree as ET
root=Path.cwd();draft=root/'target/release-prep/mellum/site';slug='mellum-2-1-instruct'
assert '<div class="eyebrow" style="font-size:0.875rem">' in (draft/'models'/slug/'index.html').read_text()
assert '<div class="model-card-top" style="font-size:0.875rem">' in (draft/'index.html').read_text()
class Page(HTMLParser):
 def __init__(self,text):
  super().__init__(convert_charrefs=True);self.ids=[];self.links=[];self.aria=[];self.h1=0;self.title=0;self.descriptions=[];self.canonical=[];self.lang=None;self.feed(text)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='html':self.lang=a.get('lang')
  if 'id' in a:self.ids.append(a['id'])
  if 'aria-labelledby' in a:self.aria.extend(a['aria-labelledby'].split())
  if tag=='h1':self.h1+=1
  if tag=='title':self.title+=1
  if tag=='meta' and a.get('name')=='description':self.descriptions.append(a.get('content'))
  if tag=='link' and a.get('rel')=='canonical':self.canonical.append(a.get('href'))
  for key in ('href','src'):
   if key in a:self.links.append(a[key])
def inspect(folder):
 pages={p.relative_to(folder).as_posix():Page(p.read_text()) for p in folder.rglob('*.html')}
 issues=[]
 for name,page in pages.items():
  if len(page.ids)!=len(set(page.ids)):issues.append((name,'duplicate id'))
  for ident in page.aria:
   if ident not in page.ids:issues.append((name,'missing aria id',ident))
  for link in page.links:
   url=urlsplit(link)
   if url.scheme or url.netloc:continue
   path=unquote(url.path)
   if path.startswith('/incise/'):
    target=path[len('/incise/'):]
   elif path.startswith('/'):
    issues.append((name,'unsupported absolute path',link));continue
   else:target=posixpath.normpath(posixpath.join(posixpath.dirname(name),path)) if path else name
   if target.endswith('/') or (folder/target).is_dir():target=posixpath.join(target.rstrip('/'),'index.html')
   if not (folder/target).is_file():issues.append((name,'missing local file',link));continue
   if url.fragment and target in pages and unquote(url.fragment) not in pages[target].ids:issues.append((name,'missing fragment',link))
 return pages,issues
baseline,old=inspect(root/'site');pages,issues=inspect(draft)
new_issues=[i for i in issues if i not in old];assert not new_issues,new_issues
page=pages[f'models/{slug}/index.html'];assert page.lang=='en' and page.h1==1 and page.title==1 and len(page.descriptions)==1
assert page.canonical==[f'https://pdalinis.github.io/incise/models/{slug}/']
locations=[e.text for e in ET.parse(draft/'sitemap.xml').findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
assert len(locations)==len(set(locations)) and page.canonical[0] in locations
html=(draft/f'models/{slug}/index.html').read_text()
read=lambda p:json.loads(Path(p).read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
focus_path=root/'bench/results/mellum_pi_kb_v59_owned_cells_20261204/closeout.json'
focus=read(focus_path);assert focus['n']==focus['pass']==focus['manual_reviews']==10 and focus['component_candidate_gate'] and focus['native_completions']==10 and focus['workflow_adjudications']==0
package_path=root/'bench/results/mellum_paired_package_preflight_v18_20261204/verification.json';package=read(package_path);assert package['archive_installed_files_verified']==46 and package['installed_code_scripted_sessions']==68 and package['actual_model_calls']==0
assert '<p class="metric">In development</p>' in html and '<p class="metric">Preview target</p>' in html
assert 'No Mellum release candidate has shipped yet.' in html and 'Under qualification' in html
assert 'earlier plugin sources' in html and 'Historical weighted server decode' in html and '35.0 tok/s' in html
assert 'all 138 Pi source inputs unchanged' not in html and 'Pi passes 72/72' not in html
assert 'independent8' in html and 'final-source' in html.lower() and 'Current source' in html
assert 'Pi sends no parallel-tool setting' not in html and 'server can still emit multiple calls' in html
assert '/Users/peter/' not in html and 'pi install npm:pi-incise@0.10.0-preview.1' not in html
home=(draft/'index.html').read_text();assert 'In development' in home and 'Preview target' in home
source_files={p.relative_to(root/'site').as_posix():p for p in (root/'site').rglob('*') if p.is_file()};changed=[]
for p in draft.rglob('*'):
 if p.is_file():
  key=p.relative_to(draft).as_posix()
  if key not in source_files or p.read_bytes()!=source_files[key].read_bytes():changed.append(key)
assert set(changed)=={'index.html','sitemap.xml',f'models/{slug}/index.html'},changed
freeze=read(root/'bench/mellum_pi_kb_v79_plain_word_focus_20261204_plan.json');assert all(sha(root/p)==h for p,h in freeze['source_sha256'].items())
import subprocess,datetime
checks=[]
for p in [root/'target/release-prep/mellum/SETUP.md',*(root/'target/release-prep/mellum/source-overlay').rglob('*.md')]:
 c=json.loads(subprocess.check_output(['/private/tmp/incise-mellum-paired-package-preflight-v9/target/release/incise','check',str(p),'--json'],text=True));assert c['hash']==sha(p);checks.append(c)
 assert all(f['repair_class']=='explicit' and f['code']=='table.ragged_alignment' for f in c['findings'])
report={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Unpublished static current-evidence website/docs draft,not promotion/publication/model qualification. Retained earlier diagnostic21/26 and current focus76 rejection at2/3;current final200 and fullHermes unfinished.','html_pages':len(pages),'new_internal_link_or_fragment_errors':new_issues,'baseline_issues':old,'changed_draft_paths':changed,'earlier_diagnostic_n':26,'earlier_diagnostic_strict_pass':21,'rejected_focus65_completed':1,'rejected_focus65_pass':0,'current_source_scripted_sdk_sessions':69,'current_source_Pi_tests':292,'actual_model_calls_from_package_checks':0,'frozen_source_inputs_verified':len(freeze['source_sha256']),'markdown_checks':checks,'baseline_site_sha256':{str(p.relative_to(root)):sha(p) for p in (root/'site').rglob('*') if p.is_file()},'candidate_gate':False,'release_candidate':False}
current=read(root/'bench/results/mellum_pi_kb_v76_intent_native_focus_20261204/rejected-prefix-closeout-v1.json');assert current['completed']==3 and current['strict_pass']==2 and current['incorrect_changed_final_documents']==1
report.update(historical_focus76_completed=3,historical_focus76_pass=2,historical_package_installed_files=46,historical_package_sdk_sessions=68)
assert '292 Pi tests' in html and '69 scripted SDK sessions' in html
assert len(pages)==13
out=root/'bench/results/mellum_release_docs_draft_v11_20261204/site-validation.json'
with out.open('x') as f:json.dump(report,f,indent=2);f.write('\n')
print({'pages':len(pages),'new_link_errors':len(new_issues),'markdown_files_checked':len(checks),'candidate_gate':False})
