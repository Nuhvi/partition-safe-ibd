# Partition-safe IBD

**Finalize a downloaded chain faster than you can prove that you are not partitioned.**

A node that bootstraps from scratch has no local history. It cannot prove that
it is not eclipsed. Peer diversity, trusted peers, and watchtowers take time and
interaction. This removes that wait for finality. The node ships a trusted
header spine to a checkpoint. It finalizes a block when the chain proves enough
work since the checkpoint. The network layer can then approach
non-interactivity, because the work check does not depend on the peer set.

## The rule

The rule has the same shape as the Rootstock IBD readiness rule. It needs one
work comparison and one depth.

1. Ship a trusted header spine to a checkpoint $t_0$. This is the trust source.
   The first anchor is $t_0$.
2. Read $T=t_{\text{now}}-t_{\text{anchor}}$ from the clock.
3. Estimate the work that the honest network should have done over $T$. This is
   the bar.
4. Require the candidate tip to carry at least the bar since the anchor.
5. Finalize the block at `max(mark, tip - 100)`. The 100 is
   `COINBASE_MATURITY`. The target is behind the tip that passes the bar, so a
   short reorg can reach the tip and not the finalized block. The `max` keeps
   the mark from moving backwards when the tip is less than 100 blocks past it.
6. Move the finality mark to the finalized block and make it the new anchor.
   Refuse a chain that does not contain the mark. Repeat.

At $T=0$ the power-law term is zero, but the bar has a floor of 100 anchor
blocks. That floor, not the 100-block depth, is what prevents a zero-work
finalization: the node waits for 100 blocks of anchor work before it can
finalize.

The Rootstock rule also checks that the tip is recent, within one hour of the
clock. That is a liveness check. It does not change the work argument.

## The bar

The bar combines the long-term trend with the current deviation. The two are
algebraically linked (see below), but the split is a useful way to see the
correction.

### The long-term trend

The trend is a power law fitted directly to the realised hashrate, over the
2014-2024 difficulty periods:

$$
H(d)=10^{-30.185}d^{8.859},
$$

in EH/s, where $d$ is days since genesis. The fit is ordinary least squares in
log-log space over 271 two-week periods; the residual spread is $0.21$ decades.
The bottom law is the same line divided by $4.05$, which sits about 16% below
the lowest realised hashrate in the window, the first 2014 period:

$$
H_{\text{bottom}}(d)=10^{-30.793}d^{8.859}.
$$

The spine gives the actual hashrate at the anchor, measured over the last
difficulty period that ended at or before it. Let

$$
r(\text{anchor})=\frac{H_{\text{bottom}}(\text{anchor})}
{H_{\text{actual}}(\text{anchor})}.
$$

At the first sync the anchor is $t_0$, so $r(t_0)=r_0$.

$\hat h(T)$ is the cumulative power-law work from the anchor, in target blocks
at the anchor's hashrate. $r(\text{anchor})\,\hat h(T)$ is the bottom-law work
since the anchor in those same units, so it can be compared with the
candidate's work directly.

### The current deviation

The hashrate law is a trend, not a precise level. On 2016+ checkpoints the
bottom law is $0.11/0.33/0.79$ of the actual (p5/median/p95), and the median
law is $0.43/1.34/3.20$. A fixed $r(\text{anchor})$ captures the level at the
anchor, but the level moves after it.

The node measures the distance from the actual to the median at the latest
trusted block, using the same last completed difficulty period:

$$
d(\text{anchor})=\frac{H_{\text{actual}}(\text{anchor})}
{H_{\text{median}}(\text{anchor})}.
$$

The node calls this block the anchor. The bar is the bottom-law work times the
deviation, with a weight that falls as the anchor ages:

$$
\boxed{\;\text{bar}(T)=d(\text{anchor})^{\omega(T)}\,r(\text{anchor})\,\hat h(T),
\qquad \omega(T)=e^{-(T/2.6\,\text{y})^2}\;}
$$

The distance uses the **median** law, not the bottom law. The median is the
center of the fit. The distance is one point at the anchor, not an average.

Because $H_{\text{bottom}}=H_{\text{median}}/4.05$, $d$ and $r$ are the same
observation: $d=1/(4.05\,r)$. The node needs one of them, not both; the
two-factor form is a convenient reparameterisation.

