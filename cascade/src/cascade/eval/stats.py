"""A dependency-free Mann-Whitney U test (normal approximation with tie and
continuity correction), so the evaluation does not need scipy for one test."""

import math
from collections import Counter


def mannwhitneyu(x: list[float], y: list[float]) -> tuple[float, float]:
    """Two-sided Mann-Whitney U test. Returns (U, p), U being the statistic
    for x. Matches scipy.stats.mannwhitneyu(x, y) within the normal
    approximation scipy itself falls back to once a sample has ties."""
    n1, n2 = len(x), len(y)
    if n1 == 0 or n2 == 0:
        raise ValueError("both samples must be non-empty")

    combined = sorted((v, 0) for v in x) + sorted((v, 1) for v in y)
    combined.sort(key=lambda t: t[0])

    ranks: list[float] = [0.0] * len(combined)
    i = 0
    while i < len(combined):
        j = i
        while j < len(combined) and combined[j][0] == combined[i][0]:
            j += 1
        avg_rank = (i + 1 + j) / 2  # 1-based, averaged over the tied block
        for k in range(i, j):
            ranks[k] = avg_rank
        i = j

    rank_sum_x = sum(r for r, (_, grp) in zip(ranks, combined) if grp == 0)
    u1 = rank_sum_x - n1 * (n1 + 1) / 2
    u2 = n1 * n2 - u1
    u = min(u1, u2)

    tie_counts = Counter(v for v, _ in combined)
    n = n1 + n2
    tie_term = sum(t**3 - t for t in tie_counts.values())
    sigma = math.sqrt(n1 * n2 / 12 * ((n + 1) - tie_term / (n * (n - 1)))) if n > 1 else 0.0

    mu = n1 * n2 / 2
    if sigma == 0:
        return u1, 1.0
    z = (abs(u1 - mu) - 0.5) / sigma  # continuity correction
    p = 2 * (1 - 0.5 * (1 + math.erf(z / math.sqrt(2))))
    return u1, min(p, 1.0)
