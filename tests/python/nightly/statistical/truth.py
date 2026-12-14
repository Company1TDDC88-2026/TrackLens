"""The true thresholds, designed false-alarm rates and true baselines of the
seeded synthetic site (#1196), for the statistical checks (#1198).

Everything comes from the site's distributions.json and the detectors'
settings, never from data. The site's laws (generate.py):

- Groups arrive as a Poisson process, people_per_min / 60 / (1 + extra) a
  second, and a group holds 1 + Poisson(extra) people (extra: the mean of
  group_extra_people).
- Every member stays in view for the group's duration, lognormal(mu, sigma),
  walking at a normal speed (heights a second) and heading the walkway's
  heading plus a normal deviation (degrees).

So the people in view at an instant, and the different people seen in a
window of w seconds, are G + Poisson(extra x G), with G Poisson(rate x
(mean duration + w)): an M/G/infinity queue, as generate.thresholds uses.
"""

import math
from statistics import NormalDist

SAMPLES = 1000  # evenly spaced quantiles per hour in a true value baseline
COUNTS = 100_000  # samples per hour in a true count baseline
TAIL = 1e-12  # a count law ends where less than this is left


def law(truth, name):
    return truth["distributions"][name]


def extra(truth):
    return law(truth, "group_extra_people")["mean"]


def poisson(k, mean):
    if mean <= 0:
        return float(k == 0)
    return math.exp(k * math.log(mean) - mean - math.lgamma(k + 1))


def people_law(truth, window_s=0):
    """P(n people seen), as a list, at an instant (window_s 0) or in a
    window of window_s seconds."""
    duration = law(truth, "duration_s")
    groups_per_s = truth["people_per_min"] / 60 / (1 + extra(truth))
    groups = groups_per_s * (
        math.exp(duration["mu"] + duration["sigma"] ** 2 / 2) + window_s
    )
    pmf = []
    while sum(pmf) < 1 - TAIL:
        n = len(pmf)
        pmf.append(
            sum(
                poisson(k, groups) * poisson(n - k, k * extra(truth))
                for k in range(n + 1)
            )
        )
    return pmf


def nearest_rank(pmf, percentile):
    """The smallest n with P(X <= n) at least percentile / 100: the nearest
    rank percentile of endlessly many samples, as overcrowding.threshold."""
    below = 0.0
    for n, p in enumerate(pmf):
        below += p
        if below >= percentile / 100 - TAIL:
            return n
    return len(pmf) - 1


def histogram(pmf, total=COUNTS):
    """A true count baseline: about total x P(n) samples of every n."""
    return {n: round(total * p) for n, p in enumerate(pmf) if round(total * p)}


def group_sizes(truth, n_min_group):
    """P(size s | size at least n_min_group), as {s: p}, for groups of
    1 + Poisson(extra): the sizes a Gathering baseline scores against."""
    sizes = {}
    s = n_min_group
    while not sizes or sizes[s - 1] > TAIL:
        sizes[s] = poisson(s - 1, extra(truth))
        s += 1
    total = sum(sizes.values())
    return {s: p / total for s, p in sizes.items()}


def size_threshold(sizes, percentile):
    """The smallest size whose midrank reaches percentile, as
    statistics.gathering.score_group_size: every size from it qualifies."""
    for size in sorted(sizes):
        below = sum(p for s, p in sizes.items() if s < size)
        if below + sizes[size] / 2 >= percentile:
            return size
    return max(sizes) + 1


def direction_shares(truth, k):
    """The true share of headings in each of k direction bins: the
    walkway's heading plus the normal deviation, modulo 360."""
    deviation = law(truth, "heading_deviation_degrees")
    heading = NormalDist(
        truth["walkway"]["heading"] + deviation["mean"], deviation["sd"]
    )
    width = 360 / k
    return [
        sum(
            heading.cdf((i + 1) * width + turn) - heading.cdf(i * width + turn)
            for turn in (-360, 0, 360)
        )
        for i in range(k)
    ]


def duration_quantile(truth, q):
    duration = law(truth, "duration_s")
    return math.exp(duration["mu"] + duration["sigma"] * NormalDist().inv_cdf(q))


def speed_quantile(truth, q):
    speed = law(truth, "speed_heights_per_s")
    return NormalDist(speed["mean"], speed["sd"]).inv_cdf(q)


def quantiles(quantile, truth, samples=SAMPLES):
    """samples evenly spaced quantiles of a law: a true value baseline."""
    return [quantile(truth, (i + 0.5) / samples) for i in range(samples)]
