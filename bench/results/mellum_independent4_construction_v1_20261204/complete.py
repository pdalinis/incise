"""Continue the initial semantic construction after the CLI's scalar-only remedy."""
from pathlib import Path
source=Path(__file__).with_name('build.py').read_text()
prefix=source[:source.index("p=root('studio.md'")].replace('assert not folder.exists();folder.mkdir()','assert folder.exists()')
exec(compile(prefix,str(Path(__file__).with_name('build.py')),'exec'))
settings=root('nested.md','Firing record','---\nkiln:\n  ready: true\n  count: 6\n---\n\n')
mutate('section-append',settings,{'section':'Firing record','text':'Keep the readiness flag beside the run count.'})
for path in folder.glob('*.md'):call('check',path)
exec(compile(source[source.index('cases=[]'):],str(Path(__file__).with_name('build.py')),'exec'))
