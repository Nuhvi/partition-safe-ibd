# Partition-safe IBD

**A local finality rule for a node that cannot yet prove it is not partitioned.**

A Bitcoin node that has just started has no local history. It downloads headers
and blocks from its peers, but it cannot yet prove that those peers are the
honest network rather than a small group feeding it a private fork. Peer
diversity, trusted peers, and watchtowers all take time or manual setup.

This note describes a local rule that replaces that wait with arithmetic. The
node starts from a trusted chain of headers up to a checkpoint. It estimates how
much proof-of-work the honest network should have produced since that
checkpoint, and it finalizes the block 100 back from the tip once the chain
carries that much work. The check depends on the clock and the trusted
checkpoint, not on the set of peers the node happens to have.

"Final" here is local: it means this node will not accept a different chain that
omits the block. The rule is not a change to Bitcoin's consensus, and it does
not make the rest of the network treat the block as final.

**At a glance**

- **Problem:** a syncing node can validate what it sees, but it cannot prove it
  is not eclipsed.
- **Mechanism:** a trusted header checkpoint plus an estimate of the work the
  honest network should have done since then.
- **Result:** in the sampled 2016+ history, the weakest point keeps out 8.94% of
  hashpower; a 5% attacker is kept out everywhere in the sample.
- **Trade-off:** the rule is local. It needs a trusted checkpoint and a trusted
  clock, and it changes no consensus rules.