The distance ages. The slope of the log difference between the actual and the
median law against its own past is $1.01$ at a quarter of a year, $0.89$ at one
year, $0.59$ at two years, and $0.24$ at three. A distance held at full weight
after three years is an estimate that the data no longer support. So the weight
falls: $1$ at the anchor, $0.26$ at three years, and $0.02$ at five years. The
bar reverts to the bottom law. The node trusts the model when it can no longer
trust the observation.

The node cannot use the period that starts at the anchor: it is still open at
the anchor, and reading it would let the candidate set its own bar. It uses the
last completed period instead.

Relative to the base bar, the margin raises it when the actual is above the
median and lowers it when the actual is below. That is the correction.

![estimated hashrate](research/figures/estimated_hashrate.png)

The figure shows the actual hashrate, the two laws, and a band of bars. The
band spans anchor ages from two weeks to three years. The two dashed lines are
those ages; the fill is the true minimum and maximum over every age between,
because the bar is not monotone in age. Which edge is higher depends on where
the network sits. When the actual is below the median law, the stale bar is
the higher one, because the weight pulls it back toward the law. The band
starts in 2016-10, where the first three-year anchor after 2014 exists. Before
2014 the fit is a backward extrapolation and the law sits far above the
network, so those anchors are outside the rule.

The three-year line at a given date uses the anchor three years before that
date. Its value at 2024 therefore comes from the 2021 anchor (which was above
the median law), not from the 2024 actual (which is below it). That is why the
line can sit above the bottom law at 2024 and below it now; the weight is only
$0.26$, so it stays close to the bottom law in both cases.

## The cost of staleness

The table gives the cost of a stale anchor over the last ten years. The script
`margin_lookback.py` computes it. Every row uses the weight and skips anchors
before 2014.

| age of the latest trusted block | 5% false-positive moments | denial moments | min $\Phi$ | safe share | max $\Phi$ |
|---|---:|---:|---:|---:|---|
| 2 weeks | 0 | 0 | 0.247 | 19.8% | 0.247 |
| 1 month | 0 | 0 | 0.228 | 18.6% | 0.299 |
| 3 months | 0 | 0 | 0.189 | 15.9% | 0.376 |
| 6 months | 0 | 0 | 0.153 | 13.2% | 0.398 |
| 1 year | 0 | 0 | 0.119 | 10.6% | 0.403 |
| 2 years | 0 | 0 | 0.100 | 9.1% | 0.475 |
| 3 years | 0 | 0 | 0.119 | 10.6% | 0.546 |
| 4 years | 0 | 0 | 0.130 | 11.5% | 0.560 |
| 5 years | 0 | 2 | 0.127 | 11.3% | 0.577 |

* **5% false-positive moments**: moments where the bar rate is below $0.0526$ of
  the actual. A 5% fork would pass there.
* **denial moments**: moments where the bar rate is above the actual. The rule
  delays the honest chain there.
* **min / max $\Phi$**: the same two tests on the **cumulative** work from the
  anchor. This is the finality test. The moments are the per-period view.

Every row is clean except the five-year row, where the per-period bar rate
rises above the actual at two moments. No moment falls below $0.0526$ of the
actual at any age. The cumulative finality test stays below the honest limit
(max $\Phi=0.577$ at five years), so the liveness side survives only as a
per-period delay at five years. The weight removes the fork-side failure.

The cost of a stale anchor is a weaker bound, not a broken rule. The largest
network share kept out is 19.8% with a two-week anchor and about 9% at two
years, the worst age; the causal gate is 8.94%. It recovers to 11.3% at five
years as the weight fades. The bar settles onto the bottom law as the weight
fades. That is the base bar: the worst case over the sample, not a pointwise
floor, and it can sit above the actual in a low-hashrate regime.

![why the weight falls](research/figures/estimated_hashrate_decay.png)

The left panel draws the weight and the measured reversion that fixes its
shape. The right panel is the finality test: the bar divided by the honest
work, worst case at each anchor age. The grey band holds the distance at full
weight. Its low edge falls to $0.035$ at five years, under the 5% line. The
blue band uses the weight and stays inside the corridor at every age.

