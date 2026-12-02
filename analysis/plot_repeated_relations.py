"""Reproduce the repeated-relation counts from the recovered long-run ZIP.
Usage: python plot_repeated_relations.py RECOVERED_LIFT_20261202_063914.zip
Requires pandas and matplotlib. Outputs CSV and figures/repeated_relation_counts.pdf.
"""
import argparse
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('recovery_zip', type=Path)
parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent)
args = parser.parse_args()
root = args.output
(root / 'figures').mkdir(parents=True, exist_ok=True)
with ZipFile(args.recovery_zip) as z:
    data = pd.read_csv(z.open('lift_by_core.csv'))
    frozen = json.load(z.open('frozen_cores.json'))
    manifest = json.load(z.open('run_manifest.json'))
forward = data[(data.evaluation == 'forward_36min') & (data.horizon_s == .5) & data.qualified]
thresholds = (1, 1.2, 1.5)
seen = {t: Counter() for t in thresholds}
rows = []
for seconds, group in forward.groupby('checkpoint_s', sort=True):
    assert group.test_start_s.nunique() == group.test_end_s.nunique() == 1
    assert group.test_start_s.iloc[0] >= seconds
    present = {(int(k), tuple(sorted(c))) for k, c, _ in frozen[str(round(seconds * manifest['hz']))]}
    row = {'experience_h': seconds / 3600}
    for t in thresholds:
        a = group[group.lift > t] if t == 1 else group[group.lift >= t]
        keys = {(int(k), tuple(sorted(map(int, c.split())))) for k, c in zip(a.target, a.core)}
        assert keys <= present
        seen[t].update(keys)
        repeated = {k for k, n in seen[t].items() if n >= 2}
        row[f'cumulative_{t}'] = len(repeated)
        row[f'retained_{t}'] = len(repeated & present)
        row[f'reconfirmed_{t}'] = len(repeated & keys)
    rows.append(row)
counts = pd.DataFrame(rows)
counts.to_csv(root / 'long_run_relation_counts.csv', index=False)
plt.rcParams.update({'font.family': 'Tinos', 'font.size': 8, 'pdf.fonttype': 42,
                     'axes.linewidth': .6, 'legend.fontsize': 8})
fig, ax = plt.subplots(figsize=(3.45, 2.45))
fig.subplots_adjust(left=.15, right=.97, bottom=.19, top=.74)
styles = [(1, 'Lift > 1', '#1b4e79', 'o'), (1.2, 'Lift ≥ 1.2', '#b05c20', 's'), (1.5, 'Lift ≥ 1.5', '#4b4b4b', '^')]
# At least two windows are necessary. Start the graph at the second freeze.
a = counts.iloc[1:]
for t, label, color, marker in styles:
    ax.plot(a.experience_h, a[f'cumulative_{t}'], color=color, marker=marker, markersize=3.5, linewidth=1.2, linestyle='-')
    ax.plot(a.experience_h, a[f'retained_{t}'], color=color, marker=marker, markersize=3.5, linewidth=1.15, linestyle='--', markerfacecolor='white')
ax.set(xlabel='Experience at model freeze (h)', ylabel='Distinct relations (count)', xticks=a.experience_h, xlim=(1.87,6.14), ylim=(-1,60))
ax.yaxis.set_major_locator(MultipleLocator(10))
ax.grid(axis='y', alpha=.35, linewidth=.45)
ax.spines[['top','right']].set_visible(False)
fig.legend(handles=[Line2D([0],[0], color=c, marker=m, lw=1.2, markersize=3.5, label=l) for _,l,c,m in styles], loc='upper center', bbox_to_anchor=(.55,.99), ncol=3, frameon=False, handlelength=1.65, columnspacing=.9, handletextpad=.35)
fig.legend(handles=[Line2D([0],[0],color='black',lw=1.2,label='Cumulative'),Line2D([0],[0],color='black',lw=1.2,linestyle='--',label='Still present')], loc='upper center', bbox_to_anchor=(.55,.875), ncol=2, frameon=False, handlelength=2.2, columnspacing=1.6)
fig.savefig(root/'figures/repeated_relation_counts.pdf')
print(counts.to_string(index=False))
