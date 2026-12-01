#!/usr/bin/env python3
"""Staleness tolerance for the median-distance margin.

For every moment in the last 10 years, take the latest trusted block X
earlier and set

    bar(t) = bottom(t) * [ actual(t-X) / median(t-X) ]

The distance is one point at the anchor, not an average.  The table reports:
  * min bar/actual: the worst moment for a 5% fork (below 0.0526 it passes);
  * max bar/actual: the worst moment for liveness (above 1 the bar exceeds
    the actual);
  * min/max Phi: the same two tests on the cumulative work from the anchor.

The console output gives the staleness table in ../README.md.
"""
import model as M

GENESIS = M.GENESIS
S5 = M.network_share_to_honest(0.05)
LOOKBACK_YEAR = 10.0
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
        bot.append(M.estimated_hashrate(t[-1]))
        med.append(M.estimated_hashrate(t[-1], M.PRICE_A_MEDIAN,
                                       M.PRICE_N_MEDIAN))
    return t, act, bot, med, dt


def main():
    t, act, bot, med, dt = series()
    n = len(t)
    d = [act[k] / med[k] for k in range(n)]
    t_start = M.BTC.t1 - LOOKBACK_YEAR * M.YEAR

    print(f"moments in the last {LOOKBACK_YEAR:.0f} years; "
          "anchor = the latest trusted block")
    print(f"{'lookback':>9} {'minBar':>7} {'FPmom':>6} {'maxBar':>7} "
          f"{'FNmom':>6} {'minPhi':>7} {'safe%':>6} {'maxPhi':>7}")
    for label, shift in SPECS:
        rb_min, rb_max = 9.9, 0.0
        fp = fn = 0
        ph_min, ph_max = 9.9, 0.0
        for j in range(n):
            if t[j] < t_start or j < shift:
                continue
            i = j - shift
            bar = bot[j] * d[i]
            r = bar / act[j]
            rb_min = min(rb_min, r)
            rb_max = max(rb_max, r)
            fp += r <= S5
            fn += r >= 1.0
            num = sum(bot[k] * d[i] * dt[k] for k in range(i, j))
            den = sum(act[k] * dt[k] for k in range(i, j))
            phi = num / den if den > 0 else 9.9
            ph_min = min(ph_min, phi)
            ph_max = max(ph_max, phi)
        print(f"{label:>9} {rb_min:7.3f} {fp:6d} {rb_max:7.3f} {fn:6d} "
              f"{ph_min:7.3f} {100*ph_min/(1+ph_min):6.1f} {ph_max:7.3f}")


if __name__ == "__main__":
    main()
