# Publication artifact: final analysis package

## Reference two-hour interaction

- Simulator and floor plan: root Python files and `koti pohjakuva.dxf`.
- `run_experiment.bat` records the default reference configuration.
- `run_analysis.bat` runs the contextual and cyclic analyses (see `ANALYSIS_METHODS.md`).
- `run_condition_lift.bat` runs the subsequent-event analysis (see `CONDITION_LIFT_ANALYSIS.md`). The corrected path-variable version is included.
- `reference_results/run_01/` contains the reference tables, figures, and provenance. The original multi-gigabyte recording is not included.

## Supplementary long interaction

The actual interaction was stopped at 740,494 steps (~6.86 h at 30 Hz), not 24 h. `run_24h_lift.bat` starts the originally planned long-run protocol; the existing `STOP.txt` mechanism stops the run, and `recover_lift.bat` recovers completed windows. See `LONG_LIFT_24H.md`. The lightweight logger's raw evaluation-window files are not included.

The original recovered result archive is stored unchanged at `reference_results/long_run/RECOVERED_LIFT_20261202_063914.zip`. It includes per-core CSV measurements, frozen core definitions, identity dictionary, manifest and status. The figure and count CSV can be reproduced without simulation:

```sh
python -m pip install -r requirements-long-run-figure.txt
python analysis/plot_repeated_relations.py reference_results/long_run/RECOVERED_LIFT_20261202_063914.zip --output results/repeated_relations
```

On Windows: `run_repeated_relations.bat`. Expected output: `long_run_relation_counts.csv` and `figures/repeated_relation_counts.pdf`. The reference copies are in `reference_results/long_run/`. Fonts may differ by system. The same target and sorted member set must satisfy the threshold on at least two separate forward windows, with the original qualification criteria and 0.5-s horizon. Cumulative counts include past qualifying relations even if they are no longer in the model; retained counts require unchanged presence in the current frozen model, irrespective of the latest lift. These are descriptive counts, not causal findings.

## Optional independent repeat workflow

`run_four_experiments.bat` and `REPEAT_EXPERIMENTS.md` describe the four additional runs. The corrected resume script is included; results are not included or claimed.

## Data availability and scope

The supplied reference outputs allow inspection of the reported values. Reproducing the new repeated-relation figure from the archived recovered CSV and frozen models requires no new run. Recomputing the underlying long-run lift from recorded events requires the original local `lift_only` evaluation windows; recomputing the two-hour analysis from recordings requires the original raw/exported recording or a new simulation. Archive the original data separately if full data-level verification is desired.