## The fork gate

The deployed bar includes the margin, and the margin cuts both ways: it raises
the bar when the actual hashrate is above the median and lowers it when the
actual is below. The gate is checked twice: with the margin (the deployed
rule) and on the base bar (the margin removed). The base has the lower global
minimum, but it is not a pointwise floor: the margin is lower at 66% of pairs.

Let

$$
\Phi(T)=\frac{\text{bar}(T)}{\text{honest work}(T)}.
$$

The honest chain finalizes if and only if $\Phi\le 1$ once the 100-block floor
is met. A fork with **network** share $s$ holds $s/(1-s)$ of the honest work,
so it finalizes if and only if

$$
\Phi\le \frac{s}{1-s}.
$$

The 5%-network line is $0.0526$; the 10%-network line is $0.1111$. The rule
keeps out a 5% attacker when

$$
0.0526<\Phi\le 1.
$$

![finality test over time](research/figures/finality_history.png)

The figure shows $\Phi$ from the sampled checkpoints: solid with the margin,
dotted on the base bar. The margin moves the bar between $0.24\times$ and
$2.83\times$ on the sampled anchors; it lowers the bar at 66% of the sampled
(anchor, horizon) pairs. For the 2022 and 2024 anchors the actual is below the
median, so the margin lowers the bar; for the 2018–20 anchors it raises it.

The all-checkpoint scan covers 291 sampled 2016+ checkpoints and uses the last
completed difficulty period at each anchor. With the margin the minimum is
$\Phi=0.0982$ at 2016.84, a 736-day-old anchor: 8.94% of the network is the
largest share kept out. On the base bar the minimum is $0.0863$ at 2018.60, so
7.94% is kept out. The base is the worst case *over the sample*, not a
pointwise floor: the margin is below the base at 66% of pairs. 5% is safe under
both, with a 79% margin against the deployed rule. 8.9% is safe and **9.0% is
not.** Under the median law the minimum is $0.349$.

The 5% result is in-sample. It is not an absolute “conservative” claim: the
sampled edge is 8.94%, and 5% is the policy target below it.

## The cost of the gate

A 5% share of the network has two costs per year:

* **energy cost** — 5% of the network's energy at 25 J/TH and \$0.05/kWh;
* **opportunity cost** — the block rewards it gives up when it does not mine
  the real chain.

![5% cost](research/figures/cost_5pct.png)

| year | energy cost | rewards foregone | profit foregone |
|---:|---:|---:|---:|
| 2016 | \$1M | \$26M | \$26M |
| 2017 | \$3M | \$125M | \$121M |
| 2018 | \$20M | \$249M | \$229M |
| 2019 | \$36M | \$240M | \$204M |
| 2020 | \$65M | \$229M | \$164M |
| 2021 | \$80M | \$778M | \$698M |
| 2022 | \$121M | \$456M | \$335M |
| 2023 | \$210M | \$473M | \$263M |
| 2024 | \$349M | \$682M | \$333M |
| 2025 | \$508M | \$837M | \$329M |
| **2016–25** | **\$1.40B** | **\$4.10B** | **\$2.70B** |

The figure adds energy cost and foregone profit. Their sum is the rewards
foregone. The estimate excludes capital cost. A 5% share is below the sampled
edge, 8.94%, so this spend cannot create the bar. A share of 8.94% costs
1.79× this table: \$2.50B of energy, \$7.33B of rewards and \$4.83B of profit
foregone over 2016–25. That is the gross spend. A successful attack earns the
fork rewards, so its net cost is the energy plus the risk of failure, not the
full reward line. The table gives the cost of a 5% share, not the cost of the
bar.

## Limits

* **The estimate is in-sample and not exact.** The fit uses the same history as
  the backtest. The bottom law is the base bar; it is not a pointwise lower
  bound, because the margin is below it when the actual is below the median.
  The median law already gives $\Phi\approx2.55$ at the 2024 observed endpoint.
* **The 5% base has room.** With the margin the sampled edge is 8.94% network;
  on the base bar it is 7.94%. 5% has a 79% margin against the deployed rule.
  8.9% is safe and 9.0% is not. The claim is “5% passes the sampled backtest,”
  not “5% is conservative.”
