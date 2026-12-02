"""Read completed windows only. Do not modify a running experiment."""
import argparse, json, shutil, zipfile
from datetime import datetime
from pathlib import Path
from long_lift import read_window, evaluate, restore, csv_write
from analysis.long_lift_report import report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('run', type=Path, nargs='?')
    args=p.parse_args()
    root=Path(__file__).resolve().parent
    run=args.run
    if run is None:
        runs=sorted((root/'results').glob('long_lift_*'),key=lambda p:p.name)
        if not runs: raise SystemExit('No long_lift run found. Pass its path as an argument.')
        run=runs[-1]
    run=run.resolve(); old=run/'LIFT_RESULTS'; cache=run/'lift_only'
    meta=json.loads((old/'run_manifest.json').read_text(encoding='utf8'))
    status=json.loads((old/'status.json').read_text(encoding='utf8'))
    models=restore(json.loads((old/'frozen_cores.json').read_text(encoding='utf8')))
    idx=json.loads((cache/'source_index.json').read_text(encoding='utf8'))
    # Windows are usable only when the status confirms their final frame was processed.
    candidates=[]
    for path in sorted(cache.glob('window_*.npz')):
        start=int(path.stem.split('_')[1]); end=start+meta['window_steps']
        if end<=status['steps_completed'] and start in models:
            candidates.append((start,path))
    if not candidates: raise SystemExit('No fully recorded and committed evaluation window found.')
    dest=run/('RECOVERED_LIFT_'+datetime.now().strftime('%Y%m%d_%H%M%S'));dest.mkdir()
    for name in ('run_manifest.json','identities.json','frozen_cores.json','progress.csv'):
        if (old/name).is_file(): shutil.copy2(old/name,dest/name)
    (dest/'status.json').write_text(json.dumps(status,indent=2),encoding='utf8')
    for start,path in candidates:
        if start==meta['common_test_start']:continue
        arrays=read_window(path)
        if arrays[0].shape[0]!=meta['window_steps']:raise ValueError(f'Incomplete {path}')
        print('Forward window',start/meta['hz']/3600,flush=True)
        rows,summ=evaluate({start:models[start]},arrays,idx['source_ids'],start,'forward_36min',meta['guard_steps'],tuple(meta['horizon_steps']))
        csv_write(dest/'lift_by_core.csv',rows,True);csv_write(dest/'lift_development.csv',summ,True)
    start,path=candidates[-1];arrays=read_window(path)
    if arrays[0].shape[0]!=meta['window_steps']:raise ValueError(f'Incomplete {path}')
    print('Common completed window',start/meta['hz']/3600,flush=True)
    rows,summ=evaluate({k:v for k,v in models.items() if k<=start},arrays,idx['source_ids'],start,'common_final',meta['guard_steps'],tuple(meta['horizon_steps']))
    csv_write(dest/'lift_by_core.csv',rows,True);csv_write(dest/'lift_development.csv',summ,True)
    report(dest,root/'reference_results'/'run_01'/'condition_lift'/'condition_lift_summary.csv')
    note=f'PARTIAL RECOVERY: latest completed common test window starts at {start/meta["hz"]/3600:.3f} simulated hours. Not a completed 24-hour experiment unless original status is complete and this is the planned final window. The common_final CSV label refers to this selected completed window. Only models frozen at or before its start are included. Original recording and live process untouched.\n'
    (dest/'RECOVERY_NOTE.txt').write_text(note,encoding='utf8')
    for name in ('READ_ME_FIRST.md','OPEN_RESULTS.html'):
        f=dest/name
        s=f.read_text(encoding='utf8')
        if name.endswith('.md'):s=note+'\n'+s
        else:s=s.replace('<h1>Long-run condition-set lift</h1>','<h1>Recovered condition-set lift</h1><p>'+note+'</p>')
        f.write_text(s,encoding='utf8')
    zpath=dest.with_suffix('.zip')
    with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED) as z:
        for f in dest.iterdir():
            if f.is_file():z.write(f,f.name)
    print('Send:',zpath)
if __name__=='__main__':main()
