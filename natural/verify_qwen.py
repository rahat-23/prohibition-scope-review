"""Check archived Qwen inputs, prompts and predictions without model downloads."""
import argparse
import json
from pathlib import Path
from qwen_cpu import LABELS, MODEL, REVISION, SHARDS, TEMPLATE, canonical, digest, messages, prepare, sha

def require(value, message):
    if not value:
        raise ValueError(message)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('--prompts',type=Path,default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    stored=(args.out/'qwen_manifest.json').is_file()
    manifest='qwen_manifest.json' if stored else 'manifest.json'
    raw='qwen.jsonl' if stored else 'calls.jsonl'
    m = json.loads((args.out/manifest).read_text(encoding='utf-8'))
    rows = [json.loads(line) for line in (args.out/raw).read_text(encoding='utf-8').splitlines() if line.strip()]
    cases = prepare(args.inputs)
    require(m['input_sha256']==sha(args.inputs), 'Input bytes differ')
    require(m['input_count']==len(cases)==len(rows), 'Unexpected count')
    require(m['canonical_inputs_sha256']==digest(canonical(cases)), 'Inputs differ')
    require(m['script_sha256']==sha(Path(__file__).with_name('qwen_cpu.py')), 'Inference script changed')
    require(m['revision']==REVISION and m['sha256']==SHARDS and m['model']==MODEL, 'Model mismatch')
    require(m['template']==TEMPLATE and m['verdict']==LABELS, 'Protocol mismatch')
    for field,filename in [('system','extension_system.txt'),('itemwise','extension_instruction.txt')]:
        require(m['protocol'][field]==(args.prompts/filename).read_text(encoding='utf-8').removesuffix('\n'),
                'Instruction mismatch')
    valid_count=0
    heads={z[0]:k for k,z in m['labels'].items()}
    require(len(heads)==3 and m['settings']['n_predict']==1,'Decision design differs')
    ordered=sorted(cases,key=lambda x:(x['evidence'],x['query'],x['id']))
    for r,x in zip(rows,ordered):
        msg = messages(x,m['protocol'])
        text = TEMPLATE.format(system=msg[0]['content'],user=msg[1]['content'])
        require(x['id']==r['id'] and r['messages_sha256']==digest(canonical(msg)) and r['prompt_sha256']==digest(text),
                'Case or prompt mismatch')
        ids=r['token_ids']
        label=heads.get(ids[0],'INVALID') if len(ids)==1 else 'INVALID'
        valid = label in LABELS
        require(r['valid']==valid and r['verdict']==LABELS.get(label,'INVALID') and
                r['prediction']==(label if valid else 'INVALID'),'Output mismatch')
        if valid:
            require(ids==m['labels'][label][:1], 'Unexpected first token')
            require(r['raw_output']=={'SUPPORT':'S','OPPOSE':'OP','IRRELEVANT':'IR'}[label],
                    'Unexpected decoded first token')
            require(0<r['input_tokens']<4096 and r['time']['predicted_n']==1, 'Length mismatch')
            valid_count+=1
    print(f'Checked {len(rows)} archived records with {valid_count} valid predictions. No inference performed.')

if __name__=='__main__':
    main()
