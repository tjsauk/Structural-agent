"""Run small exactness checks; no 24-hour claims."""
import argparse, json, hashlib, sys, os
from pathlib import Path
import numpy as np
import long_lift as ll
import experiment as ex
from analysis.analyze_condition_lift import evaluate as old_evaluate

def canonical(agent):
    p=[]
    for pat in ex.patterns(agent.LTM):
        data=[]
        for kind in ('activation','deactivation'):
            seq=getattr(pat,kind+'_sequences');sel=getattr(pat,kind+'_selection');fail=getattr(pat,'failed_'+kind+'_selection')
            data.append(([ (t, sorted((repr(ex.freeze(k)),int(u)) for k,u in v[1].items())) for t,v in seq.items()],[(sorted(repr(ex.freeze(k)) for k in c),ts) for c,ts in sel],[sorted(repr(ex.freeze(k)) for k in c) for c in fail]))
        p.append((repr(ex.freeze((pat.labels,pat.make_ruletuple(pat.rules)))),data))
    return ex.dumps(sorted(p,key=lambda x:x[0]))

def check_storage(steps):
    digests=[];states=[]
    for packed in (False,True):
        env,a=ex.make_agent(20261201,180);reg=ll.Registry();cap=ll.Capture(reg,packed);a.LTM.recorder=cap
        h=hashlib.sha256()
        for i in range(steps):
            env.update();t=a.STM.encoder-1
            a.LTM.point_memory.pop(t-30,None);a.LTM.instance_buffer.pop(t-1,None)
            h.update(ex.dumps([a.coordinates,a.heading,a.controls,a.needs]).encode())
        state=canonical(a);print('trajectory digest',packed,h.hexdigest(),flush=True);h.update(state.encode());digests.append(h.hexdigest());states.append(sum(len(p.activation_sequences)+len(p.deactivation_sequences) for p in ex.patterns(a.LTM)))
        print('packed',packed,'steps',steps,'context_count',states[-1],'digest',digests[-1],flush=True)
    assert digests[0]==digests[1],digests
    return {'steps':steps,'context_count':states[0],'canonical_state_and_trajectory_sha256':digests[0],'pass':True}

def check_evaluation(path):
    p=Path(path);cache=p/'lift_only';out=p/'LIFT_RESULTS';idx=json.loads((cache/'source_index.json').read_text())
    models=ll.restore(json.loads((out/'frozen_cores.json').read_text()));meta=json.loads((out/'run_manifest.json').read_text());tail=meta['common_test_start'];B,Y,A,P=ll.read_window(cache/f'window_{tail:09d}.npz');P_full=P[:,np.asarray(idx['source_ids'][:Y.shape[1]])]
    new_r,new_s=ll.evaluate(models,[B,Y,A,P],idx['source_ids'],tail,'common_final')
    old_r,old_s=old_evaluate(models,np.where(B,0,-1).astype(np.int32),Y,A,P_full)
    old_r=[r for r in old_r if r['mode']=='core_onset'];old_s=[r for r in old_s if r['mode']=='core_onset']
    def key(r):return r['checkpoint_s'],r['target'],r['core'],r['horizon_s']
    d1={key(r):r for r in new_r};d2={key(r):r for r in old_r};assert d1.keys()==d2.keys()
    for k,r in d1.items():
        for c in ('n','hits','baseline_n','baseline','expected','rate','lift','support'):
            assert r[c]==d2[k][c],(k,c,r[c],d2[k][c])
    d2={(r['checkpoint_s'],r['horizon_s']):r for r in old_s}
    for r in new_s:
        o=d2[(r['checkpoint_s'],r['horizon_s'])]
        for k in ('n','hits','expected','rate','baseline','qualified','above_one','median_lift'):
            assert r[k]==o[k],(k,r[k],o[k])
        assert r['aggregate_lift']==o['lift']
    print('evaluation exact matches:',len(new_r),'core rows and',len(new_s),'summary rows',flush=True)
    return {'core_rows':len(new_r),'summary_rows':len(new_s),'pass':True}

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--steps',type=int,default=600);ap.add_argument('--quick-run',type=Path);ap.add_argument('--output',type=Path);args=ap.parse_args()
    result={'storage':check_storage(args.steps)}
    if args.quick_run:result['evaluation']=check_evaluation(args.quick_run)
    if args.output:args.output.write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
