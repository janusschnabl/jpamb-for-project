"""Cost of the cascade's early exit: how much time does it save over running
every tier on every query, regardless of what an earlier tier already decided?

    PYTHONPATH=cascade/src:solutions/fuzzer/src uv run python -m cascade.eval.runtime
"""

import contextlib
import io

from cascade.pipeline import Cascade
from cascade.tier3.run import case_methods


def main():
    cascade = Cascade()
    methods = list(case_methods(cascade))

    cascade_total = 0.0
    uniform_total = 0.0
    skipped = 0

    for mid in methods:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            cascaded = cascade.run(mid, fuzz=True)
            uniform = cascade.run(mid, fuzz=True, force_all_tiers=True)
        cascade_total += sum(cascaded.seconds.values())
        uniform_total += sum(uniform.seconds.values())
        if len(cascaded.seconds) < len(uniform.seconds):
            skipped += 1

    print(f"methods:                              {len(methods)}")
    print(f"methods where the cascade skipped a tier: {skipped}")
    print(f"cascade total time:                   {cascade_total:.3f} s")
    print(f"uniform pipeline total time:           {uniform_total:.3f} s")
    print(f"saved:                                {uniform_total - cascade_total:.3f} s "
          f"({100 * (1 - cascade_total / uniform_total):.1f}%)")


if __name__ == "__main__":
    main()
