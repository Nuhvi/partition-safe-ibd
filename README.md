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
5. Finalize the block at `tip - 100`. The 100 is `COINBASE_MATURITY`. The
   finalized block is 100 blocks behind the tip that passes the bar, so a short
   reorg can reach the tip and not the finalized block.
6. Move the finality mark to the finalized block and make it the new anchor.
   Refuse a chain that does not contain the mark. Repeat.

At $T=0$ the bar is zero. The 100-block depth is what prevents a zero-work
finalization. The mark is monotone. A chain that does not contain the mark is
refused, so the last 100 blocks can reorg and the rest cannot. The mark moves
only when the target is above it.

The Rootstock rule also checks that the tip is recent, within one hour of the
clock. That is a liveness check. It does not change the work argument.

## The bar

The bar has two factors: the long-term trend and the current deviation.

### The long-term trend

The trend comes from a published Bitcoin price power law. The law gives a price
for each day since genesis. The historical price-to-hashrate relation (`dbtc`)
converts price to difficulty, and difficulty to hashrate:

$$
P(d)=10^{-17.432}d^{5.834},
\qquad
D=D_0\left(\frac{P}{P_0}\right)^{1/b},
\qquad b=0.673473.
$$

$d$ is days since genesis, $P$ is USD/BTC, and $D_0,P_0,b$ are the fixed
constants. The bottom law is the conservative level.

The spine gives the actual hashrate at the anchor. Let

$$
r(\text{anchor})=\frac{H_{\text{est}}(\text{anchor})}
{H_{\text{actual}}(\text{anchor})}.
$$

At the first sync the anchor is $t_0$, so $r(t_0)=r_0$.

$\hat h(T)$ is the cumulative price-law work from the anchor, in checkpoint
blocks. $r(\text{anchor})\,\hat h(T)$ is the absolute bottom-law work since the
anchor.

### The current deviation

The price law is a trend, not a precise level. On 2016+ checkpoints the bottom
law is $0.08/0.23/0.50$ of the actual (p5/median/p95), and the median law is
$0.21/0.63/1.33$. A fixed $r(\text{anchor})$ captures the level at the anchor, but the
level moves after it.

The node measures the distance from the actual to the median at the latest
trusted block:

$$
d(\text{anchor})=\frac{H_{\text{actual}}(\text{anchor})}
{H_{\text{median}}(\text{anchor})}.
$$

The node calls this block the anchor. The bar is the bottom-law work times the
deviation, with a weight that falls as the anchor ages:

$$
\boxed{\;\text{bar}(T)=d(\text{anchor})^{\omega(T)}\,r(\text{anchor})\,\hat h(T),
\qquad \omega(T)=e^{-(T/2.3\,\text{y})^2}\;}
$$

The distance uses the **median** law, not the bottom law. The median is the
center of the price law. The distance is one point at the anchor, not an
average.

The distance ages. The slope of the log difference between the actual and the
median law against its own past is $0.99$ at a quarter of a year, $0.83$ at one
year, $0.45$ at two years, and $0.10$ at three. A distance held at full weight
after three years is an estimate that the data no longer support. So the weight
falls: $1$ at the anchor, $0.18$ at three years, and $0.01$ at five years. The
bar reverts to the bottom law. The node trusts the model when it can no longer
trust the observation.

The node has no data after the anchor, and post-anchor data would let the
candidate set its own bar.

The bar is the bottom law raised when the actual is above the median, and
lowered when it is below. That is the correction.

![estimated hashrate](research/figures/estimated_hashrate.png)

The figure shows the actual hashrate, the two laws, and a band of bars. The
band spans anchor ages from two weeks to three years. The two dashed edges are
those ages, and the fill is every age between. Which edge is higher depends on
where the network sits. When the actual is below the median law, the stale bar
is the higher one, because the weight pulls it back toward the law. The band
starts in 2011-12, where the first three-year anchor exists. Before 2014 the
price law is not a lower bound, so those anchors are outside the rule.

## How stale can the node be?

