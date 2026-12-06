# research/ — model and figures

The write-up is in [`../README.md`](../README.md). This directory contains only
the model and the scripts that produce the figures it uses.

## Files

| file | output | what it shows |
|---|---|---|
| `model.py` | — | spine, chainwork, power-law hashrate, causal anchor hashrate, estimated-work bar, $\Phi$ |
| `refresh.py` | updates `data/` | appends the latest header and price samples; no refit |
| `estimated_hashrate.py` | `estimated_hashrate.png` | actual vs the two laws, plus the band of margins from two weeks to three years |
| `estimated_hashrate_decay.py` | `estimated_hashrate_decay.png` | the margin weight, the measured reversion, and $\Phi$ at each anchor age |
| `margin_lookback.py` | table only | staleness table for the decayed median-distance margin |
| `finality_history.py` | `finality_history.png` | $\Phi$ over history, with and without the anchor margin |
| `estimated_work_backtest.py` | — | all-checkpoint scan: min $\Phi$, network edge, median |
| `cost_5pct.py` | `cost_5pct.png` | 5% attacker: energy cost + foregone profit |
| `run_all.py` | — | refreshes the data, then runs the scripts |

`data/BTC.json` is the sampled header spine (one row per 2016-block period);
`data/btc_price_raw.json` is the price history. `figs.py` holds the shared
matplotlib style.

## Model

`Chain` stores the spine, the difficulty step function, and prefix chainwork.
`work(a,b)` is realized chainwork in hashes. The estimated-work bar uses a
power law fitted to the hashrate over 2014-2024 (median) and the same line
divided by 4.05 (bottom); it is

$$
\text{bar}(T)=r_0\,\hat h(T),
\qquad
r_0=\frac{H_{\text{bottom}}(t_0)}{H_{\text{actual}}(t_0)}.
$$

$H_{\text{actual}}(t_0)$ is measured over the last completed difficulty period
at $t_0$, so a node at the anchor can know it without reading the candidate's
post-anchor headers. The bar and the candidate's work are both in target
blocks at that hashrate.

The **margin** scales the bottom law by the distance from the actual hashrate
to the median law at the latest trusted block, using the same last completed
period. The weight on that distance falls with the age of the block:

$$
d=\frac{H_{\text{actual}}}{H_{\text{median}}},
\qquad
\omega(T)=e^{-(T/2.6\,\text{y})^2},
\qquad
\text{bar}(T)=d^{\omega(T)}r_0\,\hat h(T).
$$

Because $H_{\text{bottom}}=H_{\text{median}}/4.05$, $d\,r=1/4.05$: the two
factors are one observation, not two independent signals.

The distance is one point at the anchor, not an average. The gap between the
actual and the median law mean-reverts, so a distance held at full weight is an
estimate that the data no longer support. The weight is `model.margin_weight`.
`margin_lookback.py` prints the staleness table in `../README.md`, and
`estimated_hashrate_decay.py` draws the weight against the reversion that fixes
its shape.

`phi_est(t0,T)` is `bar / honest_work`, with both terms in target blocks at the
anchor hashrate: at most 1 for the honest chain, above `s/(1-s)` to keep an
`s`-fork out.

## Reproduce

```sh
../.venv/bin/python run_all.py
```

`run_all.py` calls `refresh.py` first. That appends the newest headers from
mempool.space and the newest prices from blockchain.info, then rebuilds the
figures. The model constants stay fixed; nothing is refitted. Use
`--offline` to rebuild the figures from the stored data only.

`refresh.py` stores one row per finished difficulty period, plus one
provisional tip row. Each later run replaces that tip row. A partial period
with fewer than 100 blocks is not stored, because the hashrate sample would be
too noisy.
