"""24 simulated hours, compact lift-only recording and forward evaluation."""
import argparse, csv, json, os, platform, sys, time, traceback, zipfile
from array import array
from collections import defaultdict
from collections.abc import MutableMapping
from datetime import datetime
from pathlib import Path
import numpy as np
import experiment as ex
import Long_term_memory_functionsv9 as ltm

ROOT=Path(__file__).resolve().parent
HZ=30; GUARD=300; WINDOW=36*60*HZ; TOTAL=24*3600*HZ
HORIZONS=(1,3,15,30,60,150,300)
SOURCE_FILES=('experiment.py','simulation.py','memory_functions.py','Long_term_memory_functionsv9.py','koti pohjakuva.dxf','long_lift.py','analysis/long_lift_report.py')

class Registry:
    def __init__(self): self.ids={}; self.keys=[]; self.sources={}; self.source_ids=[]
    def get(self,key):
        i=self.ids.get(key)
        if i is None:
            i=len(self.keys); self.ids[key]=i; self.keys.append(key)
            self.source_ids.append(self.source(key[0]))
        return i
    def source(self,label):
        label=tuple(label)
        if label not in self.sources: self.sources[label]=len(self.sources)
        return self.sources[label]
    def identity(self,label,rules): return self.get((tuple(label),ex.freeze(ltm.SemanticMemory.make_ruletuple(None,rules))))
    def export(self):return [{'id':i,'label':k[0],'signature':k[1]} for i,k in enumerate(self.keys)]

class PackedContexts(MutableMapping):
    """Lossless mapping time -> (member set, insertion-ordered latest-time dict).
    Keep the original algorithm's keys and values on read; store just integer pairs.
    No history eviction. A fresh value is safe: the original implementation does
    not mutate retrieved context objects. Dict iteration order is preserved.
    """
    def __init__(self,reg,old):
        self.reg=reg; self.data={}
        for k,v in old.items(): self[k]=v
    def __getitem__(self,t):
        a=array('I');a.frombytes(self.data[t]);d={self.reg.keys[a[i]]:int(a[i+1]) for i in range(0,len(a),2)}
        return set(d),d
    def __setitem__(self,t,v):
        members,d=v
        if members!=set(d): raise ValueError('Context membership mismatch')
        a=array('I')
        for k,u in d.items():a.extend((self.reg.get(k),int(u)))
        self.data[t]=a.tobytes()
    def __delitem__(self,t):del self.data[t]
    def __iter__(self):return iter(self.data)
    def __len__(self):return len(self.data)

class Capture:
    def __init__(self,reg,compact=True):self.reg=reg; self.compact=compact; self.windows={}; self.events=0
    def pattern(self,p,t,evaluation):
        if self.compact and not isinstance(p.activation_sequences,PackedContexts):
            p.activation_sequences=PackedContexts(self.reg,p.activation_sequences)
            p.deactivation_sequences=PackedContexts(self.reg,p.deactivation_sequences)
    def snapshot(self,ep,snapshot,vector,events,eligible):
        self.events+=len(events)
        if not self.windows:return
        t=int(vector[-1]);y=a=p=0
        buffer=[(self.reg.identity(label,rules),u) for label,rules,u in ep.event_buffer]
        for label,_,on,rules in events:
            if on:y|=1<<self.reg.identity(label,rules)
        for label,(inst,on,used) in ep.old_instances.items():
            p|=1<<self.reg.source(label)
            if on:a|=1<<self.reg.identity(label,inst.get_rules())
        for start,rows in self.windows.items():
            if t!=start+len(rows): raise ValueError(f'Capture frame mismatch {t} != {start+len(rows)}')
            b=0
            for k,u in buffer:
                if u>=start:b|=1<<k
            rows.append((b,y,a,p))

def freeze_model(agent,reg):
    model={}
    for p in ex.patterns(agent.LTM):
        target=reg.identity(p.labels,p.rules);cores=defaultdict(list)
        for c,ts in p.activation_selection:
            if c:cores[tuple(sorted(reg.get(k) for k in c))].append(ts)
        valid={}
        for c,groups in cores.items():
            # Exact union count; avoid copying very long single support lists.
            if len(groups)==1: n=len(set(groups[0]))
            else:n=len(set().union(*groups))
            if n>=2:valid[c]=n
        if valid:model[target]=valid
    return model

