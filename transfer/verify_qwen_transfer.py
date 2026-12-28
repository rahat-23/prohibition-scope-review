"""Verify the three Qwen runs on affirmative source duties. Python 3.11+, no model needed."""
import argparse, csv, json, sys
from collections import Counter
from pathlib import Path
import direct
import direct_inputs
from verify import HERE, NAT, POS, OPP, IRR, CON, rows, read_jsonl, require, digest, combine, output
sys.path.insert(0,str(NAT))
import qwen_cpu

def load_run(name, folder, inputs):
    is_clause=name=='clause'
    module=qwen_cpu if is_clause else direct
    m=json.loads((folder/'manifest.json').read_text(encoding='utf8'))
    ref=json.loads((NAT/'qwen_manifest.json').read_text(encoding='utf8'))
    for f in ('model','revision','quantization','sha256','llama_server_sha256','template'):
        require(m[f]==ref[f], 'Unexpected Qwen release: '+f)
    require(digest(Path(module.__file__).read_bytes())==m['script_sha256'],'Runner changed')
    require(m['input_count']==72 and m['settings']['n_predict']==1 and m['settings']['temperature']==0,'Settings mismatch')
    frozen=json.loads((HERE/name/'manifest.json').read_text(encoding='utf8'))
    require(m['input_sha256']==frozen['input_sha256'],'Wrong input digest')
    if is_clause:
        require(m['protocol']==ref['protocol'] and m['labels']==ref['labels'],'Clause protocol changed')
        mapping=qwen_cpu.LABELS
        require(m['input_sha256']==json.loads((HERE/'nli.jsonl.manifest.json').read_text())['input_sha256'],'Different classifier inputs')
        decoded={'SUPPORT':'S','OPPOSE':'OP','IRRELEVANT':'IR'}
    else:
        mapping=direct.mapping(name)
        require(m['protocol']==direct.protocol(name),'Letter mapping or instruction changed')
        require(m['labels']=={c:[ord(c)-33] for c in 'ABCD'},'Letter token mismatch')
        decoded={k:k for k in mapping}
    require(mapping==m['verdict'] and m['arm']==('clause-level' if is_clause else 'direct'),'Verdict mapping changed')
    token={seq[0]:label for label,seq in m['labels'].items()}
    require(len(token)==len(mapping) and {str(k):v for k,v in token.items()}==m['head_ids'],'Code collision')
    data=read_jsonl(folder/'calls.jsonl')
    key=rows(HERE/('key.csv' if is_clause else 'direct_key.csv'))
    byid={r['id']:r for r in key}
    require(len(data)==len(key)==len(byid)==len({r['id'] for r in data})==72,'Incomplete or duplicate results')
    if inputs:
        ip=inputs/('clause.jsonl' if is_clause else 'direct.jsonl')
        require(digest(ip.read_bytes())==m['input_sha256'],'Prompt inputs differ')
        cases=module.prepare(ip)
        require(digest(module.canonical(cases))==m['canonical_inputs_sha256'],'Canonical digest differs')
        if not is_clause:
            rebuilt,keys=direct_inputs.build(inputs/'clause.jsonl')
            require(cases==rebuilt and [{k:str(v) for k,v in x.items()} for x in keys]==key,'Reconstructed views differ')
        for x,r in zip(sorted(cases,key=lambda a:(a['evidence'],a['query'],a['id'])),data,strict=True):
            k=byid[x['id']]
            require(x['id']==r['id'] and digest(x['query'])==k['query_sha256'] and digest(x['evidence'])==k['evidence_sha256'],'Source or order mismatch')
            msg=module.messages(x,m['protocol'])
            t=m['template'].format(system=msg[0]['content'],user=msg[1]['content'])
            require(r['messages_sha256']==digest(module.canonical(msg)) and r['prompt_sha256']==digest(t),'Prompt mismatch')
    ans={}
    for r in data:
        keyrow=byid[r['id']]
        require(len(r['token_ids'])==1 and r['valid'] and r['input_tokens']<4096,'Bad or missing output')
        lab=token[r['token_ids'][0]]
        require(r['raw_output']==decoded[lab] and lab==r['prediction'] and r['verdict']==mapping[lab],'Invalid decoding')
        g=(keyrow['pair'],keyrow['side']);j=int(keyrow['view'])
        require(j in (0,1,2) and j not in ans.setdefault(g,{}),'Bad view')
        ans[g][j]=mapping[lab]
    require(len(ans)==24 and all(len(d)==3 for d in ans.values()),'Incomplete triples')
    return ans

