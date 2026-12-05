from pathlib import Path
import datetime,hashlib,json,time,urllib.request,subprocess
root=Path.cwd();out=Path(__file__).resolve().parent;records=[]
pr=json.loads(subprocess.check_output(['gh','api','repos/pdalinis/incise/pulls/79'],text=True));assert pr['merged'] and pr['head']['sha']=='a1835d03ee7ded582743d73e76f39b9feee4a5f0'
for rel in ['index.html','models/mellum-2-1-instruct/index.html','sitemap.xml']:
 url='https://pdalinis.github.io/incise/'+rel+'?verify='+str(time.time_ns());r=urllib.request.urlopen(urllib.request.Request(url,headers={'Cache-Control':'no-cache'}));data=r.read();local=(root/'site'/rel).read_bytes();assert data==local,rel
 records.append({'url':url,'status':r.status,'sha256':hashlib.sha256(data).hexdigest(),'matches_release_source':True})
result={'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Live HTTP HTML/XML byte checks against tested release source; no visual browser QA.','pull_request':pr['html_url'],'merge_commit':pr['merge_commit_sha'],'pages':records,'model_qualification_gate':False}
(out/'live-site-verification.json').write_text(json.dumps(result,indent=2)+'\n');print({'live_pages_verified':len(records),'merged':True})
