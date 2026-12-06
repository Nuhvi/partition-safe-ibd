#!/usr/bin/env python3
"""Regression checks for the finality rule.

These are properties the written rule relies on, including the edge cases that
the figures do not show.  They are not part of run_all.py.  Run from research/:

    .venv/bin/python edge_cases.py
"""
import bisect

import model as M

NOW = M.BTC.t1


def year(t):
    return 2009 + M.BTC.x(t)


def period_hashrate(j):
    dt = M.BTC.t[j + 1] - M.BTC.t[j]
    dh = M.BTC.h[j + 1] - M.BTC.h[j]
    return dh * M.BTC.d[j] * M.WORK / dt / 1e18


def phi(t0, T, margin):
    d = M.anchor_hashrate(t0) / M.law_median(t0)
    w = M.margin_weight(T) if margin else 0.0
    bar = max(M.MATURITY, d ** w * M.anchor_r0(t0) * M.law_bar(t0, T))
    h = M.anchor_work(t0, t0 + T)
    return bar / h if h > 0 else 9.9


def check(name, ok, detail):
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    return ok


def main():
    ok = True
    print("1. anchor hashrate is the last completed period")
    j = 400
    t0 = M.BTC.t[j]
    h_prev = period_hashrate(j - 1)
    h_cur = period_hashrate(j)
    ok &= check("boundary anchor", abs(M.anchor_hashrate(t0) - h_prev) < 1e-9,
                f"{year(t0):.2f}: anchor {M.anchor_hashrate(t0):.2f} = "
                f"previous period {h_prev:.2f} (current {h_cur:.2f})")
    mid = (M.BTC.t[j] + M.BTC.t[j + 1]) / 2
    ok &= check("mid-period anchor", abs(M.anchor_hashrate(mid) - h_prev) < 1e-9,
                f"{year(mid):.2f}: anchor {M.anchor_hashrate(mid):.2f} = "
                f"previous period {h_prev:.2f}")

    print("2. d and r are one observation")
    for t in (M.BTC.t[300], t0, M.BTC.t[-2]):
        a = M.anchor_hashrate(t)
        d = a / M.law_median(t)
        r = M.law_bottom(t) / a
        ok &= check("d*r", abs(d * r - 1 / 4.05) < 1e-9,
                    f"{year(t):.2f}: {d:.6f} * {r:.6f} = {d * r:.9f}")

    print("3. T=0 floor")
    ok &= check("law term is zero", M.law_bar(t0, 0) == 0.0,
                f"law_bar={M.law_bar(t0, 0):.3f}")
    ok &= check("bar floor is 100", M.est_work_bar(t0, 0) == M.MATURITY,
                f"est_work_bar={M.est_work_bar(t0, 0):.3f}")

    print("4. bar and work use the same normaliser")
    for T in (M.YEAR, 2 * M.YEAR):
        want = M.est_work_bar(t0, T) / M.anchor_work(t0, t0 + T)
        ok &= check("phi_est", abs(M.phi_est(t0, T) - want) < 1e-9,
                    f"T={T / M.YEAR:.0f}y: {M.phi_est(t0, T):.6f}")

    print("5. the margin is below the base when d < 1")
    for t in (M.BTC.t[400], M.BTC.t[430], M.BTC.t[300]):
        a = M.anchor_hashrate(t)
        d = a / M.law_median(t)
        T = M.YEAR
        base = M.est_work_bar(t, T)
        marg = max(M.MATURITY, d ** M.margin_weight(T)
                   * M.anchor_r0(t) * M.law_bar(t, T))
        ok &= check("margin vs base", (marg < base) == (d < 1),
                    f"{year(t):.2f}: d={d:.3f} margin/base={marg / base:.3f}")

    print("6. the two edges are not a bound (bar is non-monotone in age)")
    import estimated_hashrate as E
    p = E.periods()
    d = [row[1] / row[3] for row in p]
    viol = tot = 0
    worst = (0.0, None)
    for j in range(78, len(p)):
        if year(p[j][0]) < 2014:
            continue
        e1 = p[j][2] * d[j - 1] ** M.margin_weight(p[j][0] - p[j - 1][0])
        e78 = p[j][2] * d[j - 78] ** M.margin_weight(p[j][0] - p[j - 78][0])
        lo, hi = min(e1, e78), max(e1, e78)
        for s in range(1, 79):
            if year(p[j - s][0]) < 2014:
                continue
            w = M.margin_weight(p[j][0] - p[j - s][0])
            v = p[j][2] * d[j - s] ** w
            tot += 1
            if v < lo - 1e-12 or v > hi + 1e-12:
                viol += 1
                over = max(v / hi, lo / v if v > 0 else 0.0)
                if over > worst[0]:
                    worst = (over, (j, s, v, e1, e78))
    over, ex = worst
    j, s, v, e1, e78 = ex
    ok &= check("edges are not a bound", viol > 0,
                f"{viol}/{tot} intermediate ages outside the edges; worst "
                f"{over:.2f}x at {year(p[j][0]):.2f} age {s}")

    print("7. a difficulty rise can move the mark before the anchor")
    step = max((M.BTC.d[i + 1] / M.BTC.d[i], i) for i in range(len(M.BTC.d) - 1)
               if year(M.BTC.t[i]) >= 2016)
    ratio, i = step
    n = 1 + (100 - 1) / ratio
    ok &= check("100-block floor is work, not headers", n < 100,
                f"step {ratio:.3f}x: earliest tip {n:.1f} blocks, "
                f"tip-100 = anchor-{100 - n:.1f} blocks")
    guard = max(0, n - 100)
    ok &= check("max(mark, tip-100) guard", guard == 0,
                f"guarded mark moves back by {-guard:.1f} blocks, not "
                f"{100 - n:.1f}")

    print("8. fresh anchors wait for the 100-block floor")
    worst = (-1.0, None, None)
    for r in M.BTC.rows:
        t0 = r[1]
        if year(t0) < 2016 or t0 >= NOW - 86400:
            continue
        for k in range(1, 80):
            T = (NOW - t0) * k / 80
            q = phi(t0, T, True)
            if q > worst[0]:
                worst = (q, t0, T)
    q, t0, T = worst
    ok &= check("max Phi > 1", q > 1.0,
                f"max {q:.2f} at {year(t0):.2f}, T={T / 3600:.2f} h "
                f"(100 blocks = {100 * 600 / 3600:.2f} h)")

    print("\nall checks passed" if ok else "\nsome checks failed")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
