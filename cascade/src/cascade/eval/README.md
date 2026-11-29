# Evaluation

The scripts that produce Tables 3–6 of the paper. They only measure the
pipeline, they never change it. For the pipeline itself and its one-time
setup, see [`cascade/README.md`](../../../README.md).

## Before you start

1. Do the one-time setup in [`cascade/README.md`](../../../README.md#one-time-setup).
2. **Run everything from the repository root** (the folder with `cases/`,
   `target/` and `cascade/`), not from inside `cascade/`. JPAMB looks for
   `target/` in the current directory. Run from anywhere else, a script finds
   0 methods instead of 190.
3. Use the cascade's own Python, `cascade/.venv/bin/python`. It already has
   `cascade`, `jpamb` and the fuzzer installed, so no `PYTHONPATH` is needed.
4. Have Docker running for `tier3.run`, which compiles the patched sources with
   `javac` inside JPAMB's Docker image.

## The scripts

| Table | Command | Methods | Takes |
|---|---|---|---|
| 3 | `cascade/.venv/bin/python -m cascade.eval.coverage` | 155 with ground truth | ~2 min |
| 4 | `cascade/.venv/bin/python -m cascade.tier3.run` | all 190 | ~2 min |
| 5 | `cascade/.venv/bin/python -m cascade.eval.ablation` | all 190 | ~40 min |
| 6 | `cascade/.venv/bin/python -m cascade.eval.runtime` | all 190 | ~4 min |

Every script runs the cascade as JPAMB runs it, answering all six outcomes,
since JPAMB requires an answer for each. Only `coverage` restricts what it
counts, to the three in-scope outcomes.

### Table 3: where the in-scope queries end up (`coverage`)

Runs the full cascade on the 155 methods that carry `@Case` ground truth, and
sorts their divide by zero, out of bounds and assertion error queries into
four fates. It also checks every *no* and *yes* against the ground truth in
`target/stats/cases.txt`.

```
methods scored: 155 (of 190 total, 35 skipped for no ground truth)
queries scored: 465
proof             258 ( 55.5%)
witness only       63 ( 13.5%)
witness+guard      16 (  3.4%)
undecided         128 ( 27.5%)
safety net        274 ( 58.9%)

soundness violations: 1
  jpamb.cases.Dependent.normalizedDistance:(II)I divide by zero: said 'yes' but it never happens
```

The paper's Table 3 uses the first four counts, with *witness only* and
*witness+guard* added up to 79. The one violation is a real crash that the
benchmark's `@Case` annotations never list (Appendix H of the paper).

The 35 methods without ground truth are helpers and canaries, such as
`Calls.fib` or `Group21Cases.scale`, that only other methods call.

### Table 4: guard synthesis (`tier3.run`)

Runs the cascade on all 190 methods, builds a guard for every divide by zero
and out of bounds alarm it can, and checks each guard against the inputs
Tier 2 observed. It prints `KEEP` or `DROP` per guard, then the totals:

```
divide by zero: dropped (inner)          16
divide by zero: kept (inner)             17
divide by zero: kept (outer)              3
divide by zero: not proven safe          89
methods                                 190
out of bounds: dropped (inner)            1
out of bounds: kept (inner)               1
out of bounds: not proven safe           51
guards written                           21 in 6 files
patched sources compile                True
```

*Not proven safe* counts methods, while *kept* and *dropped* count guards, and
one method can get several. *Outer* guards come from a fault inside a called
method, moved up to the caller. The kept guards are written into patched
copies of the sources, which are then compiled, with a diff in
`.cache/jpamb/tier3/guards.diff`.

### Table 5: does each shared fact help? (`ablation`)

Removes one forwarded fact at a time and compares against the full cascade:

- **∇K**: Tier 0's constants as Tier 1's widening thresholds. Tier 1 is
  deterministic, so this runs once.
- **K-seeding**: the same constants as Tier 2's fuzzer dictionary.
- **focus**: Tier 1's alarm locations steering Tier 2's search.

The last two run over 5 seeds each and are compared with a two-sided
Mann-Whitney U test (`cascade/src/cascade/eval/stats.py`). Per-seed progress
goes to stderr while it runs, and the summary to stdout:

```
'no' verdicts from Tier 1 with K:    76
'no' verdicts from Tier 1 without K: 74
...
queries resolved per seed, with the fact:    [249, 250, 248, 248, 250]
queries resolved per seed, without the fact: [243, 242, 240, 242, 242]
median 249 vs 242, Mann-Whitney U=25.0, p=0.0107
...
queries resolved per seed, with the fact:    [249, 250, 248, 248, 250]
queries resolved per seed, without the fact: [249, 250, 248, 249, 251]
median 249 vs 249, Mann-Whitney U=10.0, p=0.6644
```

These counts cover all six outcomes across all 190 methods. That includes
`ok`, which Tier 2 has to confirm for almost every method.

### Table 6: what the early exit saves (`runtime`)

Times the cascade against a version forced to run every tier on every query,
over all 190 methods:

```
cascade total time:                   118.547 s
uniform pipeline total time:           118.772 s
saved:                                0.225 s (0.2%)
```

The seconds depend on the machine, so expect different absolute numbers. The
small saving should hold, though. Tiers 0 and 1 can never settle `ok`, so
Tier 2 runs on nearly every method either way.

## Ground truth and `benchmark.sexp`

`coverage` reads ground truth from `target/stats/cases.txt`, which
`uv run jpamb build` regenerates from the `@Case` annotations.

`jpamb analyse` reads its ground truth from a separate file,
`target/stats/benchmark.sexp`. It is only regenerated by
`jpamb build --benchmark <interpreter>`, which needs a complete bytecode
interpreter. The only one in this repository, `solutions/dynamic`, implements
too few instructions and silently drops most entries. So don't regenerate it.
If `jpamb checkhealth` or `jpamb analyse` reports a missing or wrong entry,
fix that entry by hand from `cases.txt`.

## Last checked

On this code:
- `pytest`, `jpamb checkhealth` and `jpamb analyse` were re-run and pass.
- The outputs above come from earlier runs of `coverage`, `tier3.run`,
  `ablation` and `runtime` on the same code. They were not re-run for this
  README.
