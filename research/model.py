#!/usr/bin/env python3
"""Core model: trusted spine, chainwork, and the estimated-work bar.

The node ships a trusted header spine up to a checkpoint t0.  It finalises a
candidate only when the candidate proves enough work since t0.  The bar here is
the *estimated-work bar*: a power law fitted to the hashrate path, converted to
cumulative work, normalised to the actual hashrate at t0.  The actual hashrate
is measured over the last completed difficulty period, so the bar is causal.

    H(d)  = 10^(A + N log10 d)          hashrate laws, d = days since genesis
    H_bot = H_med / 4.05                 bottom = median / 4.05, below the low
    r0    = H_bot(t0) / H_actual(t0)
    bar(T) = r0 * law_bar(t0, T)         target blocks at the anchor hashrate
    Phi(T) = bar(T) / honest_work(T)     honest finalises iff Phi <= 1;
                                          an s-fork is kept out iff Phi > s.

All work is in hashes; `law_bar` and the candidate work are both divided by
A0*TARGET, so the 2^32 factors cancel.  The rule is evaluated with the bottom
law, the base level.
"""
import json
import math
import os
from bisect import bisect_right

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

GENESIS = 1231006505          # 2009-01-03 18:15:05 UTC
YEAR = 31557600.0             # Julian year, seconds
TARGET = 600.0                # seconds per block
WORK = 2 ** 32                # hashes per unit difficulty per block
MATURITY = 100               # minimum bar (target blocks at the anchor)
MARGIN_TAU = 2.6             # years; the anchor gap loses 1/e of its weight
                             # at this age (fit to the measured mean
                             # reversion of log(actual/median))

# Hashrate power law, EH/s, OLS on the spine over the 2014-2024 difficulty
# periods (log10 H = A + N log10 d, d in days since genesis).  The bottom law is
# the same line divided by HASH_BOTTOM_DIV, which sits about 16% below the
# lowest realised hashrate in that window (the first 2014 period).
HASH_A = -30.185
HASH_N = 8.859
HASH_BOTTOM_DIV = 4.05
HASH_P = HASH_N


def load(chain):
    with open(os.path.join(DATA, f"{chain}.json")) as f:
        return sorted(json.load(f), key=lambda r: r[1])


class Chain:
    """A sampled header spine; difficulty is a step function per period."""

    def __init__(self, name):
        self.name = name
        self.rows = load(name)
        self.t = [r[1] for r in self.rows]
        self.d = [r[2] for r in self.rows]
        self.h = [r[0] for r in self.rows]
        self.t0, self.t1 = self.t[0], self.t[-1]
        self.np = len(self.rows) - 1
        self.cum = [0.0]
        for j in range(self.np):
            self.cum.append(self.cum[-1] +
                            (self.h[j + 1] - self.h[j]) * self.d[j] * WORK)

    def x(self, t):
        """Years since genesis."""
        return (t - GENESIS) / YEAR

    def D(self, t):
        i = min(max(bisect_right(self.t, t) - 1, 0), len(self.d) - 1)
        return self.d[i]

    def w(self, t):
        """Work of one block at the difficulty active at t (hashes)."""
        return self.D(t) * WORK

    def work(self, t0, t1):
        """Realised chainwork (hashes) over [t0, t1], O(log n)."""
        if t1 <= t0:
            return 0.0
        t0 = max(t0, self.t0)
        t1 = min(t1, self.t1)
        if t1 <= t0:
            return 0.0
        i0 = min(max(bisect_right(self.t, t0) - 1, 0), self.np - 1)
        i1 = min(max(bisect_right(self.t, t1) - 1, 0), self.np - 1)
        per = lambda j: (self.h[j + 1] - self.h[j]) * self.d[j] * WORK
        if i0 == i1:
            return (t1 - t0) / (self.t[i0 + 1] - self.t[i0]) * per(i0)
        head = per(i0) * (self.t[i0 + 1] - t0) / (self.t[i0 + 1] - self.t[i0])
        tail = per(i1) * (t1 - self.t[i1]) / (self.t[i1 + 1] - self.t[i1])
        return head + (self.cum[i1] - self.cum[i0 + 1]) + tail


