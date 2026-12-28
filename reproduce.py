"""Check the released analyses offline in a new temporary copy. No model downloads."""
from pathlib import Path
import argparse, csv, hashlib, os, shutil, subprocess, sys, tempfile
from collections import Counter

HERE=Path(__file__).resolve().parent

def integrity():
    for line in (HERE/'SHA256SUMS').read_text().splitlines():
        digest,name=line.split('  ',1)
        if hashlib.sha256((HERE/name).read_bytes()).hexdigest()!=digest:
            raise ValueError('Digest mismatch: '+name)

def read(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--figures',action='store_true',help='Also regenerate the three plots with Matplotlib')
    p.add_argument('--sources',type=Path,help='Also check a local folder with all 12 downloaded editions named by RFC number')
    p.add_argument('--protocol-sources',type=Path,help='Check the six earlier protocol texts in probes/sources.csv')
    args=p.parse_args()
    if sys.version_info<(3,11) or not __debug__:sys.exit('Use Python 3.11 or later without -O. The verified environment uses 3.12.')
    integrity()
    with tempfile.TemporaryDirectory() as tmpdir:
        folder=Path(tmpdir)
        root=folder/'supplement'
        listed=[line.split('  ',1)[1] for line in (HERE/'SHA256SUMS').read_text().splitlines()]
        for name in listed:
            (root/name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HERE/name,root/name)
        nat=root/'natural'
        ctrl=nat/'controlled'
        env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',MPLBACKEND='Agg',MPLCONFIGDIR=str(folder/'mpl'))
        def run(*args,cwd=root):
            print('Checking',Path(args[0]).name,flush=True)
            c=subprocess.run([sys.executable,'-B',*map(str,args)],capture_output=True,cwd=cwd,env=env,text=True)
            if c.returncode:
                print(c.stdout[-1800:], c.stderr, file=sys.stderr)
                raise RuntimeError('Verification stopped at '+str(args[0]))
        for f in ['verify','verify_frozen','analyze','verify_additions','verify_review','review72/verify','check_results']:
            run(f+'.py')
        run('reuse/three_views.py','export',folder/'blinded.jsonl')
        run('reuse/examples.py',folder/'examples')
        for f in ('phi_direct','qwen_items'):run('reuse/three_views.py','score',folder/'examples'/(f+'.jsonl'))
        run('score.py',cwd=nat)
        run('ranking.py',cwd=nat)
        for model in ('nli','qwen'):run('evaluate.py',model+'.jsonl','--check',model,cwd=nat)
        for f in ('build','declarative','score'):run(f+'.py',cwd=ctrl)
        run('score.py','--declarative',cwd=ctrl)
        for f in ('compare','check_aggregation'):run(f+'.py',cwd=ctrl)
        run('sensitivity.py')
        run('transfer/verify.py')
        run('transfer/verify_qwen_transfer.py')
        run('presentation/verify.py')
        run('addenda/scores.py')
        run('stress/check.py')
        run('stress/control.py')
        run('stress/parse_check.py')
        if args.sources:
            target=folder/'sources'
            target.mkdir()
            for r in read(nat/'documents.csv'):
                name=r['rfc']+'.txt'
                src=args.sources.resolve()/name
                if hashlib.sha256(src.read_bytes()).hexdigest()!=r['sha256']:raise ValueError('Wrong edition of '+name)
                shutil.copyfile(src,target/name)
            run('build_inputs.py',target,cwd=nat)
            run('verify_qwen.py',target/'paraphrase.jsonl','.',cwd=nat)
            run('score.py','--inputs',target,cwd=nat)
            run('sensitivity.py','--inputs',target/'paraphrase.jsonl')
            run('transfer/build.py',target,folder/'test')
            run('transfer/verify.py','--inputs',folder/'test/clause.jsonl')
            run('transfer/direct_inputs.py',folder/'test')
            run('transfer/verify_qwen_transfer.py','--inputs',folder/'test')
            run('presentation/verify.py','--inputs',folder/'test')
            run('natural/verify_qwen.py',folder/'test/clause.jsonl',root/'transfer/clause')
        if args.protocol_sources:
            run('probes/protocol/verify_sources.py',args.protocol_sources.resolve())
            seen=set()
            for source in read(root/'probes/sources.csv'):
                name=source['file']
                raw=(args.protocol_sources.resolve()/name).read_bytes()
                if hashlib.sha256(raw).hexdigest()!=source['sha256']:
                    raise ValueError('Unexpected edition of '+name)
                seen.add(name)
                if name=='8415.txt':
                    assert (root/'probes/dhcp_example.txt').read_text().strip() in ' '.join(raw.decode().split())
            assert len(seen)==6
            print('Six historical protocol editions and the DHCP example verified.')
        if args.figures:
            run('plot_results.py')
            run('plot_external.py',cwd=nat)
            for name in ('partition','prohibition','external'):
                f=root/'journal_figures'/(name+'.pdf')
                if f.read_bytes()!=(HERE/'journal_figures'/f.name).read_bytes():
                    print('Plot bytes differ for',f.name,'Check plotting versions and fonts before visual comparison.')
                else:print(name,'identical PDF')
        # Reconcile the 60 two-clause cases with the 48 additions in the core triples.
        kinds={'add_matching_prohibition','other_action_both_signs','add_wrong_action_prohibition','add_irrelevant_prohibition'}
        cases=[r for r in read(root/'analysis/cases.csv') if r['method']=='Qwen direct' and r['run']=='fixed' and r['variant'] in kinds]
        assert len(cases)==60 and all(r['pred']=='CONTRADICTED' for r in cases)
        assert sum(r['variant']!='other_action_both_signs' for r in cases)==48
        for m in ['Phi items','Qwen items']:
            role=[r for r in read(root/'analysis/addition_views.csv') if r['method']==m and r['run']=='fixed' and r['change']=='roles']
            assert len(role)==12 and all(r['verdict_matched']==r['verdict_other']=='CONFLICT' for r in role)
        assert Counter(r['original'] for r in read(root/'analysis/rfc_pairs.csv') if r['pair'].startswith('RFC') and r['method']=='strict')=={'CONTRADICTED':7,'SUPPORTED':5}
        for name in listed:
            if name.startswith(('analysis/','clause_audit/','review/','natural/results/','natural/controlled/results')) or name in ('natural/controlled/paired_frames.csv','natural/controlled/compatible_clauses.csv'):
                if (root/name).read_bytes()!=(HERE/name).read_bytes():raise ValueError('Recalculated result differs: '+name)
        print('All requested checks passed. No model inference performed.')
if __name__=='__main__':main()
