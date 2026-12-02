"""Summarize lift-only experiment results, without reading the raw simulation."""
import csv, html, json, math
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

def load(p):
    with p.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
def f(r,k):return float(r[k]) if r.get(k,'')!='' else float('nan')
def fmt(v,d=3):return 'n/a' if not math.isfinite(v) else f'{v:.{d}f}'
def report(out,reference):
    rows=[r for r in load(out/'lift_development.csv') if float(r['horizon_s'])==.5]
    groups={m:sorted([r for r in rows if r['evaluation']==m],key=lambda r:f(r,'checkpoint_s')) for m in ['common_final','forward_36min']}
    status=json.loads((out/'status.json').read_text());meta=json.loads((out/'run_manifest.json').read_text())
    fonts={x.name for x in font_manager.fontManager.ttflist}
    font=next((x for x in ('Times New Roman','Tinos','Liberation Serif','DejaVu Serif') if x in fonts),'DejaVu Serif')
    plt.rcParams.update({'font.family':font,'font.size':9,'pdf.fonttype':42,'ps.fonttype':42})
    fig,ax=plt.subplots(2,2,figsize=(7.1,5.2),layout='constrained');a,b,c,d=ax.ravel()
    for mode,color,marker,label in [('common_final','#154a78','o','Common final window'),('forward_36min','#9c4920','s','Forward windows')]:
        rr=groups[mode]
        if not rr:continue
        x=[f(r,'checkpoint_h') for r in rr];opt=dict(color=color,marker=marker,ms=3,lw=1.2,label=label)
        a.plot(x,[f(r,'aggregate_lift') for r in rr],**opt)
        b.plot(x,[f(r,'above_one') for r in rr],**opt)
        b.plot(x,[f(r,'at_least_1_5') for r in rr],color=color,ls='--',lw=1,marker=marker,ms=2)
        c.plot(x,[100*f(r,'above_one_share') for r in rr],**opt)
        c.plot(x,[100*f(r,'at_least_1_5_share') for r in rr],color=color,ls='--',lw=1,marker=marker,ms=2)
        d.plot(x,[100*f(r,'rate') for r in rr],**opt)
        d.plot(x,[100*f(r,'baseline') for r in rr],color=color,ls='--',lw=1)
    a.axhline(1,color='#666666',lw=.8,ls=':');a.set_ylabel('Aggregate lift');a.legend(fontsize=7,loc='best')
    b.set_ylabel('Core count');b.set_title('Lift > 1 (solid); ≥ 1.5 (dashed)',fontsize=8)
    c.set_ylabel('Qualifying cores (%)');c.set_ylim(0,100);c.set_title('Lift > 1 (solid); ≥ 1.5 (dashed)',fontsize=8)
    d.set_ylabel('Target activation within 0.5 s (%)');d.set_title('Conditional (solid); baseline (dashed)',fontsize=8)
    for p in (a,b,c,d):p.set_xlabel('Experience (h)');p.grid(alpha=.22);p.spines[['top','right']].set_visible(False)
    fig.savefig(out/'lift_development.pdf');fig.savefig(out/'lift_development.png',dpi=180);plt.close(fig)
    keys=['checkpoint_h','qualified','above_one','above_one_share','at_least_1_5','baseline','rate','aggregate_lift','median_lift']
    cols=['Experience (h)','Qualifying','Lift > 1','Share > 1 (%)','Lift ≥ 1.5','Baseline (%)','Conditional (%)','Aggregate lift','Median qualified lift']
    def cell(r,k):
        v=f(r,k)
        return fmt(v*100,2) if k in ('above_one_share','baseline','rate') else fmt(v,0 if k in ('qualified','above_one','at_least_1_5') else 4 if k=='aggregate_lift' else 3)
    text=['# Long-run condition-set lift','',f"Status: {status['status']}; {status['steps_completed']:,}/{meta['steps']:,} steps.",'', 'Primary outcome: activation within 0.5 s after a core becomes satisfied. The common-final comparison uses the same last test window for all frozen models; the forward comparison uses the test window following each selected checkpoint. The two test designs are not pooled.','']
    tables=[]
    if reference.is_file():
        rr=[r for r in load(reference) if r['mode']=='core_onset' and float(r['horizon_s'])==.5 and float(r['checkpoint_s']) in (10,720,5040)]
        text+=['Original paper run (different interaction history):']+[f"- {float(r['checkpoint_s'])/60:g} min: aggregate lift {float(r['lift']):.6f}; {r['above_one']}/{r['qualified']} qualifying cores above baseline." for r in rr]+['']
    for mode,rs in groups.items():
        if not rs:continue
        first,last=rs[0],rs[-1];title='Common final test' if mode=='common_final' else 'Forward tests'
        text += [f'## {title}',f"Aggregate lift: {cell(first,'aggregate_lift')} → {cell(last,'aggregate_lift')}; above-baseline cores: {first['above_one']}/{first['qualified']} → {last['above_one']}/{last['qualified']}; share: {cell(first,'above_one_share')}% → {cell(last,'above_one_share')}%.", '']
        tables.append('<h2>'+title+'</h2><table><thead><tr>'+''.join('<th>'+html.escape(s)+'</th>' for s in cols)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+cell(r,k)+'</td>' for k in keys)+'</tr>' for r in rs)+'</tbody></table>')
    text+=['Counts, shares and lift are descriptive; qualifying cores and the target mix may change. Higher counts alone do not demonstrate that individual cores improve. The forward tests also reflect changing test histories. No causal or statistical-significance claim is made. The final model has no subsequent independent data, so the latest common-test model is frozen at the start of the final test window.','']
    (out/'READ_ME_FIRST.md').write_text('\n'.join(text),encoding='utf8')
    (out/'OPEN_RESULTS.html').write_text('<!doctype html><meta charset="utf-8"><title>Long-run lift</title><style>body{font:15px system-ui;margin:32px;max-width:1100px;color:#17212b}table{border-collapse:collapse;font-size:13px}td,th{padding:7px;border-bottom:1px solid #ccc;text-align:right}th{background:#e8eef4}img{max-width:100%}pre{white-space:pre-wrap;font:inherit}</style><h1>Long-run condition-set lift</h1><pre>'+html.escape('\n'.join(text[2:]))+'</pre><img src="lift_development.png">'+''.join(tables),encoding='utf8')