BTC = Chain("BTC")


def law_median(t):
    """Median hashrate law, EH/s: the 2014-2024 power law."""
    d = (t - GENESIS) / 86400.0
    return 10 ** (HASH_A + HASH_N * math.log10(d)) if d > 0 else 0.0


def law_bottom(t):
    """Bottom hashrate law, EH/s: the median divided by 4.05."""
    d = (t - GENESIS) / 86400.0
    a = HASH_A - math.log10(HASH_BOTTOM_DIV)
    return 10 ** (a + HASH_N * math.log10(d)) if d > 0 else 0.0


def actual_hashrate(t):
    """Realised hashrate over the sampled period containing t, EH/s."""
    i = min(max(bisect_right(BTC.t, t) - 1, 0), BTC.np - 1)
    dt = BTC.t[i + 1] - BTC.t[i]
    dh = BTC.h[i + 1] - BTC.h[i]
    return dh * BTC.d[i] * WORK / dt / 1e18


def anchor_hashrate(t):
    """Realised hashrate over the last completed period at or before t, EH/s.

    The period containing t is still open at t, so a node at t cannot measure
    it.  The previous completed period is the latest one it can know without
    reading the candidate's own post-anchor headers.  For t on a period
    boundary this is the period that ends at t; for t inside a period it is
    the period before the current one.
    """
    i = bisect_right(BTC.t, t) - 2
    i = min(max(i, 0), BTC.np - 1)
    # The last row can be a provisional tip; its period is not complete.
    if i == BTC.np - 1 and BTC.rows[-1][0] % 2016:
        i -= 1
    dt = BTC.t[i + 1] - BTC.t[i]
    dh = BTC.h[i + 1] - BTC.h[i]
    return dh * BTC.d[i] * WORK / dt / 1e18


def anchor_r0(t0):
    """Bottom-law estimated hashrate / realised hashrate at the checkpoint."""
    return law_bottom(t0) / anchor_hashrate(t0)


def anchor_r0_median(t0):
    return law_median(t0) / anchor_hashrate(t0)


def anchor_work(t0, t1):
    """Realised chainwork over [t0, t1] in target blocks at the anchor.

    One unit is A0*TARGET hashes, where A0 is the anchor hashrate.  The bar
    r0*law_bar is in the same units, so the two can be compared directly.
    """
    a0 = anchor_hashrate(t0)
    if a0 <= 0:
        return 0.0
    return BTC.work(t0, t1) / (a0 * 1e18 * TARGET)


def law_bar(t0, T, p=HASH_P):
    """Cumulative power-law work since t0, in target blocks at the anchor.

    `p` is the law's exponent on time; the amplitude cancels because r0
    carries it.
    """
    a0 = BTC.x(t0)
    x = T / (YEAR * a0)
    return a0 * YEAR / (TARGET * (p + 1.0)) * \
        ((1.0 + x) ** (p + 1.0) - 1.0)


def est_work_bar(t0, T):
    """The estimated-work bar: max(MATURITY, r0 * cumulative power-law work)."""
    return max(MATURITY, anchor_r0(t0) * law_bar(t0, T))


def est_work_bar_median(t0, T):
    return max(MATURITY, anchor_r0_median(t0) * law_bar(t0, T))


def phi_est(t0, T):
    """Estimated-work bar / honest work.  <=1 live, >s keeps an s-fork out."""
    h = anchor_work(t0, t0 + T)
    return est_work_bar(t0, T) / h if h > 0 else float("inf")


def phi_est_median(t0, T):
    h = anchor_work(t0, t0 + T)
    return est_work_bar_median(t0, T) / h if h > 0 else float("inf")


def network_share_to_honest(s):
    """An s share of the network is s/(1-s) of honest work."""
    return s / (1.0 - s)


def margin_weight(age):
    """Weight kept on the anchor gap at this age: 1 now, 0 when stale.

    The gap between the actual hashrate and the median law mean-reverts.  Its
    slope against its own past is 0.83 at one year and 0.10 at three years, so
    a weight of 1 holds an estimate that the data no longer support.
    """
    return math.exp(-((age / YEAR) / MARGIN_TAU) ** 2)
