"""Direct evidence-set review with a four-way constrained class token. See README.md."""
from __future__ import annotations
import argparse
import datetime
import hashlib
import http.client
import json
import mmap
import platform
import socket
import subprocess
import time
from pathlib import Path

MODEL = 'Qwen/Qwen2.5-7B-Instruct-GGUF'
REVISION = 'bb5d59e06d9551d752d08b292a50eb208b07ab1f'
SHARDS = {
    'qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf': 'dfce12e3862a5283ccfb88221b48480e58745165de856439950d0f22590580db',
    'qwen2.5-7b-instruct-q4_k_m-00002-of-00002.gguf': '539cf93f78e887edea1c04e2d7d8cdaca9d01dae9c9025bcb8accbe29df3d72a',
}
RUNTIME = 'b13638'
LABELS = {}
TEMPLATE = '<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{user}<|im_end|>\n<|im_start|>assistant\n'
def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',',':'), allow_nan=False)

def sha(path):
    with path.open('rb') as f:
        with mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as buf:
            return hashlib.sha256(buf).hexdigest()

def digest(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()

def messages(case, proto):
    payload = {'query':case['query'], 'evidence':[{'id':'E'+str(i+1),'text':v} for i,v in enumerate(case['evidence'].splitlines())]}
    return [{'role':'system','content':proto['system']},
            {'role':'user','content':proto['itemwise']+'\nINPUT:\n'+canonical(payload)}]

def prepare(cases):
    records = []
    seen = set()
    for line in cases.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        if any(not isinstance(obj.get(k),str) or not obj[k].strip() for k in ('id','query','evidence')):
            raise ValueError('Each id, query and evidence field must be a nonempty string')
        if obj['id'] in seen:
            raise ValueError(f"Duplicate ID {obj['id']}")
        seen.add(obj['id'])
        if any('<|im_' in obj[k] for k in ('query','evidence')):
            raise ValueError('Unexpected template marker in input')
        records.append({k:obj[k] for k in ('id','query','evidence')})
    if not records:
        raise ValueError('No inputs')
    return records

def call(port, path, body=None):
    c = http.client.HTTPConnection('127.0.0.1',port,timeout=650)
    try:
        if body is None:
            c.request('GET',path)
        else:
            c.request('POST',path,canonical(body).encode('utf-8'),{'Content-Type':'application/json'})
        reply = c.getresponse()
        data = reply.read()
        if reply.status != 200:
            raise RuntimeError(f'HTTP {reply.status} on {path}: {data[:300]!r}')
        return json.loads(data)
    finally:
        c.close()

def serve(args, cases, proto, log):
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        port = s.getsockname()[1]
    flags = ['--offline','--host','127.0.0.1','--port',str(port),'--no-ui',
             '--no-warmup','-ngl','0','--parallel','1','--cache-prompt','--cache-ram','64',
             '--ctx-size','4096','--threads','3','--threads-batch','3','--poll','0','--poll-batch','0',
             '--batch-size','512','--ubatch-size','512']
    server = args.server.resolve()
    version = subprocess.run([str(server),'--version'],capture_output=True,text=True,check=True)
    version_text = (version.stdout+version.stderr).strip()
    if '13638' not in version_text:
        raise ValueError('Expected llama.cpp build 13638')
    model = args.models.resolve()/next(iter(SHARDS))
    p = subprocess.Popen([str(server),'-m',str(model)]+flags,stdout=log,stderr=subprocess.STDOUT)
    try:
        for attempt in range(360):
            if p.poll() is not None:
                raise RuntimeError('Local server exited. See the local log.')
            try:
                if call(port,'/health').get('status')=='ok':
                    break
            except (RuntimeError,OSError,http.client.HTTPException):
                pass
            time.sleep(.5)
        else:
            raise TimeoutError('Local runtime failed to start')
        def encode(s,special):
            return call(port,'/tokenize',dict(content=s, add_special=False, parse_special=special))['tokens']
        encodings = {k:encode(k,False) for k in LABELS}
        if any(call(port,'/detokenize',{'tokens':v})['content']!=k for k,v in encodings.items()):
            raise ValueError('Label tokenization mismatch')
        grammar = 'root ::= '+' | '.join(' '.join(f'<[{i}]>' for i in seq) for seq in encodings.values())
        # Each legal continuation begins with a different token. Mask once and
        # record its ID rather than generating the deterministic remainder.
        heads={v[0]:k for k,v in encodings.items()}
        if len(heads)!=4 or any(len(v)!=1 for v in encodings.values()): raise ValueError("Canonical first tokens overlap")
        settings = dict(temperature=0, top_k=0, top_p=1.0, min_p=0.0,
                        repeat_penalty=1.0, seed=0, n_predict=1, stream=False,
                        grammar=grammar, return_tokens=True, cache_prompt=True)
        run_info = {
            'model':MODEL,'revision':REVISION,'quantization':'Q4_K_M','sha256':SHARDS,
            'arm':'direct','decision':'greedy canonical first token','head_ids':heads,'evidence_id':'position','verdict':LABELS,'labels':encodings,
            'protocol':{'system':proto['system'],'itemwise':proto['itemwise']},
            'template':TEMPLATE,'settings':settings,'flags':flags[:4]+['[loopback port]']+flags[5:],
            'build':version_text,'llama_server_sha256':sha(server),
            'machine':platform.machine(),'python':platform.python_version(),
            'input_sha256':sha(args.inputs),'input_count':len(cases),
            'canonical_inputs_sha256':digest(canonical(cases)),
            'script_sha256':sha(Path(__file__)),
            'started_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        (args.out/'manifest.json').write_text(json.dumps(run_info,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        with (args.out/'calls.jsonl').open('x',encoding='utf-8') as out:
            # Group inputs by common text prefix without consulting labels.
            ordered=sorted(cases,key=lambda x:(x['evidence'],x['query'],x['id']))
            for idx,case in enumerate(ordered,1):
                msg = messages(case,proto)
                text = TEMPLATE.format(system=msg[0]['content'],user=msg[1]['content'])
                tokens = encode(text,True)
                if tokens[0]!=151644 or tokens.count(151644)!=3 or tokens.count(151645)!=2:
                    raise ValueError('ChatML tokenizer error')
                if len(tokens)+settings['n_predict']>4096:
                    raise ValueError('Input too long. No truncation allowed.')
                reply = call(port,'/completion',dict(settings,prompt=tokens))
                raw = reply['content']
                ids=reply.get('tokens') or []
                label=heads.get(ids[0],'INVALID') if len(ids)==1 else 'INVALID'
                valid=label in LABELS
                if reply.get('truncated'):raise ValueError("Unexpected truncation")
                if valid and raw!=call(port,'/detokenize',{'tokens':ids})['content']:
                    raise ValueError('Unexpected emitted token')
                record = dict(id=case['id'],messages_sha256=digest(canonical(msg)),prompt_sha256=digest(text),
                              input_tokens=len(tokens),token_ids=reply.get('tokens'),
                              raw_output=raw,valid=valid,prediction=label if valid else 'INVALID',
                              verdict=LABELS.get(label,'INVALID'),stop_type=reply.get('stop_type'),
                              time=reply.get('timings',{}))
                out.write(canonical(record)+'\n')
                out.flush()
                print(f'Completed {idx}/{len(cases)}',flush=True)
    finally:
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=12)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()

def mapping(code):
    return dict(zip('ABCD' if code=='forward' else 'DCBA',['SUPPORTED','CONTRADICTED','INSUFFICIENT','CONFLICT']))
def protocol(code):
    preamble = """Judge a proposed positive requirement using only the supplied evidence.
A clause applies only if it governs the same behavior or property, including the affected parties, objects and conditions where specified. Consider equivalent wording. Ignore restrictions that govern another duty.
Use SUPPORTED if at least one clause requires the proposed behavior and none prohibits it. Use CONTRADICTED if at least one clause prohibits it and none requires it. Use INSUFFICIENT if no clause establishes or prohibits it. Use CONFLICT if the evidence both requires and prohibits the proposed behavior under the same conditions.
Answer with exactly one letter. Use the following mapping."""
    return dict(system=preamble+'\n'+'\n'.join(k+' = '+v for k,v in sorted(mapping(code).items())),
                itemwise='Read the proposed requirement and the evidence. Select A, B, C or D.')
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs',type=Path)
    parser.add_argument('out',type=Path,help='New directory for manifest and raw calls')
    parser.add_argument('--server',required=True,type=Path,help='llama-server executable from b13638')
    parser.add_argument('--models',required=True,type=Path,help='Directory containing both Q4_K_M shards')
    parser.add_argument('--code',choices=['forward','reverse'],required=True)
    args=parser.parse_args()
    cases=prepare(args.inputs)
    proto=protocol(args.code)
    LABELS.update(mapping(args.code))
    for filename,expected in SHARDS.items():
        if sha(args.models/filename)!=expected:
            raise ValueError(f'Unexpected model digest for {filename}')
    args.out.mkdir(parents=True,exist_ok=False)
    with (args.out/'local.log').open('xb') as log:
        serve(args,cases,proto,log)
if __name__=='__main__':
    main()
