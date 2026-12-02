# Long-run predictive information experiment (24 simulated hours)

## Start on Windows

Extract the complete ZIP into a new directory. Double-click `run_24h_lift.bat`.
The script uses the installed Python interpreter directly, installing the existing
requirements if needed. No Docker or isolated environment is required.

This is one uninterrupted interaction starting with empty memory: 2,592,000
steps at 30 Hz, corresponding to 24 simulated hours. Actual computer runtime
is not fixed; it depends on hardware and the growing relational memory. Disable
sleep/hibernation if leaving the computer unattended. This experiment is
separate from the four two-hour repeat experiments.

The original controller, instance construction, relational update code and DXF
are byte-identical to the paper recording. The experiment uses seed 20261201,
heading 180 degrees, position (6, 5.5) m, the same environment and all original
algorithm parameters. The learned relations are not used in the controller.

Optional: `run_24h_lift.bat --quick` performs a 120-second simulated smoke test
with short evaluation windows; do not use its outputs as research results.
`run_24h_lift.bat --seed 20261202 --heading 95` selects a different initial state.

## What the experiment measures

The primary question is whether generalized condition-sets increasingly retain
information about subsequent events as experience accumulates. We separately
report (1) how many qualifying cores have above-baseline lift and (2) their
share among all qualifying cores, so that growth in the number of learned
relations is not mistaken for improvement of the typical relation.

For each target identity, an eligible snapshot has its source present, its
tracker inactive, and no activation of that target at the snapshot. For a core
C, a match is registered when all its identities occur in the recent activation
buffer. The analysis uses the false-to-true onset of a core match, then applies
target eligibility. The outcome is whether the target activates at least once
strictly after that snapshot within h steps. The target-specific baseline is
measured over all eligible snapshots of the same evaluation window. It is not
the probability conditional on the core being absent.

For n eligible core onsets and k outcomes, p_C = k/n; p_0 is the target-specific
baseline; lift = p_C/p_0. Aggregate lift = sum(k)/sum(n*p_0), across ALL evaluated
cores with at least one eligible onset (overlapping core matches may count more
than once). The weighted baseline and conditional rates are also recorded.
Qualification requires n >= 30 and n*p_0 >= 10; counts and shares above 1,
1.2 and 1.5 are reported separately. Empty denominators produce blank values.
The primary horizon is 15 steps (0.5 s), identical to the paper; additional
horizons are 1, 3, 30, 60, 150 and 300 steps. Equal nonempty activation cores
are combined and retained only with at least two distinct support times.
The first and last 300 steps of each evaluation window are excluded, and only
buffer activations within that window are included.

## Two complementary comparisons

1. **Common final test:** freeze the activation-core collections after 10, 30,
   60, 120 and 300 seconds, at 12-minute intervals through 84 minutes, at every
   whole hour through hour 23, and at 23 h 24 min (duplicate checkpoints removed).
   Compare all frozen collections on the exact same final 36 minutes of the run.
   This is the primary comparison: the test stream is identical for all models.
   The latest evaluated model is at 23 h 24 min, not 24 h, because 24 h would
   leave no independent future data. Learning continues until 24 h.
2. **Forward test:** at each whole-hour checkpoint from hour 1 through 23,
   evaluate the frozen collection against the immediately following 36 minutes.
   At hour 23 this overlaps the common test; windows are independently captured.
   This gives intermediate results during the run, but also reflects differences
   between evaluation histories. Do not pool it with the common-test results.

The 0.5-s results of the original two-hour paper recording are included as a
reference (not identical test data). Neither the growing count of cores nor
above-baseline point estimates alone establish causality or statistical
significance. Core identities and qualifying sets may change across checkpoints.

## Storage and memory

No full-field, RGB, trajectory, controller-map, or per-step pattern-delta files
are written. During the selected test windows only, the logger records four
bit-packed masks: recent-buffer membership, target activations, active trackers,
and source presence. The frozen core collections contain identities and distinct
support counts, not every support timestamp. This is sufficient to repeat the
lift analysis after the run. The controller's original short spatial history
and the learner's full effective-context history are still retained as required
by its update mechanism. To reduce RAM, effective contexts are stored losslessly
as packed 32-bit identity/timestamp pairs behind a mapping that reconstructs the
original context structure on access. No learning contexts are deleted. The
optional `--original-storage` bypasses this compact representation, but can use
much more memory. Memory and runtime over the entire 24 h have not been tested.

## Results

Find `results/long_lift_.../LIFT_RESULTS.zip` after the run finishes. Send that
ZIP only. It contains:

- `OPEN_RESULTS.html`: readable table and development plot.
- `READ_ME_FIRST.md`: start/end summaries and interpretation.
- `lift_development.csv`: pooled results, count and share of qualifying cores,
  median lift, baseline/conditional probability, and aggregate lift for every
  checkpoint and horizon.
- `lift_by_core.csv`: individual core counts, probabilities, lifts and support.
- `lift_development.pdf` and `.png`: four panels showing aggregate lift, counts,
  proportions and baseline/conditional probability at 0.5 s.
- `identities.json`, `frozen_cores.json`: identity dictionary and frozen models.
- `progress.csv`, `run_manifest.json`, `status.json`: progress, configuration,
  source hashes and completion state.

The compact `.npz` evaluation windows stay locally under `lift_only/`, outside
that ZIP. They can be used to recompute the analysis without running the agent:

```
run_24h_lift.bat --reanalyze "results\long_lift_YYYYMMDD_HHMMSS" --output "lift_recheck"
```

To stop at a safe step boundary, create `STOP.txt` in the current run directory.
The run writes partial results for completed windows. A stopped/interrupted run
cannot resume its live learner state and must not be reported as a complete
24-hour run. A hard shutdown may prevent final ZIP creation; completed windows
and already-written CSV files can still be inspected or reanalyzed.

## Checks

`test_long_lift.py` compares packed and original storage on a short actual
simulation, and can compare the new evaluation numerically against the original
paper evaluator on the compact windows of a completed quick test. See
`LONG_LIFT_TESTS.json` for the checks executed during packaging. The 24-hour run
and Windows BAT launcher have not been fully executed in this environment.
