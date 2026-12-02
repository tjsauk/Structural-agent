"""Compact run-level comparison using the existing paper analysis outputs."""
import argparse, csv, html, json, math, statistics as st, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / 'reference_results' / 'run_01'

def read_json(p):
    return json.loads(p.read_text(encoding='utf-8'))

def read_csv(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def write_csv(p, rows):
    with p.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def num(v):
    return None if v is None or v == '' else float(v)

def percent(n, d):
    return 100 * n / d if d else None

def one(rows, **criteria):
    found = [r for r in rows if all(str(r[k]) == str(v) for k,v in criteria.items())]
    if len(found) != 1:
        raise ValueError(f'Expected exactly one row for {criteria}, found {len(found)}')
    return found[0]

# Stable names and units for the machine-readable output; all rates are percentages.
METRICS = {}
def metric(key, label, unit='count', digits=0):
    METRICS[key] = (label, unit, digits)

for key,label in [
 ('distance_km','Distance travelled'), ('events','Recorded events'),
 ('active_identities','Active instance identities'), ('registered_identities','Registered identities'),
 ('distinct_active_source_value_pairs','Distinct active source-value pairs'), ('multi_value_identities','Identities representing multiple values'),
 ('max_distinct_rounded_values_per_active_identity','Maximum values per active identity'), ('complete_episodes','Completed instance occurrences'),
 ('patterns','Target-indexed patterns'), ('activation_unique_contexts','Distinct activation contexts'),
 ('activation_sets','Stored activation condition-sets'), ('deactivation_unique_contexts','Distinct deactivation contexts'),
 ('deactivation_sets','Stored deactivation condition-sets'), ('signature_checks','Verified measurement comparisons'),
 ('signature_mismatches','Signature mismatches'), ('support_references','Final support references'), ('support_violations','Support membership violations')]:
    metric(key,label,'km' if key=='distance_km' else 'count',2 if key=='distance_km' else 0)
for kind in ('activation','deactivation'):
    metric(kind+'_repeated_support_pct',kind.capitalize()+' sets with multiple support','%',2)
metric('exact_context_pct','Exact-context coverage at 84 min','%',2)
for m in ('12min','84min'):
    for key,label,unit,digits in [('mean_core_size','Mean activation core size','members',2),('same_coverage','Same-snapshot coverage','%',2),('strict_coverage','Strict-past coverage','%',2),('nonactivation_match','Nonactivation match rate','%',2)]:
        metric(key+'_'+m,label+' at '+m.replace('min',' min'),unit,digits)
for key,label in [('order_cores_with_positive','Multi-member cores with eligible strict orders'),('order_cores_with_multiple_repeated','Cores supporting multiple repeated orders'),('alternative_targets','Targets with multiple repeated-support cores'),('alternative_targets_two_unique','Targets with at least two exclusive branches')]: metric(key,label)
metric('order_flexibility_pct','Order-flexible share at 84 min','%',1)
metric('alternative_share_pct','Exclusive-alternative share at 84 min','%',1)
metric('shifted_context_mean','Shifted contextual coverage (mean of 5) at 84 min','%',2)
metric('shifted_context_min','Shifted contextual coverage (min of 5) at 84 min','%',2)
metric('shifted_context_max','Shifted contextual coverage (max of 5) at 84 min','%',2)
for m in ('10s','84min'):
    for key,label in [('qualified','Qualifying cores'),('above_one','Cores with lift > 1'),('at_least_1_5','Cores with lift >= 1.5'),('at_least_1_2','Cores with lift >= 1.2'),('reciprocal_pairs','Reciprocal pairs'),('observed_pairs','Realized reciprocal pairs'),('cores','Repeated-support activation cores'),('edges','Projected directed edges'),('fixed_match','Supported first starts'),('fixed_loops','First-start realized cycles'),('loop_anchors','Any-start realized cycles'),('anchors','Test anchors')]: metric(key+'_'+m,label+' at '+m)
    for key,label,unit,digits in [('above_one_pct','Above-baseline share','%',1),('aggregate_lift','Aggregate lift','ratio',3),('baseline_pct','Weighted baseline probability','%',2),('conditional_pct','Weighted conditional probability','%',2),('first_cycle_pct','First-start cyclic coverage','%',1),('any_cycle_pct','Any-start cyclic coverage','%',1),('supported_cycle_pct','Cycle coverage among supported first starts','%',1),('best_lift','Maximum qualifying lift','ratio',2)]: metric(key+'_'+m,label+' at '+m,unit,digits)
metric('first_cycle_seconds','Time of first structural cycle','s',2)
for m in ('10s','12min','84min'):
    for kind in ('observed','shifted'):
        for stat in ('mean','min','max'):
            metric(f'sensitivity_{kind}_{stat}_{m}',f'Cyclic sensitivity {kind} {stat} at {m}','%',1)

def extract(base, cycles=None, lift=None):
    cycles = cycles or base/'cycles'; lift = lift or base/'condition_lift'
    s=read_json(base/'summary.json'); v=read_json(base/'validation.json')
    if s['steps']!=216000 or s['split_step']!=151200 or s['holdout_frames']!=64800 or s['guard_frames']!=300:
        raise ValueError('Not a complete paper-protocol analysis')
    if not v['final_delta_match'] or v['support_violations'] or len(v['source_hash_match']) != 5 or not all(v['source_hash_match'].values()):
        raise ValueError('Integrity or source-hash validation failed')
    e=read_csv(base/'heldout_evaluation.csv'); c=read_json(cycles/'cycles.json'); shift=read_json(cycles/'cycle_sensitivity.json')['results']; lc=read_csv(lift/'condition_lift_threshold_counts.csv'); ls=read_csv(lift/'condition_lift_summary.csv'); per=read_csv(lift/'condition_lift_by_core_and_target.csv')
    if len(c['results'])!=12 or len(shift)!=5: raise ValueError('Missing cycle checkpoints or sensitivity repetitions')
    out={k:num(s[k]) for k in METRICS if k in s}; out.update({k:num(v[k]) for k in METRICS if k in v}); out['distance_km']=s['distance_m']/1000
    for k in ('activation','deactivation'): out[k+'_repeated_support_pct']=100*s[k+'_repeated_support_share'] if s[k+'_repeated_support_share'] is not None else None
    out['exact_context_pct']=100*s['exact_context_recall'] if s['exact_context_recall'] is not None else None
    for tag,cp in [('12min',21600),('84min',151200)]:
        a=one(e,mode='same_snapshot',checkpoint_steps=cp); b=one(e,mode='strict_past',checkpoint_steps=cp)
        out.update({f'mean_core_size_{tag}':num(a['mean_core_size']),f'same_coverage_{tag}':percent(int(a['tp']),int(a['tp'])+int(a['fn'])),f'strict_coverage_{tag}':percent(int(b['tp']),int(b['tp'])+int(b['fn'])),f'nonactivation_match_{tag}':percent(int(a['fp']),int(a['fp'])+int(a['tn']))})
    out['order_flexibility_pct']=percent(s['order_cores_with_multiple_repeated'],s['order_cores_with_positive']); out['alternative_share_pct']=percent(s['alternative_targets_two_unique'],s['alternative_targets'])
    sh=[100*float(r['recall']) for r in e if r['mode'].startswith('shifted_test_') and int(r['checkpoint_steps'])==151200 and r['recall']!='']
    if len(sh)!=5: raise ValueError('Missing contextual shift comparisons')
    out.update(shifted_context_mean=st.mean(sh),shifted_context_min=min(sh),shifted_context_max=max(sh))
    out['first_cycle_seconds']=None if c['first_cycle'] is None else c['first_cycle'][0]/30
    for tag,sec in [('10s',10),('84min',5040)]:
        a=one(lc,checkpoint_s=float(sec)); b=one(ls,checkpoint_s=float(sec),mode='core_onset',horizon_s=0.5); r=next(x for x in c['results'] if x['seconds']==sec)
        for k in ('qualified','above_one','at_least_1_2','at_least_1_5'): out[f'{k}_{tag}']=int(a[k])
        if r['anchors']!=214: raise ValueError('Expected 214 main cycle anchors')
        for k in ('reciprocal_pairs','observed_pairs','cores','edges','fixed_match','fixed_loops','loop_anchors','anchors'): out[f'{k}_{tag}']=r[k]
        q=[float(x['lift']) for x in per if float(x['checkpoint_s'])==sec and x['mode']=='core_onset' and float(x['horizon_s'])==.5 and int(x['n'])>=30 and float(x['expected'])>=10 and x['lift']!='']
        if len(q)!=int(a['qualified']): raise ValueError('Lift threshold count disagrees with detailed rows')
        out.update({f'above_one_pct_{tag}':percent(int(a['above_one']),int(a['qualified'])),f'aggregate_lift_{tag}':num(b['lift']),f'baseline_pct_{tag}':None if num(b['baseline']) is None else 100*float(b['baseline']),f'conditional_pct_{tag}':None if num(b['rate']) is None else 100*float(b['rate']),f'first_cycle_pct_{tag}':percent(r['fixed_loops'],r['anchors']),f'any_cycle_pct_{tag}':percent(r['loop_anchors'],r['anchors']),f'supported_cycle_pct_{tag}':percent(r['fixed_loops'],r['fixed_match']),f'best_lift_{tag}':max(q) if q else None})
    for tag,cp in [('10s',300),('12min',21600),('84min',151200)]:
        for kind in ('observed','shifted'):
            rates=[percent(r[kind][str(cp)]['cycles'],r[kind][str(cp)]['anchors']) for r in shift]
            rates=[x for x in rates if x is not None]
            for k,fn in [('mean',st.mean),('min',min),('max',max)]: out[f'sensitivity_{kind}_{k}_{tag}']=fn(rates) if rates else None
    missing=set(METRICS)-out.keys()
    if missing: raise ValueError(f'Missing metrics: {missing}')
    if any(v is not None and not math.isfinite(v) for v in out.values()): raise ValueError('Nonfinite metric')
    examples=[]
    for x in per:
        if float(x['checkpoint_s']) in (10,5040) and x['mode']=='core_onset' and float(x['horizon_s'])==.5 and int(x['n'])>=30 and float(x['expected'])>=10 and x['lift']!='' and float(x['lift'])>=1.5:
            examples.append({k:x[k] for k in ('checkpoint_s','target','core','support','n','hits','baseline','rate','lift')})
    examples.sort(key=lambda x:(float(x['checkpoint_s']),-float(x['lift']),int(x['target']),x['core']))
    meta=read_json(base/'recording_metadata.json')
    return {'seed':s['seed'],'heading_deg':s['heading_deg'],'metrics':out,'examples':examples,
            'recording':{k:meta.get(k) for k in ('initial_position','requested_steps','dt','semantic_policy','event_buffer_limit','python','platform','dependencies','pythonhashseed','source_sha256')},'validation':v}


# A small primary table and a comprehensive supplement. No cross-run comparison of integer IDs.
PRIMARY=[('Active source-value pairs / active identities','distinct_active_source_value_pairs','active_identities'),('Distinct activation contexts','activation_unique_contexts'),('Activation condition-sets','activation_sets'),('Deactivation condition-sets','deactivation_sets'),('Same-snapshot coverage (%)','same_coverage_12min','same_coverage_84min'),('Strict-past coverage (%)','strict_coverage_12min','strict_coverage_84min'),('Multiple temporal orders (%)','order_flexibility_pct'),('Exclusive alternative contexts (%)','alternative_share_pct'),('Qualifying cores','qualified_10s','qualified_84min'),('Cores with lift > 1','above_one_10s','above_one_84min'),('Cores with lift >= 1.5','at_least_1_5_10s','at_least_1_5_84min'),('Aggregate lift','aggregate_lift_10s','aggregate_lift_84min'),('Weighted baseline / conditional (%) at 84 min','baseline_pct_84min','conditional_pct_84min'),('First-start cyclic coverage (%)','first_cycle_pct_10s','first_cycle_pct_84min'),('Any-start cyclic coverage (%)','any_cycle_pct_10s','any_cycle_pct_84min'),('Sensitivity, observed / shifted (%)','sensitivity_observed_mean_84min','sensitivity_shifted_mean_84min')]

def fmt(x,d): return 'NA' if x is None else f'{x:.{d}f}'
def report(out, reference, repeats, plan):
    if len(repeats)!=4: raise ValueError('All four new runs must be complete before publishing the comparison')
    out.mkdir(parents=True,exist_ok=True)
    runs=[reference,*repeats]; names=['paper_reference','repeat_01','repeat_02','repeat_03','repeat_04']
    def vals(k):return [r['metrics'][k] for r in repeats]
    def stats(k):
        x=[v for v in vals(k) if v is not None]; return (len(x),st.mean(x),min(x),max(x),st.stdev(x) if len(x)>1 else None) if x else (0,None,None,None,None)
    rows=[]
    for k,(label,unit,d) in METRICS.items():
        n,mean,lo,hi,sd=stats(k); allv=[r['metrics'][k] for r in runs if r['metrics'][k] is not None]
        rows.append(dict(metric=k,description=label,unit=unit,**{name:r['metrics'][k] for name,r in zip(names,runs)},n_new=n,new_mean=mean,new_min=lo,new_max=hi,new_sample_sd=sd,n_all=len(allv),all_mean=st.mean(allv) if allv else None,all_min=min(allv) if allv else None,all_max=max(allv) if allv else None))
    write_csv(out/'all_metrics.csv',rows)
    def rawcell(r,ks):return ' / '.join(fmt(r['metrics'][k],METRICS[k][2]) for k in ks)
    def statcell(ks):
        parts=[]
        for k in ks:
            n,a,b,c,_=stats(k); d=METRICS[k][2]; mean_d=max(1,d); parts.append(f'{fmt(a,mean_d)} [{fmt(b,d)}, {fmt(c,d)}]'+(f' (n={n})' if n<4 else ''))
        return ' / '.join(parts)
    lines=['# Between-run variability','', 'Original paper run + four additional independent runs. Mean [min, max] is calculated across the four new runs, not pooled events. For paired time points, values are early / late, except rows explicitly labeled with two quantities (source-value pairs / identities, baseline / conditional, or observed / shifted).', '', '| Metric | Paper run | New 1 | New 2 | New 3 | New 4 | New mean [min, max] |','|---|---:|---:|---:|---:|---:|---|']
    compact=[]
    for label,*ks in PRIMARY:
        cells=[rawcell(r,ks) for r in runs]; summary=statcell(ks); lines.append('| '+' | '.join([label,*cells,summary])+' |'); compact.append(dict(metric=label,**dict(zip(names,cells)),new_mean_and_range=summary))
    write_csv(out/'paper_table.csv',compact)
    lines+=['','## Run-level changes','', 'Number of new runs with an increase (late > early); changes are calculated within each run.','', '| Measure | Paper change | New increases | New mean change [min, max] |','|---|---:|---:|---|']
    deltas=[]
    for label,a,b in [('Same-snapshot coverage (pp)','same_coverage_12min','same_coverage_84min'),('Strict-past coverage (pp)','strict_coverage_12min','strict_coverage_84min'),('Cores with lift > 1','above_one_10s','above_one_84min'),('Cores with lift >= 1.5','at_least_1_5_10s','at_least_1_5_84min'),('First-start cyclic coverage (pp)','first_cycle_pct_10s','first_cycle_pct_84min'),('Any-start cyclic coverage (pp)','any_cycle_pct_10s','any_cycle_pct_84min'),('Sensitivity shifted minus observed (pp)','sensitivity_observed_mean_84min','sensitivity_shifted_mean_84min')]:
        def delta(r):
            x,y=r['metrics'][a],r['metrics'][b]; return None if x is None or y is None else y-x
        d=[delta(r) for r in repeats]; dd=[x for x in d if x is not None]; n=sum(x>0 for x in dd); m=st.mean(dd) if dd else None; lo=min(dd) if dd else None; hi=max(dd) if dd else None
        lines.append(f'| {label} | {fmt(delta(reference),2)} | {n}/{len(dd)} | {fmt(m,2)} [{fmt(lo,2)}, {fmt(hi,2)}] |'); deltas.append(dict(metric=label,paper_delta=delta(reference),**dict(zip(names[1:],d)),n_increased=n,n_valid=len(dd),mean_delta=m,min_delta=lo,max_delta=hi))
    write_csv(out/'within_run_changes.csv',deltas)
    examples=[{'run':name,**x} for name,r in zip(names,runs) for x in r.get('examples',[])]
    if examples:write_csv(out/'high_lift_examples.csv',examples)
    else:(out/'high_lift_examples.csv').write_text('run,checkpoint_s,target,core,support,n,hits,baseline,rate,lift\n',encoding='utf-8')
    if any(r['metrics']['signature_mismatches'] for r in runs):
        lines+=['','WARNING: At least one run contains measurement-signature mismatches. Inspect all_metrics.csv and run_manifest.json before interpreting its results.']

    lines+=['','## Interpretation','', 'Same-snapshot coverage is not prediction accuracy. Lift is evaluated for core satisfaction onset and strictly subsequent target activation within 0.5 s, with the original eligibility and qualification criteria. Counts of qualifying cores can differ between runs. Cyclic coverage is retrospective full-core coverage. The five temporal shifts per run are sensitivity comparisons, not independent runs. The new runs share the original environment and vary both seed and initial heading; they assess between-run variability, not cross-environment generalization or causal effects. NA denotes an undefined rate, not zero. No significance tests are performed.','', 'See all_metrics.csv for individual values, new-run sample standard deviations, and statistics including the original run. High_lift_examples.csv lists all qualifying cores with lift >= 1.5 at the early and late checkpoints; integer identities are local to each run.']
    (out/'READ_ME_FIRST.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    def html_table(rows):
        keys=list(rows[0]);return '<table><thead><tr>'+''.join('<th>'+html.escape(k.replace('_',' '))+'</th>' for k in keys)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+html.escape(str(r[k] if r[k] is not None else 'NA'))+'</td>' for k in keys)+'</tr>' for r in rows)+'</tbody></table>'
    body='<!doctype html><meta charset="utf-8"><title>Between-run variability</title><style>body{font:15px Arial,sans-serif;max-width:1450px;margin:32px auto;padding:0 20px;color:#19232c}table{border-collapse:collapse;width:100%;margin:16px 0;font-size:13px}th,td{border-bottom:1px solid #c9d0d5;padding:8px;text-align:right}th{background:#e8eef2}th:first-child,td:first-child{text-align:left}h2{margin-top:32px}</style><h1>Between-run variability</h1><p>'+html.escape(lines[2])+'</p><h2>Paper comparison</h2>'+html_table(compact)+'<h2>Within-run changes</h2>'+html_table(deltas)+'<p>pp = percentage points. NA = undefined. See the accompanying Markdown file for interpretation and all_metrics.csv for unrounded values.</p><p><a href="all_metrics.csv">All metrics</a> | <a href="high_lift_examples.csv">High-lift examples</a> | <a href="run_manifest.json">Run metadata and validation</a></p>'
    (out/'OPEN_RESULTS.html').write_text(body,encoding='utf-8')
    (out/'run_manifest.json').write_text(json.dumps({'plan':plan,'runs':dict(zip(names,[{k:v for k,v in r.items() if k not in ('metrics','examples')} for r in runs]))},indent=2),encoding='utf-8')
    z=out.parent/'PAPER_RESULTS.zip'
    with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f:
        for p in sorted(out.iterdir()):
            if p.is_file():f.write(p,p.name)
    print('Compact result package:',z,flush=True)
    return rows

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('batch',type=Path);a=p.parse_args(); root=a.batch.resolve();plan=read_json(root/'repeat_plan.json'); records=[]
    for item in plan['runs']:
        d=root/item['name']; records.append(extract(d/'base'/item['name'],d/'cycles',d/'condition_lift'))
    report(root/'PAPER_RESULTS',extract(REFERENCE),records,plan)
