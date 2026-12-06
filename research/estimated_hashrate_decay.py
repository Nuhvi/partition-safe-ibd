#!/usr/bin/env python3
"""Why the margin weight falls with the age of the anchor.

The margin is the distance from the actual hashrate to the median law at the
latest trusted block.  That distance is one point, and the bar holds it for
the whole wait.  Holding it forever is a random-walk forecast of a series that
mean-reverts: the measured slope of log(actual/median) against its own past is
near 1 at a quarter of a year and near 0 at three years.

The left panel draws the weight that follows from that measurement:

    w(age) = exp[ -(age / 2.6 years)^2 ]

The right panel shows what the weight does to the finality test.  Phi is the
bar divided by the honest work.  Without the decay, the bar holds the distance
at full weight, so the spread of Phi grows with the age of the anchor; at four
and five years it climbs above 1 and the honest chain is denied, and it falls
below the 5% line.  The decayed rule stays inside the corridor at every age.

Anchors before 2014 are skipped: the fit is a backward extrapolation there.
The envelope is evaluated at the moment, so the anchor period is complete;
the live bar at the anchor uses the last completed period before it.

Outputs figures/estimated_hashrate_decay.png.
"""
import math

import numpy as np

import model as M
import figs
from figs import BLUE, GREEN, GREY, INK, ORANGE, RED
from margin_lookback import SPECS, series

S5 = M.network_share_to_honest(0.05)
ANCHOR_FROM = 2014.0
LAGS = (0.25, 0.5, 1.0, 2.0, 3.0)


def envelope(weight):
    """Worst cumulative Phi per lookback for a weight rule (None = hold)."""
    t, act, bot, med, dt = series()
    n = len(t)
    d = [act[k] / med[k] for k in range(n)]
    t_moment = M.BTC.t1 - 10 * M.YEAR
    t_anchor = M.GENESIS + (ANCHOR_FROM - 2009) * M.YEAR
    out = []
    for _label, shift in SPECS:
        lo, hi = 9.9, 0.0
        for j in range(n):
            if t[j] < t_moment or j < shift:
                continue
            i = j - shift
            if t[i] < t_anchor:
                continue
            w = 1.0 if weight is None else weight(t[j] - t[i])
            num = sum(bot[k] * d[i] ** w * dt[k] for k in range(i, j))
            den = sum(act[k] * dt[k] for k in range(i, j))
            phi = num / den if den > 0 else 9.9
            lo, hi = min(lo, phi), max(hi, phi)
        out.append((lo, hi))
    return out


def reversion():
    """Measured slope of log(actual/median) against its own past, 2016+."""
    from bisect import bisect_left
    t, act, _bot, med, _dt = series()
    v = [math.log(a / m) for a, m in zip(act, med)]
    out = []
    for lag in LAGS:
        xs, ys = [], []
        for k in range(len(t)):
            if 2009 + M.BTC.x(t[k]) < 2016.0:
                continue
            i = bisect_left(t, t[k] + lag * M.YEAR)
            if i >= len(t):
                continue
            xs.append(v[k])
            ys.append(v[i])
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / \
            sum((x - mx) ** 2 for x in xs)
        out.append((lag, b))
    return out


def fig():
    hold = envelope(None)
    decay = envelope(M.margin_weight)
    ages = [s / 26.0 for _label, s in SPECS]
    slopes = reversion()

    fig, (a1, a2) = figs.plt.subplots(
        1, 2, figsize=(12.4, 4.9), gridspec_kw={"width_ratios": [1, 1.15]})

    tt = np.linspace(0.0, 5.0, 251)
    a1.plot(tt, [M.margin_weight(x * M.YEAR) for x in tt], color=BLUE, lw=1.6,
            label=r"weight $w=\exp[-(age/2.6\,\mathrm{y})^2]$")
    a1.plot([0, 5], [1, 1], color=GREY, lw=1.3, ls="--",
            label="no decay: weight 1, held")
    a1.plot([x for x, _ in slopes], [b for _, b in slopes], "o", color=INK,
            ms=5.5, label="measured slope of log(actual/median)")
    a1.set_xlim(0, 5)
    a1.set_ylim(0, 1.06)
    a1.set_xlabel("age of the anchor (years)")
    a1.set_ylabel("weight kept on the anchor distance")
    a1.set_title("the distance ages, so its weight falls")
    a1.legend(fontsize=7.6, loc="upper right", framealpha=0.93)
    a1.grid(alpha=0.25)

    a2.axhspan(1e-2, S5, color=RED, alpha=0.10)
    a2.axhspan(1.0, 2.0, color=ORANGE, alpha=0.10)
    a2.fill_between(ages, [h[0] for h in hold], [h[1] for h in hold],
                    color=GREY, alpha=0.30, lw=0,
                    label=r"no decay: min to max $\Phi$")
    a2.plot(ages, [h[0] for h in hold], color=GREY, lw=1.3, ls="--")
    a2.plot(ages, [h[1] for h in hold], color=GREY, lw=1.3, ls="--")
    a2.fill_between(ages, [d[0] for d in decay], [d[1] for d in decay],
                    color=BLUE, alpha=0.28, lw=0,
                    label=r"decayed weight: min to max $\Phi$")
    a2.plot(ages, [d[0] for d in decay], color=BLUE, lw=1.5)
    a2.plot(ages, [d[1] for d in decay], color=BLUE, lw=1.5)
    a2.axhline(S5, color=RED, lw=1.1)
    a2.axhline(1.0, color=ORANGE, lw=1.1)
    a2.text(0.03, 0.055, "5% fork passes below", color=RED, fontsize=7.4,
            transform=a2.transAxes)
    a2.text(0.03, 0.93, "honest chain denied above", color=ORANGE,
            fontsize=7.4, transform=a2.transAxes)
    a2.set_xscale("log")
    a2.set_yscale("log")
    a2.set_ylim(0.03, 1.6)
    a2.set_xlim(0.03, 5.5)
    a2.set_xticks(ages)
    a2.set_xticklabels(["2w", "1m", "3m", "6m", "1y", "2y", "3y", "4y", "5y"],
                       fontsize=7.0)
    a2.set_yticks([0.05, 0.1, 0.2, 0.5, 1.0])
    a2.set_yticklabels(["0.05", "0.1", "0.2", "0.5", "1"])
    a2.set_xlabel("age of the anchor")
    a2.set_ylabel(r"$\Phi$ = bar / honest work")
    a2.set_title("finality test over the last 10 years, anchors 2014+")
    a2.legend(fontsize=7.6, loc="lower left", framealpha=0.93)
    a2.grid(alpha=0.25, which="major")

    figs.save(fig, "estimated_hashrate_decay.png")


if __name__ == "__main__":
    fig()
