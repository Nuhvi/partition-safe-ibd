#!/usr/bin/env python3
"""All-checkpoint scan: worst Phi with the margin and on the base bar.

The margin is the anchor distance raised to the age weight.  It raises the
bar when the actual is above the median and lowers it when the actual is
below, so the scan reports both: the deployed rule and the base bar.  The
anchor distance and the work normaliser both use the last completed period,
so the scan is causal.
"""
import model as M

NOW = M.BTC.t1


def year_of(t):
    return 2009 + M.BTC.x(t)


def phi(t0, T, margin):
    d = M.anchor_hashrate(t0) / M.law_median(t0)
    w = M.margin_weight(T) if margin else 0.0
    bar = max(M.MATURITY, d ** w * M.anchor_r0(t0) * M.law_bar(t0, T))
    h = M.anchor_work(t0, t0 + T)
    return bar / h if h > 0 else 9.9


def phi_median(t0, T):
    bar = max(M.MATURITY, M.anchor_r0_median(t0) * M.law_bar(t0, T))
    h = M.anchor_work(t0, t0 + T)
    return bar / h if h > 0 else 9.9


def scan(margin):
    best = (float("inf"), None, None)
    n = 0
    for r in M.BTC.rows:
        t0 = r[1]
        if year_of(t0) < 2016 or t0 >= NOW - 86400:
            continue
        n += 1
        for k in range(1, 80):
            T = (NOW - t0) * k / 80
            p = phi(t0, T, margin)
            if p < best[0]:
                best = (p, t0, T)
    return best + (n,)


def main():
    for name, margin in (("margin", True), ("base", False)):
        p, t0, T, n = scan(margin)
        smax = p / (1.0 + p)
        print(f"{name}: min Phi {p:.5f} at {year_of(t0):.3f}, "
              f"T={T/86400:.1f} d")
        print(f"  max network share = {100*smax:.3f}%")
        if margin:
            print(f"sampled 2016+ checkpoints: {n}")
            print(f"5% network line = {100*M.network_share_to_honest(0.05):.3f}%"
                  f" of honest")
            print(f"10% network line = "
                  f"{100*M.network_share_to_honest(0.10):.3f}% of honest")

    best = (float("inf"), None, None)
    for r in M.BTC.rows:
        t0 = r[1]
        if year_of(t0) < 2016 or t0 >= NOW - 86400:
            continue
        for k in range(1, 80):
            T = (NOW - t0) * k / 80
            p = phi_median(t0, T)
            if p < best[0]:
                best = (p, t0, T)
    print(f"median law: min Phi {best[0]:.5f} at {year_of(best[1]):.3f}, "
          f"T={best[2]/86400:.1f} d")


if __name__ == "__main__":
    main()