* **The margin uses trusted data only.** The node measures it over the last
  completed difficulty period at the latest trusted block and lets its weight
  fall with the age of that block. If that chain is a fork, the margin tracks
  the fork. The first check is still the base bar. The node does not use the
  period that starts at the anchor, because that would be circular.
* **The weight is fitted in-sample.** The 2.6-year constant comes from the same
  history. Out of sample the recent era does not show the failure that the
  weight fixes, so the gain is insurance, not a measured improvement. Every
  decay between one and six years gives a clean table; only holding the
  distance fails.
* **The margin applies to 2014 and later.** Before 2014 the fit is a backward
  extrapolation, orders of magnitude above the actual hashrate, so the bar
  becomes a multiple of the honest work. Over the full history the decayed bar
  rises above the honest work at some moments and falls below 5% of the actual
  at others. A pre-2014 checkpoint should stop and require a manual block.
* **The honest chain must stay available.** The rule is useful only while
  $\Phi\le1$ once the 100-block floor is met. The five-year row is in-sample and
  it rests on the fit, not on an observation. The 2024 observed 2.9-year
  endpoint is 0.63 under the bottom law and 2.55 under the median. At the
  latest data the bottom law is 6% above the actual, so the fallback is a
  liveness risk, not a conservative floor.
* **The clock and the checkpoint header.** The node must check that the
  candidate's header at $t_0$ matches the spine. It must treat its clock as a
  trust input, because a backward clock skew lowers the bar.
* **The finality mark and the fork gate.** Set the mark to
  $\max(\text{mark},\text{tip}-100)$ and refuse a chain that does not contain
  it, so it cannot move backwards when the difficulty rises. The last 100
  blocks can reorg and the rest cannot.
* **No consensus change.** The bar is a local rule. Nodes must share the same
  spine and $r_0$ to agree.

## Deployment

1. Ship a spine to $t_0$ (post-2014). This is the trust source.
2. Ship $r_0$ (or the checkpoint hashrate) with the spine.
3. Start from the last finalized mark; if there is none, use $t_0$. This is
   the anchor.
4. Read $T=t_{\text{now}}-t_{\text{anchor}}$ from the clock.
5. Measure $d=H_{\text{actual}}/H_{\text{median}}$ and
   $r(\text{anchor})=H_{\text{bottom}}(\text{anchor})/
   H_{\text{actual}}(\text{anchor})$ over the last completed difficulty period
   at the anchor.
6. Compute $\text{bar}(T)=d^{\omega(T)}\,r(\text{anchor})\,\hat h(T)$ target
   blocks at the anchor's hashrate, with $\omega(T)=e^{-(T/2.6\,\text{y})^2}$.
7. Check that the candidate's header at the anchor matches the trusted header.
   Compare its chainwork since the anchor, divided by $A_0\cdot\text{TARGET}$,
   with the bar.
8. If the work passes, set the finality mark to
   $\max(\text{mark},\text{tip}-100)$. Refuse a chain that does not contain the
   mark.
9. Check that the tip's time is within one hour of the clock. This is a
   liveness check.

## Reproduce

```sh
python3 -m venv .venv
.venv/bin/pip install matplotlib numpy
cd research
../.venv/bin/python run_all.py
```

`run_all.py` appends the newest header and price samples from mempool.space and
blockchain.info to `research/data/`, then rebuilds the figures. It keeps the
model constants fixed and refits nothing. Use `--offline` to rebuild from the
stored samples only.

| script | what it shows |
|---|---|
| `model.py` | spine, chainwork, power-law hashrate, estimated-work bar, $\Phi$ |
| `refresh.py` | appends the latest samples; no refit |
| `estimated_hashrate.py` | actual vs the two laws, and the band of margins |
| `estimated_hashrate_decay.py` | the weight, the measured reversion, and $\Phi$ at each anchor age |
| `margin_lookback.py` | the staleness table above |
| `finality_history.py` | $\Phi$ over history with and without the margin |
| `estimated_work_backtest.py` | the all-checkpoint scan |
| `cost_5pct.py` | the 5% cost figure |
| `run_all.py` | refreshes the data, then runs the scripts |
