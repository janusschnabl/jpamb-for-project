"""Ablation study: does each fact one tier forwards to a later one actually
help, or would the cascade do just as well without it?

    ∇K          Tier 0's constants K, used as Tier 1's widening thresholds
    K-seeding   Tier 0's constants K, used as Tier 2's fuzzer dictionary
    focus       Tier 1's alarm PCs, used to steer Tier 2's coverage search

The first is deterministic (Tier 1 has no randomness), so one run with K and
one without it is enough. The other two feed the fuzzer, so each is run over
SEEDS seeds with and without the fact, and the two per-seed distributions are
compared with a Mann-Whitney U test (cascade.eval.stats).

    PYTHONPATH=cascade/src:solutions/fuzzer/src uv run python -m cascade.eval.ablation
"""

import contextlib
import io
import statistics
import sys
import time

from cascade.eval.stats import mannwhitneyu
from cascade.pipeline import Cascade
from cascade.tier3.run import case_methods

SEEDS = range(5)


def widening_ablation(cascade: Cascade, methods: list) -> None:
    with_k = without_k = 0
    flipped = []
    for mid in methods:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            base = cascade.run(mid)
            no_k = cascade.run(mid, use_widening_k=False)
        base_no = {q for q, v in base.verdicts.items() if v.tier == 1 and v.answer == "no"}
        no_k_no = {q for q, v in no_k.verdicts.items() if v.tier == 1 and v.answer == "no"}
        with_k += len(base_no)
        without_k += len(no_k_no)
        if base_no != no_k_no:
            flipped.append((mid, base_no - no_k_no))

    print("=== Widening thresholds (nabla_K), Tier 1, deterministic ===")
    print(f"'no' verdicts from Tier 1 with K:    {with_k}")
    print(f"'no' verdicts from Tier 1 without K: {without_k}")
    print(f"methods where K changes the verdict: {len(flipped)}")
    for mid, lost in flipped:
        print(f"  {mid}: lost proof of {sorted(lost)} when K is dropped")
    print()


def fuzz_ablation(cascade: Cascade, stressed: list, name: str, **disable) -> None:
    per_seed_base = []
    per_seed_ablated = []

    print(f"--- {name}: {len(stressed)} stressed methods x {len(SEEDS)} seeds ---", flush=True)
    for seed in SEEDS:
        start = time.perf_counter()
        base_total = 0
        ablated_total = 0
        for mid in stressed:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                base = cascade.run(mid, fuzz=True, seed=seed)
                ablated = cascade.run(mid, fuzz=True, seed=seed, **disable)
            base_total += len(base.tier2.answers) if base.tier2 else 0
            ablated_total += len(ablated.tier2.answers) if ablated.tier2 else 0
        per_seed_base.append(base_total)
        per_seed_ablated.append(ablated_total)
        elapsed = time.perf_counter() - start
        print(
            f"  seed {seed}: with={base_total} without={ablated_total}  ({elapsed:.1f}s)",
            flush=True,
            file=sys.stderr,
        )

    u, p = mannwhitneyu(per_seed_base, per_seed_ablated)
    print(f"=== {name}, Tier 2, {len(stressed)} stressed methods, {len(SEEDS)} seeds ===")
    print(f"queries resolved per seed, with the fact:    {per_seed_base}")
    print(f"queries resolved per seed, without the fact: {per_seed_ablated}")
    print(
        f"median {statistics.median(per_seed_base)} vs "
        f"{statistics.median(per_seed_ablated)}, "
        f"Mann-Whitney U={u:.1f}, p={p:.4f}"
    )
    print()


def main():
    cascade = Cascade()
    methods = list(case_methods(cascade))
    print(f"{len(methods)} case methods", flush=True)

    widening_ablation(cascade, methods)

    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        stressed = [mid for mid in methods if cascade.run(mid).undecided()]
    print(f"{len(stressed)} stressed (left undecided after Tiers 0-1)", flush=True)

    fuzz_ablation(cascade, stressed, "K-seeding (fuzzer dictionary)", use_k_seeding=False)
    fuzz_ablation(cascade, stressed, "Focused coverage (alarm PCs)", use_focus=False)


if __name__ == "__main__":
    main()
