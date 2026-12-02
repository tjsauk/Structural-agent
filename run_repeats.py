"""Four new 120-minute paper-protocol runs, sequentially, with compact outputs."""
import argparse, hashlib, json, os, subprocess, sys
from datetime import datetime
from pathlib import Path
from analysis.summarize_repeats import extract, report, REFERENCE, read_json

ROOT=Path(__file__).resolve().parent
STEPS=216000
FILES=('experiment.py','simulation.py','memory_functions.py','Long_term_memory_functionsv9.py','koti pohjakuva.dxf','analyze.py','analysis/analyze_cycles.py','analysis/cycle_sensitivity.py','analysis/analyze_condition_lift.py','analysis/plot_condition_lift.py','analysis/summarize_repeats.py','run_repeats.py')
ENV=dict(os.environ,PYTHONHASHSEED='0',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',MPLBACKEND='Agg')

def hashes():return {f:hashlib.sha256((ROOT/f).read_bytes()).hexdigest() for f in FILES}
def save(p,x):
    tmp=p.with_suffix(p.suffix+'.tmp'); tmp.write_text(json.dumps(x,indent=2),encoding='utf-8');tmp.replace(p)
def call(script,*args):
    cmd=[sys.executable,str(ROOT/script),*map(str,args)];print('>',subprocess.list2cmdline(cmd),flush=True);subprocess.run(cmd,cwd=ROOT,env=ENV,check=True)
def preserve(p):
    if p.exists():
        target=p.with_name(p.name+'.incomplete_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'));p.rename(target);print('Preserved incomplete output:',target,flush=True)
def complete(p,item):
    try:
        m=read_json(p/'metadata.json');c=read_json(p/'checkpoint.json');s=read_json(p/'status.json')
        return (s['status']=='complete' and s['steps_completed']==STEPS and c['last_committed_t']==STEPS-1 and c['chunks']==720 and m['requested_steps']==STEPS and abs(m['dt']-1/30)<1e-10 and m['seed']==item['seed'] and abs(m['heading_deg']-item['heading_deg'])<1e-10 and (p/'final_patterns.jsonl.gz').is_file() and all(hashes()[k]==v for k,v in m['source_sha256'].items()))
    except (OSError,ValueError,KeyError):return False

def new_plan():
    return {'design':'Four additional independent runs; fixed environment, initial position and all algorithm settings; vary seed and heading, no knowledge-guided control.','steps_per_run':STEPS,'dt':1/30,'chunk':300,'source_sha256':hashes(),'runs':[{'name':f'repeat_{i:02d}','seed':20261127+i,'heading_deg':(180+i*137.507764)%360} for i in range(1,5)]}

# Only the two exact, originally shipped analysis/orchestration files may
# differ when resuming the pre-fix batch. Simulation and all other analysis
# source hashes and every experimental setting must still match.
LEGACY_HASHES = {
    'analysis/analyze_condition_lift.py': '34d72e912564a06593340055c3125394d75da7fa0159c752ea207124498fad93',
    'run_repeats.py': 'f5db95aded2187e8a74c322eca7d55d3971d67e1352b2b6a7c89f7a6b5e7ad60',
}