def compute(base,inputs):
    methods=['clause','forward','reverse']
    runs={k:load_run(k,base/k,inputs) for k in methods}
    refs={(r['pair'],r['side']):r for r in rows(HERE/'decisions.csv') if r['method']=='nli'}
    details=[];summary=[]
    for method in methods:
        subset=[]
        for unit,orig in sorted(refs.items()):
            a,b,c=[runs[method][unit][j] for j in range(3)]
            clause=method=='clause'
            u,v,w=(a,combine(a,b),combine(a,c)) if clause else (a,b,c)
            detail=dict(method=method,pair=unit[0],side=unit[1],rfc=orig['rfc'],editions=orig['editions'],
                        positive=a if clause else '',match=b if clause else '',other=c if clause else '',
                        alone=u,aligned=v,compatible=w,preserved=int(u==w==POS),false_conflict=int(w==CON),
                        complete=int((u,v,w)==(POS,CON,POS)),exact=int((a,b,c)==(POS,OPP,IRR)) if clause else '')
            if clause:require(detail['complete']-detail['exact']==int(detail['complete'] and c==POS),'Evidence identity failed')
            subset.append(detail)
        details.extend(subset)
        for g in ('all','shared','additional'):
            z=[r for r in subset if g in ('all',r['editions'])]
            def n(k,v=1):return sum(r[k]==v for r in z)
            def pairs(k):return sum(all(r[k] for r in z if r['pair']==p) for p in {r['pair'] for r in z})
            summary.append(dict(method=method,editions=g,duties=len(z),initial=n('alone',POS),genuine=n('aligned',CON),
                   false_conflict=n('false_conflict'),preserved=n('preserved'),triples=n('complete'),pairs_triples=pairs('complete'),
                   exact=n('exact') if clause else '',pairs_exact=pairs('exact') if clause else ''))
    # Compare failures on the same 24 duties, never by output row order.
    failed={m:{(r['pair'],r['side']) for r in details if r['method']==m and not r['complete']} for m in methods}
    joint=len(failed['reverse'] & failed['clause'])
    print('Duties failing under both clause and reversed direct review:',joint)
    if base==HERE:require(joint==1,'Unexpected shared failures')
    stability=[]
    for j,role in enumerate(['alone','aligned','compatible']):
        v=[(runs['forward'][g][j],runs['reverse'][g][j]) for g in refs]
        for (x,y),count in sorted(Counter(v).items()):
            stability.append(dict(view=role,forward=x,reverse=y,count=count))
    return {'qwen_decisions.csv':output(details),'qwen_summary.csv':output(summary),'code_comparison.csv':output(stability)}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs',type=Path,help='Directory with reconstructed clause.jsonl and direct.jsonl')
    p.add_argument('--runs',type=Path,default=HERE,help='Optional alternative folder containing clause, forward and reverse')
    p.add_argument('--export',type=Path,help='Write CSVs to a fresh folder')
    args=p.parse_args()
    files=compute(args.runs,args.inputs)
    if args.export:
        args.export.mkdir(parents=True,exist_ok=False)
        for k,v in files.items():(args.export/k).write_bytes(v)
    print(files['qwen_summary.csv'].decode(),files['code_comparison.csv'].decode(),sep='')
    for k,v in files.items():
        if not args.export or (HERE/k).exists():require((HERE/k).read_bytes()==v,'Result differs from archive: '+k)
    print('Checked 216 Qwen decisions from saved token IDs and both direct code mappings.')

