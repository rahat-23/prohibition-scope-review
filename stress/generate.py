"""Enumerate finite states and create label-free DeBERTa inputs. Standard library."""
from pathlib import Path
from itertools import product
import hashlib, json, csv, io, sys

# A and B are simultaneous independent components. Every state combination is legal.
LEXICON = [
 ("primary link","backup link","open","closed","gateway","status report","controller"),
 ("input channel","output channel","active","inactive","router","routing update","monitor"),
 ("front door","rear door","locked","unlocked","sensor","alarm message","console"),
 ("local cache","remote cache","enabled","disabled","client","version number","server"),
 ("first pump","second pump","running","stopped","controller","flow reading","recorder"),
 ("upper valve","lower valve","open","closed","monitor","pressure reading","supervisor"),
 ("main queue","reserve queue","empty","full","scheduler","load report","dispatcher"),
 ("left motor","right motor","running","stopped","drive","speed sample","logger"),
 ("east node","west node","online","offline","broker","node report","dashboard"),
 ("read port","write port","enabled","disabled","adapter","health report","manager"),
 ("first buffer","second buffer","empty","full","encoder","frame counter","decoder"),
 ("local agent","remote agent","online","offline","coordinator","heartbeat","directory")]
STATES=list(product((0,1),repeat=2))
def identity(q,p):
    return hashlib.sha256((q+"\n"+p).encode()).hexdigest()[:20]
def generate():
    prompts, cases = {}, []
    for i,(u,v,lo,hi,actor,obj,recipient) in enumerate(LEXICON,1):
        def condition(k,val):
            return "the "+(u,v)[k]+" is "+(lo,hi)[val]
        def obligation(test,negative):
            return "When "+test+", the "+actor+" must "+("not " if negative else "")+"send the "+obj+" to the "+recipient+"."
        def sentence(k,val):
            return obligation(condition(k,val),True)
        for state in STATES:
            for order in ((0,1),(1,0)):
                q=obligation(" and ".join(condition(k,state[k]) for k in order),False)
                def record(p):
                    key=identity(q,p)
                    item=dict(id=key,query=q,evidence=p)
                    if prompts.setdefault(key,item)!=item:raise ValueError("ID collision")
                    return key
                for restrict in STATES:
                    cover=[{x for x in STATES if x[k]==restrict[k]} for k in range(2)]
                    hit=tuple(int(state in sy) for sy in cover)
                    assert hit==tuple(int(a==b) for a,b in zip(state,restrict))
                    assert all(len(s)==2 for s in cover) and len(cover[0]&cover[1])==1
                    a,b=(sentence(k,restrict[k]) for k in range(2))
                    cases.append(dict(frame=i,state=''.join(map(str,state)),query_order='AB' if order[0]==0 else 'BA',
                         guards=''.join(map(str,restrict)),gold=''.join(map(str,hit)),
                         A=record(a),B=record(b),AB=record(a+" "+b),BA=record(b+" "+a)))
    assert len(prompts)==1152 and len(cases)==384
    return prompts,cases
def csv_bytes(items):
    stream=io.StringIO(newline="")
    writer=csv.DictWriter(stream,fieldnames=list(items[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(items)
    return stream.getvalue().encode("utf-8")
def inputs(prompts):
    return ''.join(json.dumps(prompts[k],sort_keys=True)+"\n" for k in sorted(prompts)).encode()
if __name__=="__main__":
    dest=Path(sys.argv[1])
    dest.mkdir(parents=True,exist_ok=True)
    prompts,cases=generate()
    for name,body in (("inputs.jsonl",inputs(prompts)),("key.csv",csv_bytes(cases))):
        with (dest/name).open("xb") as f:f.write(body)
    print("Wrote",len(prompts),"unique inputs and",len(cases),"paired records.")

