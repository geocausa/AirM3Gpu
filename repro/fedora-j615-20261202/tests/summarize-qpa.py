from pathlib import Path
from collections import Counter
import re,sys,json
r=Path(sys.argv[1]); groups={}
for f in sorted(r.glob('*.cases')):
 name=f.stem; expected=set(f.read_text().splitlines()); q=r/(name+'.qpa')
 if not q.exists(): groups[name]={'expected':len(expected),'missing':len(expected),'status':'not_run'};continue
 s=q.read_text(errors='replace'); observed={}; duplicates=[]
 for case,body in re.findall(r'(?ms)^#beginTestCaseResult ([^\r\n]+)\r?\n(.*?)^#endTestCaseResult',s):
  result=re.search(r'<Result StatusCode="([^"]+)"',body)
  if case in observed:duplicates.append(case)
  observed[case]=result[1] if result else 'Unparsed'
 groups[name]={'expected':len(expected),'completed':len(observed),'results':dict(Counter(observed.values())),'missing':sorted(expected-observed.keys()),'unexpected':sorted(observed.keys()-expected),'duplicates':duplicates,'nonpass':{k:v for k,v in observed.items() if v not in ('Pass','NotSupported')}}
print(json.dumps(groups,indent=2))
