# SPDX-License-Identifier: CC0-1.0
"""Deterministic percentile cluster-bootstrap confidence interval."""

import math
import random


def _percentile(values, probability):
    """Linear-interpolated percentile of an ascending sequence."""
    position = (len(values) - 1) * probability
    lower = math.floor(position)
    upper = math.ceil(position)
    fraction = position - lower
    return values[lower] + (values[upper] - values[lower]) * fraction


def interval(groups, seed=1, n=10000):
    """Return (mean, lower, upper) for a 95% cluster bootstrap CI.

    Each group is a nonempty list of finite numeric paired differences.
    The estimate is the equal-weight mean of the group means. Whole groups
    are resampled with replacement using a local Random instance.
    """
    if not isinstance(groups, list) or not groups:
        raise ValueError("groups must be a nonempty list of nonempty lists")
    if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
        raise ValueError("n must be a positive integer")

    means = []
    for group in groups:
        if not isinstance(group, list) or not group:
            raise ValueError("each group must be a nonempty list")
        total = 0.0
        for value in group:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("group values must be int or float")
            try:
                value = float(value)
            except (OverflowError, ValueError) as exc:
                raise ValueError("group values must be finite numbers") from exc
            if not math.isfinite(value):
                raise ValueError("group values must be finite numbers")
            total += value
        means.append(total / len(group))

    estimate = math.fsum(means) / len(means)
    if len(means) == 1:
        return (estimate, None, None)

    rng = random.Random(seed)
    count = len(means)
    replicates = []
    for _ in range(n):
        total = 0.0
        for _ in range(count):
            total += means[rng.randrange(count)]
        replicates.append(total / count)

    replicates.sort()
    lower = _percentile(replicates, 0.025)
    upper = _percentile(replicates, 0.975)
    return (estimate, lower, upper)