def resume_plan(batch):
    path=batch/'repeat_plan.json'
    plan=read_json(path)
    expected=new_plan()
    if plan==expected:
        return plan
    legacy=dict(expected,source_sha256=dict(expected['source_sha256'], **LEGACY_HASHES))
    if plan!=legacy:
        raise ValueError('Run plan or source hashes differ beyond the approved lift path bug fix; use the matching code version.')
    backup=batch/'repeat_plan.before_lift_path_fix.json'
    if backup.exists():
        if read_json(backup)!=plan:
            raise ValueError('Existing pre-fix plan backup does not match; refusing migration.')
    else:
        save(backup,plan)
    save(batch/'lift_path_fix.json',{'reason':'Directory path was shadowed by integer target ID; no algorithm or simulation changes.', 'previous_source_sha256':plan['source_sha256'], 'current_source_sha256':expected['source_sha256']})
    save(path,expected)
    print('Approved lift-analysis path fix: migrated batch plan; completed recordings and analysis stages are preserved.',flush=True)
    return expected

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--resume',type=Path,help='Resume a previously created repeat batch; incomplete individual runs restart from zero'); ap.add_argument('--output',type=Path,help='New batch directory'); ap.add_argument('--reference-check',action='store_true',help='Validate extraction of existing reference results without simulation');args=ap.parse_args()
    h=hashes(); original=read_json(ROOT/'reference_results'/'provenance.json')['recording_source_sha256']
    if any(h[k]!=v for k,v in original.items()):raise ValueError('Simulator or DXF differs from the original paper run. Use the supplied unmodified package.')
    reference=extract(REFERENCE)
    if args.reference_check:
        print(json.dumps(reference,indent=2));return
    if args.resume and args.output:ap.error('Use --resume OR --output')
    if args.resume:
        batch=args.resume.resolve(); plan=resume_plan(batch)
    else:
        batch=(args.output or ROOT/'results'/datetime.now().strftime('repeat_batch_%Y%m%d_%H%M%S')).resolve();batch.mkdir(parents=True,exist_ok=False);plan=new_plan();save(batch/'repeat_plan.json',plan)
    print('Batch:',batch,flush=True);print('To stop simulation at a step boundary, create STOP.txt in this directory. Remove it before resuming.',flush=True)
    # Batch stays local; only final compact result ZIP needs to be shared.
    if (batch/'STOP.txt').exists():raise RuntimeError('STOP.txt exists; remove before resuming.')
    results=[]
    for item in plan['runs']:
        d=batch/item['name'];d.mkdir(exist_ok=True); raw=d/item['name'];done=d/'metrics_complete.json'
        print('\n===',item['name'],item['seed'],item['heading_deg'],'===',flush=True)
        try:
            if not complete(raw,item):
                preserve(raw);call('experiment.py','--one','--output',raw,'--seconds',7200,'--chunk',300,'--seed',item['seed'],'--heading',item['heading_deg'],'--stop-file',batch/'STOP.txt')
                if not complete(raw,item):raise RuntimeError('Run incomplete or stopped; remove STOP.txt and resume batch.')
                # Invalidate analysis if this raw recording was regenerated.
                for name in ('base','cycles','condition_lift'):preserve(d/name)
                done.unlink(missing_ok=True)
                for name in ('base.ok','cycles.ok','condition_lift.ok'):(d/name).unlink(missing_ok=True)
            if not done.exists():
                for name,script,extra in [('base','analyze.py',[]),('cycles','analysis/analyze_cycles.py',[]),('condition_lift','analysis/analyze_condition_lift.py',[])]:
                    dest=d/name; ok=d/(name+'.ok')
                    if not ok.exists():
                        preserve(dest);call(script,raw,'--output',dest,*extra);ok.write_text('complete\n',encoding='utf-8')
                metrics=extract(d/'base'/item['name'],d/'cycles',d/'condition_lift');save(done,metrics)
            else: metrics=extract(d/'base'/item['name'],d/'cycles',d/'condition_lift')
            if metrics['seed']!=item['seed'] or abs(metrics['heading_deg']-item['heading_deg'])>1e-10:raise ValueError('Run metadata does not match planned run')
            results.append(metrics);save(batch/'progress.json',{'completed':len(results),'total':4,'status':'running'})
            if (batch/'STOP.txt').exists():raise RuntimeError('Stopped before next run.')
        except BaseException as e:
            save(batch/'progress.json',{'completed':len(results),'total':4,'status':'incomplete','current':item['name'],'error':str(e)});raise
    report(batch/'PAPER_RESULTS',reference,results,plan);save(batch/'progress.json',{'completed':4,'total':4,'status':'complete'})

if __name__=='__main__':main()
