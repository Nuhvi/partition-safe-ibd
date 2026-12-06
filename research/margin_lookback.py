#!/usr/bin/env python3
"""Staleness table for the decayed median-distance margin.

For every moment in the last 10 years, take the latest trusted block X
earlier and set

    bar(t) = bottom(t) * [ actual(t-X) / median(t-X) ] ** w(t-X)

    w(age) = exp[ -(age / 2.6 years)^2 ]

The distance is one point at the anchor, not an average, and its weight falls
with the age of that point.  The table is evaluated at the moment, so the
anchor period's hashrate is already known; the live rule at the anchor uses
the last completed period before it (`model.anchor_hashrate`).  The table
reports:
  * min bar/actual: the worst moment for a 5% fork (below 0.0526 it passes);
  * max bar/actual: the worst moment for liveness (above 1 the bar exceeds
    the actual);
  * min/max Phi: the same two tests on the cumulative work from the anchor.

Anchors before 2014 are skipped: the fit is a backward extrapolation there.
The console output gives the staleness table in ../README.md.
"""
import model as M

S5 = M.network_share_to_honest(0.05)
LOOKBACK_YEAR = 10.0
ANCHOR_FROM = 2014.0
SPECS = (("2 weeks", 1), ("1 month", 2), ("3 months", 6), ("6 months", 12),
         ("1 year", 26), ("2 years", 52), ("3 years", 78), ("4 years", 104),
         ("5 years", 130))


def year_of(t):
    return 2009 + M.BTC.x(t)


def series():
    n = len(M.BTC.rows) - 1
    t, act, bot, med, dt = [], [], [], [], []
    for j in range(n):
        t0, t1 = M.BTC.t[j], M.BTC.t[j + 1]
        dt.append(t1 - t0)
        t.append((t0 + t1) / 2.0)
        nb = M.BTC.h[j + 1] - M.BTC.h[j]
        act.append(nb * M.BTC.d[j] * M.WORK / (t1 - t0) / 1e18)
        bot.append(M.law_bottom(t[-1]))
        med.append(M.law_median(t[-1]))
    return t, act, bot, med, dt


def main():
    t, act, bot, med, dt = series()
    n = len(t)
    d = [act[k] / med[k] for k in range(n)]
    t_moment = M.BTC.t1 - LOOKBACK_YEAR * M.YEAR
    t_anchor = M.GENESIS + (ANCHOR_FROM - 2009) * M.YEAR

    print(f"moments in the last {LOOKBACK_YEAR:.0f} years; "
          f"anchors from {ANCHOR_FROM:.0f}; weight exp[-(age/{M.MARGIN_TAU:.1f} y)^2]")
    print(f"{'lookback':>9} {'minBar':>7} {'FPmom':>6} {'maxBar':>7} "
          f"{'FNmom':>6} {'minPhi':>7} {'safe%':>6} {'maxPhi':>7}")
    for label, shift in SPECS:
        rb_min, rb_max = 9.9, 0.0
        fp = fn = 0
        ph_min, ph_max = 9.9, 0.0
        for j in range(n):
            if t[j] < t_moment or j < shift:
                continue
            i = j - shift
            if t[i] < t_anchor:
                continue
            w = M.margin_weight(t[j] - t[i])
            bar = bot[j] * d[i] ** w
            r = bar / act[j]
            rb_min = min(rb_min, r)
            rb_max = max(rb_max, r)
            fp += r <= S5
            fn += r >= 1.0
            num = sum(bot[k] * d[i] ** w * dt[k] for k in range(i, j))
            den = sum(act[k] * dt[k] for k in range(i, j))
            phi = num / den if den > 0 else 9.9
            ph_min = min(ph_min, phi)
            ph_max = max(ph_max, phi)
        print(f"{label:>9} {rb_min:7.3f} {fp:6d} {rb_max:7.3f} {fn:6d} "
              f"{ph_min:7.3f} {100*ph_min/(1+ph_min):6.1f} {ph_max:7.3f}")


if __name__ == "__main__":
    main()