The table gives the staleness tolerance for the last ten years. The script
`margin_lookback.py` computes it. Every row uses the weight and skips anchors
before 2014.

| age of the latest trusted block | 5% false-positive moments | denial moments | min $\Phi$ | safe share | max $\Phi$ |
|---|---:|---:|---:|---:|---|
| 2 weeks | 0 | 0 | 0.361 | 26.5% | 0.376 |
| 1 month | 0 | 0 | 0.334 | 25.1% | 0.446 |
| 3 months | 0 | 0 | 0.275 | 21.6% | 0.555 |
| 6 months | 0 | 0 | 0.218 | 17.9% | 0.574 |
| 1 year | 0 | 0 | 0.155 | 13.4% | 0.539 |
| 2 years | 0 | 0 | 0.105 | 9.5% | 0.482 |
| 3 years | 0 | 0 | 0.102 | 9.2% | 0.429 |
| 4 years | 0 | 0 | 0.099 | 9.0% | 0.390 |
| 5 years | 0 | 0 | 0.095 | 8.7% | 0.379 |

* **5% false-positive moments**: moments where the bar rate is below $0.0526$ of
  the actual. A 5% fork would pass there.
* **denial moments**: moments where the bar rate is above the actual. The rule
  delays the honest chain there.
* **min / max $\Phi$**: the same two tests on the **cumulative** work from the
  anchor. This is the finality test. The moments are the per-period view.

Every row is clean. In the last ten years no moment falls below $0.0526$ of the
actual, and no moment rises above the actual. The weight removes both failure
modes. Without it, the four- and five-year rows held a distance measured in
2011–2013, where the actual was far below the median law. The bar then sat above
the honest work at some moments, and under a 5% fork at others.

The cost of a stale anchor is a weaker bound, not a broken rule. The worst
network share that the bar keeps out falls from 26.5% at two weeks to 8.7% at
five years. The bar settles onto the bottom law, and the bottom law is the
conservative level.

![why the weight falls](research/figures/estimated_hashrate_decay.png)

The left panel draws the weight and the measured reversion that fixes its
shape. The right panel is the finality test: the bar divided by the honest
work, worst case at each anchor age. The grey band holds the distance at full
weight. Its spread grows with age, it crosses above $1$ at four years, and it
falls under the 5% line at five. The blue band uses the weight and stays inside
the corridor at every age.

**Tolerate up to two years silently. Ask for an update at two to three years.
Require a manual checkpoint beyond three years.** One year is the default in
the table.

Beyond three years the weight is below $0.2$, and the bar is nearly the bottom
law. The margin is no longer doing work; the price law is. That is why the
deployment asks for a checkpoint at that age.

## The 5% check

This section uses the base bar, without the margin. It is the conservative
case, and it is the limit of the band: at a five-year anchor the weight is
near zero, so the bar is the base bar.

Let

$$
\Phi(T)=\frac{\text{bar}(T)}{\text{honest work}(T)}.
$$

The honest chain finalizes if and only if $\Phi\le 1$. A fork with **network**
share $s$ holds $s/(1-s)$ of the honest work, so it finalizes if and only if

$$
\Phi\le \frac{s}{1-s}.
$$

The 5%-network line is $0.0526$; the 10%-network line is $0.1111$. The rule
keeps out a 5% attacker when

$$
0.0526<\Phi\le 1.
$$

The figure shows the base rule over the 2016–2024 checkpoints. It uses the worst
sampled anchor and the median-law version.

![estimated-work history](research/figures/estimated_work_history.png)

The all-checkpoint scan covers 290 sampled 2016+ checkpoints. Under the bottom
law the minimum is $\Phi=0.0546$ at 2018.53. The maximum safe **network** share
is 5.18%. 5% is safe with a 3.5% margin, and **6% is not safe.** The 2016–20
bottom-law anchors have $\Phi$ below the 10% line. Under the median law the
minimum is $\Phi=0.150$, so 10% is safe at the worst anchor. The 2024 anchor's
observed 2.9-year endpoint is $\Phi\approx1.12$, above the honest limit.

