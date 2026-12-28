"""Verify the published sentences and selection ledger against the six original RFC editions."""
import re,json,csv,hashlib,argparse
from pathlib import Path
docs=[8415,3261,3530,6733,4960,7540]
def screen(n,folder):
    lines=(folder / f'{n}.txt').read_text(encoding='utf-8-sig').splitlines()
    par=[];section='';out=[]
    def flush():
        s=' '.join(t.strip() for _,t in par)
        for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"\(])',s):
            if re.search(r'\b(?:MUST|SHALL) (?:send|transmit|deliver|forward|return|notify|inform)\b',sentence):
                out.append(dict(rfc=n,index=len(out)+1,section=section,paragraph_start=par[0][0],sentence=sentence))
        par.clear()
    # Remove pagination furniture while retaining original source line numbers.
    skip=set()
    for j,line in enumerate(lines):
        if not re.search(r'\[Page \d+\]\s*$',line): continue
        k=j+1
        while k<len(lines) and not lines[k].strip(): k+=1
        if k==len(lines) or not re.match(r'^RFC\s+\d+\s',lines[k]): continue
        end=k+1
        while end<len(lines) and not lines[end].strip(): end+=1
        start=j
        while start and not lines[start-1].strip(): start-=1
        if start and re.search(r'[.!?:]$',lines[start-1].strip()): start=j
        skip.update(range(start,end))
    for i,t in enumerate(lines,1):
        if i-1 in skip: continue
        if '[Page ' in t or re.match(r'^RFC\s+\d+\s',t):continue
        if not t.strip():flush();continue
        m=re.match(r'^(\d+(?:\.\d+)*\.?)\s+\S',t)
        if m:flush();section=m[1];continue
        par.append((i,t))
    flush();return out

def main():
    if not __debug__:
        raise SystemExit("Run without -O so that all checks are active.")
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder",type=Path,help="Folder with the six numbered RFC plain-text files")
    folder=parser.parse_args().folder
    here=Path(__file__).resolve().parent
    with (here.parent/'sources.csv').open(encoding='utf-8',newline='') as f:
        manifest=list(csv.DictReader(f))
    assert [x['file'] for x in manifest]==[f'{n}.txt' for n in docs]
    for row in manifest:
        raw=(folder/row['file']).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==row['sha256'],row['file']
    with (here/'screening.csv').open(encoding='utf-8',newline='') as f:
        rows=list(csv.DictReader(f))
    candidates=[x for n in docs for x in screen(n,folder)]
    assert len(rows)==len(candidates)==61
    refs={r['pair']:r for r in json.loads((here/'reference.json').read_text(encoding='utf-8'))}
    found=set()
    for row,candidate in zip(rows,candidates):
        for field in ('rfc','index','section','paragraph_start'):
            assert row[field]==str(candidate[field]).rstrip('.')
        assert hashlib.sha256(candidate['sentence'].encode()).hexdigest()==row['sentence_sha256']
        if row['outcome']=='selected':
            key=f"RFC{row['rfc']}-{int(row['index']):02}"
            assert refs[key]['original']==candidate['sentence']
            found.add(key)
    assert len(found)==12 and found==set(refs)
    print("Verified six RFC editions, 61 candidates and 12 selected source sentences.")

if __name__=='__main__':
    main()
