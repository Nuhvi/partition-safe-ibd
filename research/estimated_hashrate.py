#!/usr/bin/env python3
"""Actual hashrate against a band of decayed margin bars.

The bar is the bottom law times the actual/median distance at the anchor,
raised to a weight that falls with the age of the anchor:

    bar(t) = bottom(t) * [ actual(t-X) / median(t-X) ] ** w(X)
    w(X)   = exp[ -(X / 2.6 years)^2 ]

The weight is 1 at zero age, so a fresh anchor gives the old bar.  As the
anchor ages the bar reverts to the bottom law, because the gap between the
actual and the median law mean-reverts.

The figure draws the two-week and three-year ages as reference edges and
fills the true minimum and maximum over every age in between.  The bar is
not monotone in age, so the two edges are not a bound.  The band starts
where a three-year anchor exists, so the left edge is a data limit, not a
policy.

The band starts at the first three-year anchor inside the 2014+ scope.
Earlier anchors are outside the rule: before 2014 the fit is a backward
extrapolation and the law sits far above the network, so the band sits on the
actual instead of below it.

Outputs figures/estimated_hashrate.png.
"""
import datetime

import numpy as np

import model as M
import figs
from figs import BLUE, GREEN, INK, ORANGE, PURPLE

S5 = M.network_share_to_honest(0.05)

# (label, anchor age in 2016-block periods).  1 period = two weeks.
FRESH = ("2 weeks", 1)
STALE = ("3 years", 78)
WINDOWS = (("2 weeks", 1), ("1 month", 2), ("3 months", 6), ("6 months", 12),
           ("1 year", 26), ("2 years", 52), ("3 years", 78), ("4 years", 104),
           ("5 years", 130))
ANCHOR_FROM = 2014.0            # the documented scope of the margin
PERIOD = M.YEAR / 26.0          # one 2016-block difficulty period


def q(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p * (len(xs) - 1)))] if xs else float("nan")


def year_of(t):
    return 2009 + M.BTC.x(t)


def rows_since(year):
    return [r[1] for r in M.BTC.rows if year_of(r[1]) >= year]


def periods():
    """(midpoint, actual, bottom, median) per difficulty period, in EH/s."""
    out = []
    for j in range(len(M.BTC.rows) - 1):
        t0, t1 = M.BTC.t[j], M.BTC.t[j + 1]
        dt = t1 - t0
        nb = M.BTC.h[j + 1] - M.BTC.h[j]
        mid = (t0 + t1) / 2.0
        out.append((mid,
                    nb * M.BTC.d[j] * M.WORK / dt / 1e18,
                    M.law_bottom(mid),
                    M.law_median(mid)))
    return out


def margin(p, shift):
    """The decayed margin bar with an anchor `shift` periods earlier."""
    d = [row[1] / row[3] for row in p]
    out = []
    for j in range(shift, len(p)):
        w = M.margin_weight(p[j][0] - p[j - shift][0])
        out.append(p[j][2] * d[j - shift] ** w)
    return out


def edge(p, shift, n):
    """The margin bar array, NaN before the first anchor."""
    b = np.full(n, np.nan)
    b[shift:] = margin(p, shift)
    return b


def table():
    ts = rows_since(2016)
    rb = [M.law_bottom(t) / M.actual_hashrate(t) for t in ts]
    rm = [M.law_median(t) / M.actual_hashrate(t) for t in ts]
    print("H_est/H_actual, 2016+  bottom %.2f/%.2f/%.2f  median %.2f/%.2f/%.2f"
          % (q(rb, .05), q(rb, .5), q(rb, .95),
             q(rm, .05), q(rm, .5), q(rm, .95)))


def margin_stats():
    p = periods()
    scope = M.BTC.t1 - 10 * M.YEAR
    print("bottom law x decayed margin, last 10 years, anchors 2014+:")
    for label, shift in WINDOWS:
        bar = margin(p, shift)
        fp = fn = 0
        for j, b in zip(range(shift, len(p)), bar):
            if p[j][0] < scope or year_of(p[j - shift][0]) < ANCHOR_FROM:
                continue
            fp += b < S5 * p[j][1]
            fn += b > p[j][1]
        print(f"  {label:>8}: {fp} moments below 5% of actual, "
              f"{fn} moments above actual")


def latest():
    """Print the newest spine sample; it can be a partial period."""
    t = M.BTC.t1
    a = M.actual_hashrate(t)
    b = M.law_bottom(t)
    m = M.law_median(t)
    part = " (partial period)" if M.BTC.rows[-1][0] % 2016 else ""
    day = datetime.datetime.fromtimestamp(t, datetime.UTC)
    print("latest %s%s: actual %.0f EH/s, bottom %.0f (%.2fx), "
          "median %.0f (%.2fx)"
          % (day.strftime("%Y-%m-%d"), part, a, b, b / a, m, m / a))
    p = periods()
    for label, shift in (FRESH, STALE):
        bar = margin(p, shift)[-1]
        print(f"latest {label} anchor: bar %.0f EH/s (%.2fx actual)"
              % (bar, bar / p[-1][1]))