def bool_matrix(values,width):
    nbytes=max(1,(width+7)//8)
    buf=b''.join(int(v).to_bytes(nbytes,'little') for v in values)
    return np.unpackbits(np.frombuffer(buf,np.uint8).reshape(len(values),nbytes),axis=1,bitorder='little')[:,:width].astype(bool)

def save_window(path,rows,reg):
    # Only the four bit masks needed for lift, not positions, fields, or pattern deltas.
    nids=len(reg.keys);ns=len(reg.sources)
    arrays=[bool_matrix([r[j] for r in rows],nids if j<3 else ns) for j in range(4)]
    np.savez_compressed(path,**{name:np.packbits(a,axis=1,bitorder='little') for name,a in zip(('buffer','activation','active','source'),arrays)},nids=nids,nsources=ns)
    return arrays

def read_window(path):
    with np.load(path,allow_pickle=False) as z:
        return [np.unpackbits(z[name],axis=1,bitorder='little')[:,:int(z['nids'] if j<3 else z['nsources'])].astype(bool) for j,name in enumerate(('buffer','activation','active','source'))]

def evaluate(models,arrays,source_ids,window_start,mode,guard=GUARD,horizons=HORIZONS):
    B,Y,A,P=arrays; H,M=Y.shape; ts=np.arange(H); valid=(ts>=guard)&(ts<H-guard)
    eligible=P[:,np.asarray(source_ids[:M],dtype=int)]&~A&~Y&valid[:,None]
    wait=np.full((H,M),H+max(horizons)+1,np.int32)
    for p in range(M):
        ev=np.flatnonzero(Y[:,p]);ix=np.searchsorted(ev,ts,side='right');ok=ix<len(ev);wait[ok,p]=ev[ix[ok]]-ts[ok]
    den=eligible.sum(0)
    future={h:wait<=h for h in horizons}
    baseline={h:np.divide((f&eligible).sum(0),den,out=np.zeros(M,float),where=den>0) for h,f in future.items()}
    out=[];summ=[]
    for cp,model in sorted(models.items()):
        rr={h:[] for h in horizons}
        for p,cores in sorted(model.items()):
            if p>=M:continue
            for c,support in sorted(cores.items()):
                if max(c)>=M:continue
                q=B[:,list(c)].all(1);on=q&~np.r_[False,q[:-1]]&eligible[:,p];n=int(on.sum())
                if not n:continue
                for h in horizons:
                    hits=int((on&future[h][:,p]).sum());b=float(baseline[h][p]);expected=n*b;lift=hits/n/b if b else None;qual=n>=30 and expected>=10
                    row=dict(evaluation=mode,checkpoint_s=cp/HZ,test_start_s=window_start/HZ,test_end_s=(window_start+H)/HZ,horizon_s=h/HZ,target=p,core=' '.join(map(str,c)),support=support,n=n,hits=hits,baseline_n=int(den[p]),baseline=b,expected=expected,rate=hits/n,lift=lift,qualified=qual)
                    rr[h].append(row);out.append(row)
        for h,rows in rr.items():
            n=sum(r['n'] for r in rows);hits=sum(r['hits'] for r in rows);exp=sum(r['expected'] for r in rows);qual=[r for r in rows if r['qualified']];above=[r for r in qual if r['lift']>1];hi=[r for r in qual if r['lift']>=1.5]
            summ.append(dict(evaluation=mode,checkpoint_s=cp/HZ,checkpoint_h=cp/HZ/3600,test_start_s=window_start/HZ,test_end_s=(window_start+H)/HZ,horizon_s=h/HZ,frozen_cores=sum(map(len,model.values())),evaluated_cores=len(rows),n=n,hits=hits,expected=exp,baseline=exp/n if n else None,rate=hits/n if n else None,aggregate_lift=hits/exp if exp else None,qualified=len(qual),above_one=len(above),above_one_share=len(above)/len(qual) if qual else None,at_least_1_2=sum(r['lift']>=1.2 for r in qual),at_least_1_5=len(hi),at_least_1_5_share=len(hi)/len(qual) if qual else None,median_lift=float(np.median([r['lift'] for r in qual])) if qual else None,qualified_targets=len({r['target'] for r in qual}),above_one_targets=len({r['target'] for r in above})))
    return out,summ

def csv_write(path,rows,append=False):
    if not rows:return
    existed=path.exists() and append
    with path.open('a' if append else 'w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));
        if not existed:w.writeheader()
        w.writerows(rows)

def serial(models):return {str(cp):[[p,list(c),n] for p,cs in sorted(m.items()) for c,n in sorted(cs.items())] for cp,m in models.items()}

def restore(data):
    out={}
    for cp,rows in data.items():
        d=defaultdict(dict)
        for p,c,n in rows:d[p][tuple(c)]=n
        out[int(cp)]=dict(d)
    return out

def run(args):
    total=TOTAL if not args.quick else 3600
    window=WINDOW if not args.quick else 1200
    guard=GUARD if not args.quick else 15
    horizons=HORIZONS if not args.quick else (1,3,15)
    tail=total-window
    # 10 s, 30 s, 1, 2, 5, 12, 24, 36, 48, 60, 72, 84 min; hourly then final freeze.
    if args.quick: checkpoints=[300,600,1200,1800,2400];rolling=[1200,1800]
    else:
        checkpoints=sorted(set([300,900,1800,3600,9000]+[21600*i for i in range(1,8)]+[3600*HZ*i for i in range(1,24)]+[tail]));rolling=[3600*HZ*i for i in range(1,24)]
        # The 23-h window overlaps the final window; they are captured independently.
    dest=(args.output or ROOT/'results'/datetime.now().strftime('long_lift_%Y%m%d_%H%M%S')).resolve();dest.mkdir(parents=True,exist_ok=False)
    out=dest/'LIFT_RESULTS';out.mkdir(); cache=dest/'lift_only';cache.mkdir()
    meta=dict(protocol='long-lift-v1',quick=args.quick,steps=total,simulated_hours=total/HZ/3600,hz=HZ,window_steps=window,guard_steps=guard,horizon_steps=list(horizons),seed=args.seed,heading=args.heading,initial_position=[6,5.5],checkpoints=checkpoints,rolling_checkpoints=rolling,common_test_start=tail,packed_contexts=not args.original_storage,source_sha256={f:ex.sha(ROOT/f) for f in SOURCE_FILES},python=sys.version,platform=platform.platform(),numpy=np.__version__,pythonhashseed=os.environ.get('PYTHONHASHSEED'))
    ex.atom_json(out/'run_manifest.json',meta)
    reg=Registry();env,agent=ex.make_agent(args.seed,args.heading);cap=Capture(reg,not args.original_storage);agent.LTM.recorder=cap
    models={};start=time.monotonic();done=0;status='running';err=None
    def state():ex.atom_json(out/'status.json',dict(status=status,steps_completed=done,total_steps=total,simulated_hours=done/HZ/3600,wall_seconds=time.monotonic()-start,error=err))
    def dump_models():
        ex.atom_json(out/'frozen_cores.json',serial(models));ex.atom_json(out/'identities.json',reg.export())
        ex.atom_json(cache/'source_index.json',{'sources':[list(k) for k in reg.sources],'source_ids':reg.source_ids})
    def result(cpmodels,arrays,wstart,mode):
        rows,summary=evaluate(cpmodels,arrays,reg.source_ids,wstart,mode,guard,horizons)
        csv_write(out/'lift_by_core.csv',rows,True);csv_write(out/'lift_development.csv',summary,True)
    print('Output:',dest,flush=True);state()
    try:
        for i in range(total):
            if (dest/'STOP.txt').exists():status='stopped';break
            if i in checkpoints:
                models[i]=freeze_model(agent,reg);dump_models()
                print(f'Frozen {i/HZ/60:.2f} min: {sum(map(len,models[i].values()))} repeated cores',flush=True)
            if i in rolling or i==tail:
                cap.windows[i]=[]
            env.update();t=agent.STM.encoder-1
            if t!=i:raise ValueError(f'Timestamp mismatch {t} vs {i}')
            agent.LTM.point_memory.pop(t-30,None);agent.LTM.instance_buffer.pop(t-1,None)
            done=i+1
            for wstart in [w for w,rows in cap.windows.items() if len(rows)==window]:
                rows=cap.windows.pop(wstart)
                p=cache/f'window_{wstart:09d}.npz';arrays=save_window(p,rows,reg);dump_models()
                result(models if wstart==tail else {wstart:models[wstart]},arrays,wstart,'common_final' if wstart==tail else 'forward_36min')
                del arrays,rows
                print(f'Completed lift window {wstart/HZ/3600:.3f} h',flush=True)
            if done%9000==0 or done==total:
                ps=ex.patterns(agent.LTM)
                csv_write(out/'progress.csv',[dict(steps=done,simulated_hours=done/HZ/3600,wall_seconds=time.monotonic()-start,events=cap.events,patterns=len(ps),activation_sets=sum(len(p.activation_selection) for p in ps),deactivation_sets=sum(len(p.deactivation_selection) for p in ps),stored_contexts=sum(len(p.activation_sequences)+len(p.deactivation_sequences) for p in ps))],True)
                state();print(f'{done:,}/{total:,} | {done/HZ/3600:.3f} sim h | {(time.monotonic()-start)/3600:.3f} wall h',flush=True)
        if done==total:status='complete'
    except KeyboardInterrupt:status='interrupted';err='KeyboardInterrupt'
    except BaseException:status='failed';err=traceback.format_exc();print(err,file=sys.stderr,flush=True)
    finally:
        state();dump_models()
        if (out/'lift_development.csv').exists():
            from analysis.long_lift_report import report
            report(out,ROOT/'reference_results'/'run_01'/'condition_lift'/'condition_lift_summary.csv')
        with zipfile.ZipFile(dest/'LIFT_RESULTS.zip','w',zipfile.ZIP_DEFLATED) as z:
            for f in sorted(out.iterdir()):
                if f.is_file():z.write(f,f.name)
        print('Status:',status,'; send:',dest/'LIFT_RESULTS.zip',flush=True)
    return 0 if status=='complete' else 1

def reanalyze(path,output):
    path=path.resolve(); cache=path/'lift_only'; old=path/'LIFT_RESULTS'
    meta=json.loads((old/'run_manifest.json').read_text(encoding='utf8'));status=json.loads((old/'status.json').read_text(encoding='utf8'))
    models=restore(json.loads((old/'frozen_cores.json').read_text(encoding='utf8')));idx=json.loads((cache/'source_index.json').read_text(encoding='utf8'))
    output=output.resolve();output.mkdir(parents=True,exist_ok=False)
    import shutil
    for name in ('run_manifest.json','status.json','identities.json','frozen_cores.json','progress.csv'):
        if (old/name).is_file():shutil.copy2(old/name,output/name)
    for p in sorted(cache.glob('window_*.npz')):
        start=int(p.stem.split('_')[1]);is_final=start==meta['common_test_start'];arrays=read_window(p)
        if arrays[0].shape[0]!=meta['window_steps']:raise ValueError('Incomplete test window')
        rows,summ=evaluate(models if is_final else {start:models[start]},arrays,idx['source_ids'],start,'common_final' if is_final else 'forward_36min',meta['guard_steps'],tuple(meta['horizon_steps']))
        csv_write(output/'lift_by_core.csv',rows,True);csv_write(output/'lift_development.csv',summ,True)
    if not (output/'lift_development.csv').exists():raise ValueError('No complete saved evaluation windows')
    from analysis.long_lift_report import report
    report(output,ROOT/'reference_results'/'run_01'/'condition_lift'/'condition_lift_summary.csv')
    print('Reanalysis:',output,flush=True)
    return 0

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--output',type=Path);ap.add_argument('--reanalyze',type=Path,help='Recompute completed lift windows without simulation; requires --output');ap.add_argument('--seed',type=int,default=20261201);ap.add_argument('--heading',type=float,default=180);ap.add_argument('--quick',action='store_true',help='120-second smoke test, not research results');ap.add_argument('--original-storage',action='store_true',help='Use original unpacked context dictionaries (may consume very large RAM)');args=ap.parse_args()
    if args.reanalyze:
        if not args.output:ap.error('--reanalyze requires --output')
        return reanalyze(args.reanalyze,args.output)
    return run(args)
if __name__=='__main__':sys.exit(main())
