# Cascade: Cheap Before Expensive

A four-tier analysis for JPAMB that decides which runtime errors a JVM method
can raise, asking the cheapest tier first, and turns the errors it cannot rule
out into guards at the start of the method.

| Tier | Kind | Answers | Hands to later tiers | Code |
|---|---|---|---|---|
| 0 | syntactic | *no*: no instruction that can cause the error is reachable | the program's constants K | `tier0/` |
| 1 | interval analysis | *no*: no input can reach the error | alarms (where an error could not be ruled out) | `tier1/` |
| 2 | coverage-guided fuzzing | *yes*, with the input that crashes | every input it ran and how it ended | `tier2/` |
| 3 | guard synthesis | a check at method entry that rejects the crashing inputs | | `tier3/` |

A query is one question about one method, such as "can it divide by zero?".
Each query goes down the tiers and stops at the first one that can decide it.
`pipeline.py` wires the tiers together. To reproduce the paper's tables, see
[`src/cascade/eval/README.md`](src/cascade/eval/README.md).

## One-time setup

1. Install `uv`, Docker (or Podman) and a JDK, as in
   [`docs/setup.md`](../docs/setup.md), and check the benchmark is healthy:
   ```bash
   uv run jpamb checkhealth
   ```
2. Only if you change a `.java` file under `cases/`: rebuild the benchmark.
   This compiles it, decompiles it to JSON and regenerates
   `target/stats/cases.txt`, using Docker:
   ```bash
   uv run jpamb build
   ```
   A new case class must also be added to the `caseclasses` list in
   `cases/jpamb/Runtime.java`, or it is compiled but never documented.
3. Create the cascade's own environment. This installs `cascade`, plus `jpamb`
   and the fuzzer (`solutions/fuzzer`) as editable dependencies, into
   `cascade/.venv`:
   ```bash
   cd cascade && uv sync && cd ..
   ```

## Run everything from the repository root

JPAMB looks for `target/` in the current directory. Run from inside `cascade/`
and the cascade silently finds no methods. Every command below assumes you are
in the folder that contains `cases/`, `target/` and `cascade/`.

## Analyse one method

`pipeline.py` is installed as the `cascade` command and follows JPAMB's
analysis protocol ([`docs/rules.md`](../docs/rules.md)):

```bash
cascade/.venv/bin/cascade 'jpamb.cases.Simple.divideByN:(I)I'
```

It prints one prediction per outcome to stdout, and which tier decided each
one to stderr:

```
divide by zero: yes (tier 2)
null pointer: no (tier 0)
...
divide by zero;yes
null pointer;no
```

The words it prints are `no` (proven impossible), `no-run` (the method has no
parameters, its single run finished, and the error never happened), `yes` (a
crashing input was found) and `maybe` (undecided).
`cascade/.venv/bin/cascade info` prints the analysis's name, version, group and
tags.

## Score it on the whole benchmark

```bash
uv run jpamb analyse cascade/.venv/bin/cascade
```

This runs all 155 methods with ground truth, 3 times each, and prints JPAMB's
score. It takes about 3–4 minutes. Add `-N 1` for a single iteration, or
`-f Simple` to run only matching methods.

Two options in `docs/rules.md` don't work with this version of JPAMB:
- `--format=json` no longer exists.
- `--report` refuses to write a report, because `Arrays.secretThenDivide` and
  `Group21Cases.secretThenDivide` share a name.

To follow [`docs/python.md`](../docs/python.md) instead, use a separate
environment:

```bash
uv venv --no-project --clear --prompt jpamb-eval .jpamb-eval
source .jpamb-eval/bin/activate
uv pip install --editable . --editable solutions/fuzzer --editable cascade
jpamb analyse cascade
```

## Run a single tier

| Command | What it shows |
|---|---|
| `cascade/.venv/bin/tier0-absence '<method>'` | which outcomes have a reachable fault site |
| `cascade/.venv/bin/tier0-constants '<method>'` | the constants K and strings mined from the method |
| `cascade/.venv/bin/tier1-intervals '<method>'` | Tier 1's verdicts and its alarms |
| `cascade/.venv/bin/python -m cascade.tier3.run` | the whole cascade on every method, then writes the kept guards into patched sources and compiles them |

Tier 3 writes the patched sources and a `guards.diff` to `.cache/jpamb/tier3/`,
and never touches `cases/`. It compiles them with `javac` inside JPAMB's Docker
image, so Docker has to be running.

## From Python

```python
from cascade.pipeline import Cascade

cascade = Cascade()
result = cascade.run("jpamb.cases.Simple.divideByN:(I)I", fuzz=True)
result.verdicts["divide by zero"]   # Verdict(answer='yes', tier=2)
result.tier2.witnesses              # the crashing inputs
result.tier1.alarms                 # where Tier 1 could not rule an error out
result.seconds                      # time spent per tier
```

Without `fuzz=True`, only Tiers 0 and 1 run. The keyword-only arguments
`seed`, `use_widening_k`, `use_k_seeding`, `use_focus` and `force_all_tiers`
exist for the evaluation. They switch off one shared fact, or turn off the
early exit.

## Tests

```bash
cascade/.venv/bin/python -m pytest cascade/tests -q
```

All 344 tests should pass. They include a soundness check: no *no* from
Tier 0 or 1 may contradict the benchmark's `@Case` ground truth.

## Assumptions and limits

- Tier 1 assumes assertions are enabled and array arguments are never null.
- Tier 1 only models `int`-like values and arrays of them. A method using
  `long`, `double` or `String` gets *maybe* from it.
- Tier 2 cannot build inputs of type `jpamb.utils.Smith`, so it leaves those
  methods undecided.
- Tier 3 only builds guards for divide by zero and out of bounds, and only
  from constants, `+`, `−`, `×` and parameters that are never reassigned.