def fig():
    p = periods()
    n = len(p)
    xs = [datetime.datetime.fromtimestamp(row[0], datetime.UTC) for row in p]
    times = np.array([row[0] for row in p])
    act = np.array([row[1] for row in p])
    bot = np.array([row[2] for row in p])
    med = np.array([row[3] for row in p])

    ceil = edge(p, FRESH[1], n)
    floor = edge(p, STALE[1], n)
    # The bar is not monotone in anchor age, so the two edges are not a bound.
    # Fill the true min/max over every age from two weeks to three years.
    d = [row[1] / row[3] for row in p]
    lo = np.full(n, np.nan)
    hi = np.full(n, np.nan)
    for j in range(STALE[1], n):
        vals = [p[j][2] * d[j - s] ** M.margin_weight(p[j][0] - p[j - s][0])
                for s in range(1, STALE[1] + 1)]
        lo[j], hi[j] = min(vals), max(vals)
    # The band is only valid where the oldest anchor is inside the 2014+ scope.
    # Before that the three-year anchor is a backward extrapolation and the
    # fill is meaningless (it can be orders of magnitude away from the actual).
    begin = next(j for j in range(STALE[1], n)
                 if year_of(p[j - STALE[1]][0]) >= ANCHOR_FROM)
    ceil[:begin] = np.nan
    floor[:begin] = np.nan
    lo[:begin] = np.nan
    hi[:begin] = np.nan

    fig, ax = figs.plt.subplots(figsize=(12.4, 5.9))
    cut = xs[-1].strftime("%Y-%m-%d")

    band = ax.fill_between(xs, lo, hi, color="#50569d", alpha=0.24,
                           lw=0, zorder=2,
                           label="bar band, every anchor age in between")
    h_act, = ax.plot(xs, act, color=INK, lw=1.0, zorder=7,
                     label=f"actual hashrate (spine, to {cut})")
    h_ceil, = ax.plot(xs, ceil, color=BLUE, lw=0.9, ls=(0, (4, 2)), zorder=5,
                      label=f"bar, anchor {FRESH[0]} earlier "
                            f"(weight {M.margin_weight(FRESH[1] * PERIOD):.2f})")
    h_floor, = ax.plot(xs, floor, color=PURPLE, lw=0.9, ls=(0, (4, 2)),
                       zorder=5,
                       label=f"bar, anchor {STALE[0]} earlier "
                             f"(weight {M.margin_weight(STALE[1] * PERIOD):.2f})")
    h_bot, = ax.plot(xs, bot, color=GREEN, lw=0.8, ls="--", zorder=6,
                     label="hashrate law, bottom")
    h_med, = ax.plot(xs, med, color=ORANGE, lw=0.8, ls="-.", zorder=6,
                     label="hashrate law, median")

    ax.set_xlim(xs[0], xs[-1])
    ax.set_yscale("log")
    ax.set_ylim(1e-13, 1e4)
    ax.set_yticks([1e-12, 1e-9, 1e-6, 1e-3, 1, 1e3])
    ax.set_yticklabels(["0.000000000001", "0.000000001", "0.000001",
                        "0.001", "1", "1,000"])
    ax.set_xlabel("date")
    ax.set_ylabel("hashrate (EH/s, log)")
    ax.set_title("actual hashrate and the band of margin bars")
    ax.grid(alpha=0.25)
    ax.legend(handles=[h_act, h_ceil, h_floor, band, h_bot, h_med],
              fontsize=7.4, loc="upper left", framealpha=0.92)

    cut_2014 = M.GENESIS + (ANCHOR_FROM - 2009) * M.YEAR
    scope = M.BTC.t1 - 10 * M.YEAR
    mask = (~np.isnan(lo)) & (times >= scope) & \
        (times - STALE[1] * PERIOD >= cut_2014)
    bar_lo = (lo / act)[mask].min()
    bar_hi = (hi / act)[mask].max()
    ax.text(0.985, 0.035,
            f"band starts {xs[begin]:%Y-%m}, the first three-year anchor "
            f"after 2014\n"
            f"2014+ anchors, ages two weeks to three years:\n"
            f"bar runs {bar_lo:.2f} to {bar_hi:.2f} of the actual, the 5% line "
            f"is {S5:.3f}",
            transform=ax.transAxes, va="bottom", ha="right", fontsize=7.4,
            bbox=dict(boxstyle="round,pad=0.3", fc="white", ec="0.7",
                      alpha=0.92))
    figs.save(fig, "estimated_hashrate.png")


def main():
    table()
    margin_stats()
    latest()
    fig()


if __name__ == "__main__":
    main()
