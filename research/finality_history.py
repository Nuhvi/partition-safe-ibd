#!/usr/bin/env python3
"""The finality test over time, with and without the margin.

Phi is the bar divided by the honest work.  The bar is the bottom law times
the anchor distance raised to the age weight, so the margin raises the bar
when the actual is above the median and lowers it when the actual is below.
The distance uses the last completed period, so a node at the anchor can
measure it without reading the candidate's post-anchor headers.
For each sampled checkpoint the solid line is the rule with the margin; the
dotted line is the base bar without it.

The 5% line is 0.0526, the 10% line 0.1111.

Outputs figures/finality_history.png.
"""
import math

import model as M
import figs
from figs import BLUE, GREEN, INK, ORANGE, PURPLE, RED

NOW = M.BTC.t1
POINTS = ((2016, BLUE), (2018, ORANGE), (2020, GREEN),
          (2022, PURPLE), (2024, RED))
H5 = M.network_share_to_honest(0.05)
H10 = M.network_share_to_honest(0.10)


def anchor(year):
    i = min(range(len(M.BTC.rows)),
            key=lambda i: abs(M.BTC.x(M.BTC.t[i]) - (year - 2009)))
    return M.BTC.t[i]


def year_of(t):
    return 2009 + M.BTC.x(t)


def phi(t0, T, margin):
    """Bar / honest work from anchor t0 over T; margin on or off."""
    d = M.anchor_hashrate(t0) / M.law_median(t0)
    w = M.margin_weight(T) if margin else 0.0
    bar = max(M.MATURITY, d ** w * M.anchor_r0(t0) * M.law_bar(t0, T))
    h = M.anchor_work(t0, t0 + T)
    return bar / h if h > 0 else 9.9


def scan(margin):
    """Worst Phi, its anchor and T, and the number of sampled anchors."""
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


def fig():
    worst, wt0, wT, n = scan(True)
    base_min, bt0, bT, _ = scan(False)
    edge = worst / (1.0 + worst)
    edge_b = base_min / (1.0 + base_min)

    fig, ax = figs.plt.subplots(figsize=(12.5, 5.2))
    ax.fill_between([year_of(t) for t in M.BTC.t], H5, 1.0,
                    color=figs.SAFE, alpha=0.7, zorder=0,
                    label="5%-safe band")
    ax.axhline(H5, color=INK, lw=1.0, ls=":", label="5% network")
    ax.axhline(H10, color=INK, lw=1.0, ls="--", label="10% network")
    ax.axhline(1.0, color=INK, lw=1.0, ls="-", label="honest limit")

    for yr, c in POINTS:
        t0 = anchor(yr)
        Ts = [k * (NOW - t0) / 240 for k in range(1, 241)]
        xs = [year_of(t0 + T) for T in Ts]
        ax.plot(xs, [phi(t0, T, True) for T in Ts], color=c, lw=1.5, zorder=3,
                label=str(yr))
        ax.plot(xs, [phi(t0, T, False) for T in Ts], color=c, lw=0.7,
                ls=":", zorder=2)

    Ts = [k * (NOW - wt0) / 240 for k in range(1, 241)]
    xs = [year_of(wt0 + T) for T in Ts]
    ax.plot(xs, [phi(wt0, T, True) for T in Ts], color=INK, lw=2.0, zorder=4,
            label=f"worst anchor {year_of(wt0):.2f}")
    ax.plot(xs, [phi(wt0, T, False) for T in Ts], color=INK, lw=0.8, ls=":",
            zorder=2)
    ax.plot([year_of(wt0 + wT)], [worst], "o", color=INK, ms=5, zorder=6)

    ax.set_yscale("log")
    ax.set_ylim(0.03, 3)
    ax.set_yticks([0.03, H5, H10, 0.3, 1, 3])
    ax.set_yticklabels(["0.03", "0.0526", "0.1111", "0.3", "1", "3"])
    ax.set_xlim(2010, math.ceil(year_of(NOW)))
    ax.set_xlabel("year")
    ax.set_ylabel("Phi = bar / honest work")
    ax.set_title("the finality test over time: solid = with margin, "
                 "dotted = base bar (same anchor)")
    ax.legend(fontsize=7.5, loc="upper right", ncol=2)
    ax.grid(alpha=0.25)
    ax.text(0.01, 0.03,
            f"margin: min Phi = {worst:.4f} at {year_of(wt0):.2f} "
            f"({wT/86400:.0f} d), {100*edge:.2f}% network\n"
            f"base:   min Phi = {base_min:.4f} at {year_of(bt0):.2f} "
            f"({bT/86400:.0f} d), {100*edge_b:.2f}% network\n"
            f"5% line = 0.0526; 10% line = 0.1111; {n} sampled anchors",
            transform=ax.transAxes, va="bottom", fontsize=7.2,
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="0.7",
                      alpha=0.9))
    print(f"margin: min Phi {worst:.5f} at {year_of(wt0):.2f} "
          f"({wT/86400:.0f} d); max network {100*edge:.2f}%")
    print(f"base: min Phi {base_min:.5f} at {year_of(bt0):.2f} "
          f"({bT/86400:.0f} d); max network {100*edge_b:.2f}%")
    figs.save(fig, "finality_history.png")


def main():
    fig()


if __name__ == "__main__":
    main()
