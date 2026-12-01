#!/usr/bin/env python3
"""Actual hashrate against the power-law estimate, 2010 to the data cut.

The blue line is the bottom law times the actual/median distance one year
before each point:

    bar_1y(t) = bottom(t) * [ actual(t - 1 y) / median(t - 1 y) ]

The distance is one point at the anchor, not an average.  The shaded bands
mark the moments where the bar is below 5% of the actual (a 5% fork passes)
or above the actual (the honest chain is denied).  With the current data the
1-year margin has no such moments.  The code draws the bands again if the data
changes.

Outputs figures/estimated_hashrate.png.
"""
import datetime

import numpy as np

import model as M
import figs
from figs import BLUE, GREEN, INK, ORANGE, RED

SHIFT_1Y = 26                    # 2016-block periods in one year
S5 = M.network_share_to_honest(0.05)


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
                    M.estimated_hashrate(mid),
                    M.estimated_hashrate(mid, M.PRICE_A_MEDIAN,
                                         M.PRICE_N_MEDIAN)))
    return out


def margin_1y(p):
    """The 1-year margin bar, aligned with p[SHIFT_1Y:]."""
    d = [row[1] / row[3] for row in p]
    return [p[j][2] * d[j - SHIFT_1Y] for j in range(SHIFT_1Y, len(p))]


def table():
    ts = rows_since(2016)
    rb = [M.estimated_hashrate(t) / M.actual_hashrate(t) for t in ts]
    rm = [M.estimated_hashrate(t, M.PRICE_A_MEDIAN, M.PRICE_N_MEDIAN) /
          M.actual_hashrate(t) for t in ts]
    print("H_est/H_actual, 2016+  bottom %.2f/%.2f/%.2f  median %.2f/%.2f/%.2f"
          % (q(rb, .05), q(rb, .5), q(rb, .95),
             q(rm, .05), q(rm, .5), q(rm, .95)))


def margin_stats():
    p = periods()
    bar = margin_1y(p)
    scope = M.BTC.t1 - 10 * M.YEAR
    fp = fn = 0
    for j, b in zip(range(SHIFT_1Y, len(p)), bar):
        if p[j][0] < scope:
            continue
        fp += b < S5 * p[j][1]
        fn += b > p[j][1]
    print(f"1-year margin, last 10 years: {fp} moments below 5% of actual, "
          f"{fn} moments above actual")
    return fp, fn


def latest():
    """Print the newest spine sample; it can be a partial period."""
    t = M.BTC.t1
    a = M.actual_hashrate(t)
    b = M.estimated_hashrate(t)
    m = M.estimated_hashrate(t, M.PRICE_A_MEDIAN, M.PRICE_N_MEDIAN)
    part = " (partial period)" if M.BTC.rows[-1][0] % 2016 else ""
    day = datetime.datetime.fromtimestamp(t, datetime.UTC)
    print("latest %s%s: actual %.0f EH/s, bottom %.0f (%.2fx), "
          "median %.0f (%.2fx)"
          % (day.strftime("%Y-%m-%d"), part, a, b, b / a, m, m / a))
    p = periods()
    d = p[-1][1] / p[-1][3]
    print("latest 1-year margin: actual/median %.2f, "
          "bottom x margin %.0f EH/s" % (d, p[-1][2] * d))


def fig():
    p = periods()
    n = len(p)
    xs = [datetime.datetime.fromtimestamp(row[0], datetime.UTC) for row in p]
    act = np.array([row[1] for row in p])
    bot = np.array([row[2] for row in p])
    med = np.array([row[3] for row in p])
    bar = np.full(n, np.nan)
    bar[SHIFT_1Y:] = margin_1y(p)
    scope = M.BTC.t1 - 10 * M.YEAR
    bar[np.array([row[0] for row in p]) < scope] = np.nan

    fig, ax = figs.plt.subplots(figsize=(12.0, 5.6))
    cut = xs[-1].strftime("%Y-%m-%d")
    ax.plot(xs, act, color=INK, lw=1.6,
            label=f"actual hashrate (spine, to {cut})")
    ax.plot(xs, bot, color=GREEN, lw=1.1, ls="--",
            label="power law, bottom")
    ax.plot(xs, med, color=ORANGE, lw=1.0, ls="-.",
            label="power law, median")
    ax.plot(xs, bar, color=BLUE, lw=1.4,
            label="bottom x 1-year margin")

    fp = bar < S5 * act
    dn = bar > act
    ax.fill_between(xs, bar, S5 * act, where=fp, color=RED, alpha=0.28,
                    interpolate=True, label="5% fork passes")
    ax.fill_between(xs, act, bar, where=dn, color=ORANGE, alpha=0.28,
                    interpolate=True, label="honest chain denied")

    ax.set_yscale("log")
    ax.set_ylim(1e-13, 1e4)
    ax.set_yticks([1e-12, 1e-9, 1e-6, 1e-3, 1, 1e3])
    ax.set_yticklabels(["0.000000000001", "0.000000001", "0.000001",
                        "0.001", "1", "1,000"])
    ax.set_xlabel("date")
    ax.set_ylabel("hashrate (EH/s, log)")
    ax.set_title("actual hashrate, power laws, and the bottom law with a "
                 "1-year margin")
    ax.legend(fontsize=7.2, loc="lower right", ncol=2)
    ax.grid(alpha=0.25)
    ax.text(0.01, 0.03,
            f"1-year margin, last 10 years: {int(fp.sum())} moments below "
            f"5% of actual, {int(dn.sum())} above actual",
            transform=ax.transAxes, va="bottom", fontsize=7.2,
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="0.7",
                      alpha=0.9))
    figs.save(fig, "estimated_hashrate.png")


def main():
    table()
    margin_stats()
    latest()
    fig()


if __name__ == "__main__":
    main()
