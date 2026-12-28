"""Reconstruct affirmative RFC comparisons from pinned editions with no labels in inputs."""
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent/'natural'))
from screen import content


def candidates(t):
    a = ' '.join(t.split())
    parts = re.split(r'(?<!e\.g\.)(?<!i\.e\.)(?<!etc\.)(?<=[.!?]) +(?=[A-Z0-9"(])', a)
    return [s for s in parts if len(s.split()) <= 30 and re.search(r'\bMUST (?!NOT )',s)
            and re.match(r'^(?:[TA](?:n|he)? |(?:If|When) )',s)
            and not re.search(r'\b(?:MAY|SHOULD|NOT|REQUIRED|OPTIONAL|RECOMMENDED)\b',s)]


def digest(x):
    if isinstance(x, str):
        x = x.encode('utf-8')
    return hashlib.sha256(x).hexdigest()


def produce(directory):
    with (HERE.parent/'natural/documents.csv').open(encoding='utf8') as f:
        docs = {r['rfc']:r['sha256'] for r in csv.DictReader(f)}
    with (HERE/'duties.psv').open(encoding='utf8') as f:
        selected = list(csv.DictReader(f,delimiter='|'))
    clauses, key, seen = [], [], set()
    for row in selected:
        n = row['rfc']
        p = directory/(n+'.txt')
        if digest(p.read_bytes()) != docs[n]:
            raise ValueError('Wrong RFC edition '+n)
        t = content(p,n)
        items = candidates(t)
        one = ' '.join(t.split())
        pair = [items[int(row[i])] for i in 'ab']
        for x in pair:
            if x.count('MUST ') != 1 or x in seen or one.count(x) != 1:
                raise ValueError('Nonunique sentence or modal')
            seen.add(x)
        for j, side in enumerate('ab'):
            query = row['proposal_'+side]
            d = pair[j]
            b = d.replace('MUST ','MUST NOT ')
            c = pair[1-j].replace('MUST ','MUST NOT ')
            if any((b.replace('MUST NOT ','MUST ') != d, c.replace('MUST NOT ','MUST ') == d)):
                raise ValueError('Invalid structural control')
            for view, ev in enumerate([d,b,c]):
                i = digest(query+'\n'+ev+' clause')[:18]
                clauses.append(dict(id=i,evidence=ev,query=query))
                key.append(dict(id=i,pair=row['pair'],side=side,rfc=n,start=one.index(d),
                                source_sha256=digest(d),view=view,query_sha256=digest(query),
                                evidence_sha256=digest(ev),
                                normalized_sha256=digest(ev.replace('MUST NOT ','MUST '))))
    if len({r['id'] for r in key}) != 72 or len(seen)!=24 or len({k['rfc'] for k in key})!=8:
        raise ValueError('Unexpected sample')
    return clauses,key


def emit(folder,source):
    folder.mkdir(parents=True,exist_ok=True)
    a,rows = produce(source)
    encoded = ''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in sorted(a,key=lambda r:r['id']))
    (folder/'clause.jsonl').write_bytes(encoded.encode('utf8'))
    with (folder/'key.csv').open('w',newline='',encoding='utf8') as f:
        w = csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    if (HERE/'key.csv').exists() and (folder/'key.csv').read_bytes() != (HERE/'key.csv').read_bytes():
        raise ValueError('Reconstructed key differs')
    print('24 affirmative sentences and 72 single-clause prompts reconstructed.')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Usage: python build.py RFC_DIRECTORY OUTPUT_DIRECTORY')
    if Path(sys.argv[2]).resolve() == HERE:
        raise SystemExit('Use a separate output directory.')
    emit(Path(sys.argv[2]),Path(sys.argv[1]))
