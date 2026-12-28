"""Reconstruct the text screen from the RFC Editor plain-text editions."""
from pathlib import Path
import re,json,csv,hashlib,sys,urllib.request
ROOT=Path(__file__).resolve().parent
DOCUMENTS=[9111,9112,9114,4918,4791,7950,7644,8621,6121,5389,6458,5228]
def url(n):return f'https://www.rfc-editor.org/rfc/rfc{n}.txt'
def sha(v):return hashlib.sha256(v if isinstance(v,bytes) else v.encode()).hexdigest()
def content(p,n):
    raw=p.read_bytes()
    t=raw.decode('utf-8-sig').replace('\r\n','\n')
    assert 'Request for Comments: '+str(n) in t
    # Rejoin prose crossing RFC page boundaries.
    t=re.sub(r'\n+[^\n]*\[Page \d+\]\s*\f\s*RFC '+str(n)+r' [^\n]*\n+', '\n', t)
    return t
def scan(t,n):
    sections=[(m.start(),m[1]) for m in re.finditer(r'^((?:[0-9]+|[A-Z])(?:\.\d+)*)\. +[^\n]+',t,re.M)]
    hits=[]
    for m in re.finditer(r'(?:^|(?<=\n\n))(.+?)(?=\n\n|\Z)',t,re.S):
        block=m[1].strip('\n')
        if not block.strip():continue
        section=next((head for start,head in reversed(sections) if start<m.end()),'front')
        block=' '.join(block.split())
        parts=re.split(r'(?<!e\.g\.)(?<!i\.e\.)(?<!etc\.)(?<=[.!?]) +(?=[A-Z0-9"(])',block)
        for s in parts:
            cnt=len(re.findall(r'\bMUST NOT\b',s))
            if not cnt:continue
            nmodal=len(re.findall(r'\b(?:MUST|SHALL|MAY|SHOULD|REQUIRED|OPTIONAL|RECOMMENDED)\b',s))
            why=('length' if not (5<=len(s.split())<=48) else 'multiple normative terms' if nmodal!=1 else
                 'fragment or list marker' if s[-1] not in '.!?' or re.match(r'^(?:[o*+|-] |\d+\. )',s) or '|' in s else 'inspect')
            hits.append(dict(key=f'{n}-{len(hits)+1:02}',rfc=n,section=section,mentions=cnt,screen=why,digest=sha(s),text=s))
    assert sum(x['mentions'] for x in hits)==len(re.findall(r'\bMUST\s+NOT\b',t)),n
    return hits
def sources(directory):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    docs=[];hits=[]
    for n in DOCUMENTS:
        p=directory/f'{n}.txt'
        if not p.exists():
            with urllib.request.urlopen(url(n),timeout=90) as r:data=r.read()
            p.write_bytes(data)
        t=content(p,n)
        rows=scan(t,n)
        docs.append(dict(rfc=n,source=url(n),sha256=sha(p.read_bytes()),mentions=sum(x['mentions'] for x in rows),candidates=len(rows),inspect=sum(x['screen']=='inspect' for x in rows)))
        hits+=rows
    return docs,hits
if __name__=='__main__':
    folder=Path(sys.argv[1] if len(sys.argv)>1 else 'work')
    docs,hits=sources(folder)
    for row in docs:print(row['rfc'],row['mentions'],row['candidates'],row['inspect'])
    (folder/'candidates.json').write_text(json.dumps(hits,indent=2))
    (folder/'docs.json').write_text(json.dumps(docs,indent=2))
    (folder/'pool.txt').write_text(''.join(f"{r['key']} {r['section']} {r['text']}\n" for r in hits if r['screen']=='inspect'))