The 5% result is bottom-law, in-sample, and small. It is not an absolute
“conservative” claim. 5% is simply the largest round network share below the
sampled 5.18% limit.

## The cost of 5%

A 5% attacker is a 5% share of the network. It has two costs per year:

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
foregone. The estimate excludes capital cost. The 5% share is below the bar, so
this spend cannot create the bar. The table gives the cost of the 5% share, not
the bar.

## Limits

* **The estimate is in-sample and not exact.** The fit uses the same history as
  the backtest. The bottom law is the security worst case (the lowest bar), not
  a guarantee that the honest chain stays available. The median law already
  gives $\Phi\approx1.12$ at the 2024 observed endpoint.
* **The 5% base is a small margin.** The sampled limit is 5.18% network. 5% has
  a 3.5% margin. 6% is not safe. The claim is “5% passes the sampled bottom-law
  backtest,” not “5% is conservative.”
* **The margin uses trusted data only.** The node measures it at the latest
  trusted block and lets its weight fall with the age of that block. If that
  chain is a fork, the margin tracks the fork. The first check is still the
  base bar. The node does not use post-anchor data, because that would be
  circular.
* **The weight is fitted in-sample.** The 2.3-year constant comes from the same
  history. Out of sample the recent era does not show the failure that the
  weight fixes, so the gain is insurance, not a measured improvement. Every
  decay between one and six years gives a clean table; only holding the
  distance fails.
* **The margin applies to 2014 and later.** Before 2014 the actual hashrate was
  orders of magnitude below the price law, so the law is above the network and
  the bar becomes a multiple of the honest work. Over the full history the
  decayed bar has 241 denial moments and 153 moments below 5% of the actual.
  Every one of them has a pre-2014 anchor. A pre-2014 checkpoint should stop and
  require a manual block.
* **The honest chain must stay available.** The rule is useful only while
  $\Phi\le1$. The five-year row is in-sample and it rests on the price law, not
  on an observation. The 2024 observed 2.9-year endpoint is 0.42 under the
  bottom law and 1.12 under the median.
* **The clock and the checkpoint header.** The node must check that the
  candidate's header at $t_0$ matches the spine. It must treat its clock as a
  trust input, because a backward clock skew lowers the bar.
* **The finality mark and the fork gate.** The node must refuse a chain that
  does not contain the mark. The mark is monotone; the last 100 blocks can
  reorg and the rest cannot.
* **No consensus change.** The bar is a local rule. Nodes must share the same
  spine and $r_0$ to agree.

## Deployment

1. Ship a spine to $t_0$ (post-2014). This is the trust source.
2. Ship $r_0$ (or the checkpoint price and hashrate) with the spine.
3. Find the latest trusted block: the local tip if it is fresh, otherwise
   $t_0$. This is the anchor.
4. Read $T=t_{\text{now}}-t_{\text{anchor}}$ from the clock.
5. Measure $d=H_{\text{actual}}/H_{\text{median}}$ and
   $r(\text{anchor})=H_{\text{est}}(\text{anchor})/
   H_{\text{actual}}(\text{anchor})$ at the anchor.
6. Compute $\text{bar}(T)=d^{\omega(T)}\,r(\text{anchor})\,\hat h(T)$ checkpoint
   blocks, with $\omega(T)=e^{-(T/2.3\,\text{y})^2}$.
7. Check that the candidate's header at the anchor matches the trusted header.
   Compare its chainwork since the anchor, divided by $w(\text{anchor})$, with
   the bar.
8. If the work passes, advance the finality mark to `tip - 100`. Refuse a chain
   that does not contain the mark.
9. Check that the tip's time is within one hour of the clock. This is a
   liveness check.
10. If the anchor is older than three years, stop and require a manual
    checkpoint. Two years is the silent limit. One year is the default.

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
| `estimated_work_history.py` | $\Phi$ over history, worst anchor, median law |
| `estimated_work_backtest.py` | the all-checkpoint scan |
| `cost_5pct.py` | the 5% cost figure |
| `run_all.py` | refreshes the data, then runs the scripts |
