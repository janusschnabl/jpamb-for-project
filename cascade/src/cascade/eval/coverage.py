"""RQ1: safety-net coverage against JPAMB's own ground truth (`@Case`
annotations, via target/stats/cases.txt), independent of `jpamb analyse`'s
benchmark.sexp path. Reports, per outcome, how many queries the cascade
proves impossible (Tier 0-1), witnesses (Tier 2), resolves with a verified
guard (Tier 3), or leaves undecided - and checks that no "no" or "yes" is
ever contradicted by the ground truth (soundness / witness correctness).

    PYTHONPATH=cascade/src:solutions/fuzzer/src uv run python -m cascade.eval.coverage
"""

import collections
import contextlib
import io
from pathlib import Path

from cascade.pipeline import Cascade
from cascade.tier3.guards import candidates, over_rejections
from cascade.tier3.run import case_methods

ROOT = Path(__file__).parents[4]

# The three outcomes the proposal and the paper's Table 3 score. ok, null
# pointer and non-termination are explicitly out of scope.
IN_SCOPE = {"divide by zero", "out of bounds", "assertion error"}


def ground_truth() -> dict[str, set[str]]:
    truth: dict[str, set[str]] = {}
    for line in (ROOT / "target" / "stats" / "cases.txt").read_text(encoding="utf-8").splitlines():
        if "->" in line:
            truth.setdefault(line.split()[0], set()).add(line.rsplit("->", 1)[1].strip())
    return truth


def main():
    truth = ground_truth()
    cascade = Cascade()
    all_methods = list(case_methods(cascade))
    methods = [mid for mid in all_methods if str(mid) in truth]

    counts = collections.Counter()
    unsound = []
    guard_kept_for = collections.defaultdict(set)

    for mid in methods:
        key = str(mid)
        real = truth[key]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            result = cascade.run(mid, fuzz=True)
            guards = candidates(cascade.bc, result)
        observed = result.tier2.fuzz.observed if result.tier2 and result.tier2.fuzz else []
        for g in guards:
            if not over_rejections(g, observed):
                guard_kept_for[key].add(g.error)

        for query in IN_SCOPE:
            v = result.verdicts[query]
            happens = query in real
            if v.answer == "no":
                counts["proof"] += 1
                if happens:
                    unsound.append((key, query, "no", "but it happens"))
            elif v.answer == "yes":
                if query in guard_kept_for[key]:
                    counts["witness+guard"] += 1
                else:
                    counts["witness only"] += 1
                if not happens:
                    unsound.append((key, query, "yes", "but it never happens"))
            else:
                counts["undecided"] += 1

    total = sum(counts.values())
    print(f"methods scored: {len(methods)} (of {len(all_methods)} total, {len(all_methods) - len(methods)} skipped for no ground truth)")
    print(f"queries scored: {total}")
    for key in ("proof", "witness only", "witness+guard", "undecided"):
        print(f"{key:15} {counts[key]:5} ({100 * counts[key] / total:5.1f}%)")
    safety_net = counts["proof"] + counts["witness+guard"]
    print(f"{'safety net':15} {safety_net:5} ({100 * safety_net / total:5.1f}%)")
    print()
    print(f"soundness violations: {len(unsound)}")
    for key, query, answer, why in unsound[:20]:
        print(f"  {key} {query}: said {answer!r} {why}")


if __name__ == "__main__":
    main()