**Contents:** [The problem](#the-problem) · [The idea](#the-idea) ·
[Terms](#terms-and-notation) · [The rule](#the-rule) ·
[Where the bar comes from](#where-the-bar-comes-from) · [Evidence](#evidence) ·
[What an attack costs](#what-an-attack-costs) · [Limits](#limits) ·
[Deployment](#deployment) · [Reproduce](#reproduce)

## The problem

Bitcoin's chain is secured by work. A node that has been running for a while can
compare competing chains by their cumulative work, and it has enough history to
know which one the network built. A node that has just started has neither
advantage. It has headers, but not the assurance that the headers came from the
honest network.

An **eclipse attack** (or a network partition) isolates the node from honest
peers and feeds it a chain chosen by the attacker. The node can still validate
every block it receives; the problem is that it cannot see the chain it is not
being shown. It may be stuck on a fork with less total work, because it cannot
see the chain with more, or wait indefinitely for a chain that will never
arrive.

Bitcoin's finality is probabilistic: a block is never absolutely final, but the
chance that it is reorged falls as more work is built on top. This note uses
"final" in a narrower, local sense: the node will refuse a chain that does not
contain the block.

The usual defenses — peer diversity, trusted peers, and watchtowers — take time
or manual setup. The goal here is to decide finality from work and elapsed time
instead, so the network layer does not have to solve peer diversity first.

## The idea

The node needs three inputs:

1. a trusted header chain up to a checkpoint `t0`;
2. the actual hashrate at `t0` (or the ratio `r0` derived from it);
3. a clock.

It then repeats one loop:

1. Let the **anchor** be the latest block it already trusts. On first sync, the
   anchor is `t0`. Later it is the finality mark.
2. Read `T`, the time elapsed since the anchor.
3. Estimate the least work the honest network should have done in `T`. That is
   the **bar**.
4. Accept a candidate tip only if the chain from the anchor to the tip carries
   at least the bar.
5. If it does, move the finality mark (the highest block the node treats as
   final) to `max(mark, tip - 100)` and make that the new anchor.
6. Refuse any chain that does not contain the mark. Repeat.

The bar is a conservative estimate of honest work, not a prediction. If the
estimate is low enough, the honest chain clears it. An attacker with a share `s`
of the network's hashpower produces only `s/(1-s)` as much work as the honest
network per unit time, so a bar above that ratio keeps the attacker out.

The mark is placed 100 blocks back from the tip, or left where it is if the tip
is less than 100 blocks past it. So a reorg of up to 100 blocks can happen
without moving the mark. A deeper reorg would have to produce a chain that
contains the mark; the node refuses a chain that does not. The 100 is
`COINBASE_MATURITY`.

**What this is not**

- It is not a consensus change. It is a local rule.
- It is not trustless. It trades a trusted checkpoint and clock for speed.
- It is not a replacement for full validation. The node still validates blocks.
- It is not a fix for eclipse attacks on privacy or peer selection. It bounds
  what an eclipsed node will finalize.

## Terms and notation

These are the non-math terms used throughout. The symbols used in the rule and
the bar follow them.

### Terms

| term | meaning |
|---|---|
| **IBD** | Initial block download: the first sync from genesis (or a checkpoint) to the tip. |
| **Header** | The 80-byte summary of a block: parent hash, merkle root, time, difficulty, and nonce. |
| **Header chain** | Headers linked by hashes, without transactions. Enough to compute work and check proof-of-work. |
| **Spine** | The trusted header chain the node is given, up to a checkpoint. |
| **Checkpoint** | A block height, hash, and time that the node accepts as trusted. Here, the end of the spine, `t0`. |
| **Chainwork** | The total expected hashes needed to produce a chain. A chain with more work wins. |
| **Difficulty period** | 2,016 blocks, about two weeks. The work per block is fixed within a period. |
| **Hashrate** | Hashes per second. A "hashpower share" is a fraction of the network's total hashrate, not a fraction of nodes. |
| **Eclipse / partition** | An attack or failure that isolates a node from honest peers. |
| **Reorg** | Replacing one or more blocks at the tip with a different chain. |
| **Finality mark** | The highest block this node treats as final. It only moves forward. |
| **Anchor** | The block the rule measures from: the finality mark, or the checkpoint on first sync. |
| **Bar** | The minimum work a candidate chain must carry since the anchor. |
| **Margin** | The correction that scales the bar by how far the network is from its long-run trend. |
| **Target block** | A unit of work equal to mining one block at the anchor's hashrate. The bar is measured in these. |

### Notation

| symbol | meaning |
|---|---|
| `t0` | The trusted checkpoint: a block time and hash. |
| `T` | Time elapsed since the anchor. |
| `A0` | The actual hashrate at the anchor, in hashes per second. |
| `H_actual(x)` | Actual hashrate measured over the last completed difficulty period at `x`. |
| `H_median(x)` | Median power-law hashrate at `x`. |
| `H_bottom(x)` | Bottom power-law hashrate at `x`; equal to `H_median(x) / 4.05`. |
| `r(x)` | `H_bottom(x) / H_actual(x)`. |
| `r0` | `r(t0)`, shipped with the spine. |
| `d(x)` | `H_actual(x) / H_median(x)`, the margin distance. |
| `h_hat(T)` | Cumulative power-law work from the anchor over `T`, in target blocks; written $\hat h(T)$ in formulas. |
| `omega(T)` | Margin weight, `exp[-(T / 2.6 y)^2]`. |
| `bar(T)` | The required work since the anchor. |
| `Phi(T)` | `bar(T) / honest work(T)`. |
| `s` | An attacker's share of network hashrate. |

## The rule

The rule has the same shape as the Rootstock IBD readiness rule: one work
comparison and one depth. (Rootstock is a Bitcoin sidechain; the comparison is
structural, not a dependency.) The depth is 100 blocks; the work comparison is
the bar.

1. **Trust source.** Ship a trusted header chain (the **spine**) to a
   checkpoint `t0` (post-2014). This is the trust source.
2. **Anchor.** Set the anchor to the last finalized mark. If there is none, use
   `t0`.
3. **Elapsed time.** Read `T = now - anchor` from the clock.
4. **Bar.** Estimate the work the honest network should have done over `T`:

   $$
   \text{bar}(T)=\max\left(100,\;d(\text{anchor})^{\omega(T)}\,
   r(\text{anchor})\,\hat h(T)\right),
   \qquad
   \omega(T)=e^{-(T/2.6\,\text{y})^2}.
   $$

5. **Work check.** Require the candidate tip to carry at least the bar since
   the anchor.
6. **Finality mark.** If the check passes, set
   `mark = max(mark, tip - 100)`. Refuse a chain that does not contain the
   mark.
7. **Liveness check.** Require the tip's time to be within one hour of the
   clock.
8. **Repeat.** The new mark is the next anchor.

At `T = 0` the power-law term is zero, but the bar has a floor of 100 target
blocks. That floor is what prevents a zero-work finalization: the node waits
for 100 target blocks of work before it can finalize. The 100-block depth is a
separate guard, not the floor.

The Rootstock rule also checks that the tip is recent, within one hour of the
clock. That is a liveness check. It does not change the work argument.

The candidate's chainwork is divided by `A0 * TARGET`, where `TARGET` is 600
seconds, and the bar is built in the same units. One unit is the work of one
block at the anchor's hashrate. That keeps the comparison unit-free and lets
the bar be quoted in target blocks.

## Where the bar comes from

The bar combines a long-run trend for hashrate with a correction for where the
network sits relative to that trend. The correction is strong while the anchor
is fresh and fades as the anchor ages.

### The long-run trend

The trend is a power law fitted directly to the actual hashrate over the
2014-2024 difficulty periods:

$$
H(d)=10^{-30.185}d^{8.859},
$$

in EH/s, where `d` is days since genesis. The fit is ordinary least squares in
log-log space over 271 two-week periods; the residual spread is 0.21 decades.

The **bottom law** is the same line divided by 4.05, which sits about 16% below
the lowest actual hashrate in the window (the first 2014 period):

$$
H_{\text{bottom}}(d)=10^{-30.793}d^{8.859}.
$$

The bottom law is the conservative level: it is deliberately below the center
of the fit, so the bar is lower and the honest chain is less likely to be
delayed. The trade-off is that a small attacker has an easier target.

The spine gives the actual hashrate at the anchor, measured over the last
completed difficulty period that ended at or before it. Let

$$
r(\text{anchor})=\frac{H_{\text{bottom}}(\text{anchor})}
{H_{\text{actual}}(\text{anchor})}.
$$

At first sync the anchor is `t0`, so `r(t0) = r0`.

`h_hat(T)` is the cumulative power-law work from the anchor, in target blocks at
the anchor's hashrate. `r(anchor) * h_hat(T)` is the bottom-law work since the
anchor in those same units. That product is the **base bar**.

### The current deviation

The hashrate law is a trend, not a precise level. On 2016+ checkpoints the
bottom law is 0.11/0.33/0.79 of the actual (5th percentile / median / 95th
percentile of the ratio), and the median law is 0.43/1.34/3.20. A fixed
`r(anchor)` captures the level at the anchor, but the level moves after it.

The node measures the distance from the actual to the median at the latest
trusted block, using the same last completed difficulty period:

$$
d(\text{anchor})=\frac{H_{\text{actual}}(\text{anchor})}
{H_{\text{median}}(\text{anchor})}.
$$

The bar is the base bar times this deviation, with a weight that falls as the
anchor ages:

$$
\text{bar}(T)=d(\text{anchor})^{\omega(T)}\,r(\text{anchor})\,\hat h(T),
\qquad
\omega(T)=e^{-(T/2.6\,\text{y})^2}.
$$

The distance uses the **median** law, not the bottom law. The median is the
center of the fit. The distance is one point at the anchor, not an average.

Because `H_bottom = H_median / 4.05`, `d` and `r` are the same observation:
`d = 1 / (4.05 r)`. The node needs one of them, not both; the two-factor form is
a convenient reparameterization.

The distance ages. To measure how fast the gap mean-reverts, fit the log gap
today against the log gap at an earlier date. The slope is 1.01 at a quarter of
a year, 0.89 at one year, 0.59 at two years, and 0.24 at three. A distance held
at full weight after three years is an estimate that the data no longer
support. So the weight falls: 1 at the anchor, 0.26 at three years, and 0.02 at
five years.
The bar reverts to the bottom law. The node trusts the model when it can no
longer trust the observation.

The node cannot use the period that starts at the anchor: it is still open at
the anchor, and reading it would let the candidate set its own bar. It uses the
last completed period instead.

Relative to the base bar, the margin raises the bar when the actual is above
the median and lowers it when the actual is below. That is the correction.

![estimated hashrate](research/figures/estimated_hashrate.png)

The figure shows the actual hashrate, the two laws, and a band of bars. The
band spans anchor ages from two weeks to three years. The two dashed lines are
those ages, and the fill is the area between them. Which edge is higher depends
on where the network sits. When the actual is below the median law, the stale
bar is the higher one, because the weight pulls it back toward the law. The band
starts in 2011-12, where the first three-year anchor exists. The margin is only
defined for 2014+ anchors, so the early part of the band is context, not a rule
output; before 2014 the fit is a backward extrapolation.

One subtlety: the three-year line at 2024 uses the 2021 anchor, not the 2024
actual. The 2021 anchor was above the median law, so that line can sit above
the bottom law even though the 2024 actual is below it. The weight is only
0.26, so the line stays close to the bottom law.

## Evidence

### How staleness weakens the gate

The table shows how the gate changes with the age of the anchor, over the last
ten years. The script `margin_lookback.py` computes it. Every row uses the
weight and skips anchors before 2014.

| age of the anchor | moments a 5% fork passes | moments the honest chain is delayed | min `Phi` | largest attacker kept out | max `Phi` |
|---|---:|---:|---:|---:|---:|
| 2 weeks | 0 | 0 | 0.247 | 19.8% | 0.247 |
| 1 month | 0 | 0 | 0.228 | 18.6% | 0.299 |
| 3 months | 0 | 0 | 0.189 | 15.9% | 0.376 |
| 6 months | 0 | 0 | 0.153 | 13.2% | 0.398 |
| 1 year | 0 | 0 | 0.119 | 10.6% | 0.403 |
| 2 years | 0 | 0 | 0.100 | 9.1% | 0.475 |
| 3 years | 0 | 0 | 0.119 | 10.6% | 0.546 |
| 4 years | 0 | 0 | 0.130 | 11.5% | 0.560 |
| 5 years | 0 | 2 | 0.127 | 11.3% | 0.577 |

A **moment** is one sampled difficulty period in the ten-year window. "Moments
a 5% fork passes" counts moments where the per-period bar rate is below 0.0526
of the actual; a 5% fork would pass there. "Moments the honest chain is delayed"
counts moments where the per-period bar rate is above the actual. The `min` and
`max` columns apply the same two tests to the cumulative work from the anchor:
`min Phi` is the fork-side test, `max Phi` the liveness-side test. "Largest
attacker kept out" is `min Phi / (1 + min Phi)`.

Every row is clean on the fork side: no moment falls below 0.0526 of the actual
at any age. The five-year row has two moments where the per-period bar rises
above the actual, so the honest chain would wait there. The cumulative finality
test stays below the honest limit (`max Phi = 0.577` at five years), so the
liveness problem is a per-period delay, not a failure of the cumulative check.

Staleness weakens the bound; it does not break the rule. A fresh anchor keeps
out up to 19.8% of hashpower. The gate is weakest at two years, where it keeps
out about 9% (the causal gate is 8.94%). It recovers to 11.3% at five years as
the weight fades. As the weight fades, the bar settles onto the bottom law. The
base bar (the margin removed) is that bottom-law level. It is the worst case
over the sample, not a pointwise floor, and it can sit above the actual in a
low-hashrate regime.

![why the weight falls](research/figures/estimated_hashrate_decay.png)

The left panel draws the weight and the measured reversion that fixes its
shape. The right panel is the finality test: the bar divided by the honest
work, worst case at each anchor age. The gray band holds the distance at full
weight. Its low edge falls to 0.035 at five years, under the 5% line. The blue
band uses the weight and stays inside the corridor at every age.

### The fork gate

Let

$$
\Phi(T)=\frac{\text{bar}(T)}{\text{honest work}(T)}.
$$

The honest chain clears the bar if and only if `Phi <= 1` once the 100-block
floor is met. A fork with **network** share `s` holds `s/(1-s)` of the honest
work, so it clears the bar if and only if

$$
\Phi\le \frac{s}{1-s}.
$$

The 5% line is 0.0526; the 10% line is 0.1111. The rule keeps out a 5% attacker
when

$$
0.0526<\Phi\le 1.
$$

Below 0.0526, a 5% fork passes. Above 1, the honest chain is delayed. The gate
is the interval between the two.

The deployed bar includes the margin, and the margin cuts both ways: it raises
the bar when the actual hashrate is above the median and lowers it when the
actual is below. The gate is checked twice: with the margin (the deployed rule)
and on the base bar (the margin removed). The base has the lower global
minimum (0.0863 against 0.0982), so it is the weaker gate at its worst point,
but it is not a pointwise floor: the margin is lower at 66% of pairs.

![finality test over time](research/figures/finality_history.png)

The figure shows `Phi` from the sampled checkpoints: solid with the margin,
dotted on the base bar. The margin moves the bar between 0.24x and 2.83x of the
base bar on the sampled anchors; it lowers the bar for 66% of the sampled
(anchor, horizon) pairs. For the 2022 and 2024 anchors the actual is below the
median, so the margin lowers the bar; for the 2018-20 anchors it raises it.

The all-checkpoint scan covers 291 sampled 2016+ checkpoints and uses the last
completed difficulty period at each anchor. With the margin the minimum is
`Phi = 0.0982` at 2016.84, a 737-day-old anchor: 8.94% of the network is the
largest share kept out. On the base bar the minimum is 0.0863 at 2018.60, so
7.94% is kept out. 5% is safe under both, with a 79% margin against the
deployed rule. 8.9% is safe and **9.0% is not.** Under the median law (a
higher bar) the minimum is 0.349.

The 5% result is in-sample. It is not an absolute "conservative" claim: the
sampled edge is 8.94%, and 5% is the largest round share below it.

## What an attack costs

A 5% share of the network has two costs per year:

- **energy cost:** 5% of the network's energy at 25 J/TH and \$0.05/kWh;
- **opportunity cost:** the block rewards it gives up when it does not mine the
  real chain.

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
| **2016-25** | **\$1.40B** | **\$4.10B** | **\$2.70B** |

The figure adds energy cost and foregone profit. Their sum is the rewards
foregone. The estimate excludes capital cost. A 5% share is below the sampled
edge, 8.94%, so this spend cannot clear the bar. A share of 8.94% costs 1.79x
this table: \$2.50B of energy, \$7.33B of rewards, and \$4.83B of profit
foregone over 2016-25. That is the gross spend. A successful attack earns the
fork rewards, so its net cost is the energy plus the risk of failure, not the
full reward line. The table gives the cost of a 5% share, not the cost of the
bar.

## Limits

### The estimate

- **It is in-sample and not exact.** The fit uses the same history as the
  backtest. The bottom law is the base bar; it is not a pointwise lower bound,
  because the margin is below it when the actual is below the median. The
  median law already gives `Phi` about 2.56 at the 2024 observed endpoint.
- **The 5% target has room, but it is a policy choice.** With the margin the
  sampled edge is 8.94% network; on the base bar it is 7.94%. 5% has a 79%
  margin against the deployed rule. 8.9% is safe and 9.0% is not. The claim is
  "5% passes the sampled backtest," not "5% is conservative."
- **The weight is fitted in-sample.** The 2.6-year constant comes from the same
  history. Out of sample the recent era does not show the failure that the
  weight fixes, so the gain is insurance, not a measured improvement. Every
  decay between one and six years gives a clean table; only holding the
  distance fails.

### Scope and trust

- **The margin applies to 2014 and later.** Before 2014 the fit is a backward
  extrapolation, orders of magnitude above the actual hashrate, so the bar
  becomes a multiple of the honest work. Over the full history the decayed bar
  rises above the honest work at some moments and falls below 5% of the actual
  at others. A pre-2014 checkpoint should stop and require a manual decision.
- **The margin uses trusted data only.** The node measures it over the last
  completed difficulty period at the latest trusted block and lets its weight
  fall with the age of that block. If that chain is a fork, the margin tracks
  the fork. The first check is still the base bar. The node does not use the
  period that starts at the anchor, because that would be circular.
- **The checkpoint header and the clock are trust inputs.** The node must check
  that the candidate's header at `t0` matches the spine. It must treat its clock
  as trusted, because a backward clock skew lowers the bar and a forward skew
  raises it, delaying the honest chain.

### Liveness

- **The honest chain must stay available.** The rule is useful only while
  `Phi <= 1` once the 100-block floor is met. The five-year row is in-sample and
  rests on the fit, not on an observation. The 2024 observed 2.9-year endpoint
  is 0.63 under the bottom law and 2.56 under the median. At the latest data the
  bottom law is about 6% above the actual, so the fallback is a liveness risk,
  not a conservative floor.

### Implementation

- **The finality mark is monotone.** Set the mark to
  `max(mark, tip - 100)` and refuse a chain that does not contain it. The mark
  is a height, `tip - 100`, while the bar's floor is 100 target blocks of work.
  If difficulty rises, 100 target blocks of work can be fewer than 100 headers,
  so `tip - 100` can fall before the current mark. The `max` keeps the mark from
  moving backwards. At most the last 100 blocks can reorg; the rest cannot.
- **No consensus change.** The bar is a local rule. Nodes must share the same
  spine and `r0` to agree on the same finality decisions.

## Deployment

Inputs:

- a header spine to `t0` (post-2014);
- `r0` or the checkpoint hashrate;
- a clock;
- a place to persist the finality mark.

On first sync, and on every later check:

1. Set the anchor to the last finalized mark. If there is none, use `t0`.
2. Read `T = now - anchor`.
3. Measure `d = H_actual / H_median` and `r = H_bottom / H_actual` over the last
   completed difficulty period at the anchor.
4. Compute `bar(T) = d^omega(T) * r * h_hat(T)` in target blocks at the
   anchor's hashrate, with `omega(T) = exp[-(T/2.6 y)^2]`.
5. Check that the candidate chain contains the trusted header at the anchor.
   Compare its chainwork since the anchor, divided by `A0 * TARGET`, with the
   bar.
6. If the work passes, set `mark = max(mark, tip - 100)`. Refuse a chain that
   does not contain the mark.
7. Check that the tip's time is within one hour of the clock. This is a
   liveness check.
8. Persist the mark and repeat with the mark as the new anchor.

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
| `model.py` | spine, chainwork, power-law hashrate, estimated-work bar, `Phi` |
| `refresh.py` | appends the latest samples; no refit |
| `estimated_hashrate.py` | actual vs the two laws, and the band of margins |
| `estimated_hashrate_decay.py` | the weight, the measured reversion, and `Phi` at each anchor age |
| `margin_lookback.py` | the staleness table above |
| `finality_history.py` | `Phi` over history with and without the margin |
| `estimated_work_backtest.py` | the all-checkpoint scan |
| `cost_5pct.py` | the 5% cost figure |
| `run_all.py` | refreshes the data, then runs the scripts |
| `edge_cases.py` | invariant checks for the rule; run separately |
