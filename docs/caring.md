# Do you care?

*Level 3 to 4. The math behind what Jarvis decides is worth saying: surprise, repetition, and the
model the digest uses to guess whether you'll care. The code is `hub/hub_digest.py`, the knobs are
in `hub/digest.toml` (from `hub/digest.example.toml`), and what it does day to day is in
[routines.md](routines.md).*

The welcome home is about 25 seconds of speech, somewhere around 70 words, and everything in the
digest is competing for those words. That makes it a channel with a capacity, which is a very
controls-shaped problem. A sensor network that can't send every reading has to decide which ones are
worth the bandwidth, and the answer it usually lands on is the reading that tells the receiver
something it couldn't have predicted.

## What makes something worth saying

[Itti and
Baldi](https://proceedings.neurips.cc/paper_files/paper/2005/file/0172d289da48c48de8c5ebf3de9f7ee1-Paper.pdf)
measured surprise as how far an observation moves the observer's beliefs. For a belief that's a bell
curve one normal day wide, a move of $`z`$ normal days shifts it by $`z^2/2`$ nats, and that's where
the z-scores in the digest come from. A 1% move means nothing on its own and everything once it's
divided by what the series usually does.

Howard's value of information says news is worth the improvement in the decision you'd make with it,
so a recall on your car can change what you do this week and a recall on someone else's can't.
That's the argument for proximity. And loudness alone costs money: [Barber and
Odean](https://ideas.repec.org/a/oup/rfinst/v21y2008i2p785-818.html) found individual investors are
net buyers of whatever grabbed attention that day, and those stocks tended to underperform the ones
they sold. A system that only measures how loud something is turns into a glitter machine, so the
digest measures moves and lets the headlines explain them, and it never measures the mood of the
coverage.

## Hearing it again

The third time you hear something feels like nagging, and a follow-up on something that got worse
doesn't. Psychology calls it habituation: a repeated stimulus gets a weaker response, the response
comes back if it stops for a while, and a strong new stimulus brings it back straight away. The
digest copies that directly, as a sum over what you've heard lately from a source or a shelf,

```math
H = \sum_{i} e^{-\Delta t_i / \tau}, \qquad \tau = 1.5\ \mathrm{days}
```

subtracted from the log-odds at 0.7 per unit. Two items from the same newsletter yesterday cost it
about half its odds today.

Saying the same thing again is a separate rule, and it comes from networked control. Send-on-delta
transmits a measurement only when it leaves a deadband around the last value sent, so every series
and story keeps what it was when you last heard it. For a market series, a normal day $`\sigma`$ is
the median absolute deviation of its last 60 daily changes scaled by 1.4826, so one crash in the
window doesn't make every later day look quiet. Then

```math
z_1 = \frac{x_{\mathrm{today}}}{\sigma}, \qquad z_t = \frac{\Delta}{\sigma\sqrt{n}}, \qquad s = w \cdot \max\left(|z_1|,\ 1.5\,\frac{S}{h},\ 0.9\,|z_t|\right)
```

with $`\Delta`$ how far it has gone over the $`n`$ sessions since you last heard, and $`w`$ the
series' weight, 1.0 for the S&P 500 in the example down to 0.3 for Bitcoin. $`S`$ is the bigger side
of a two-sided [CUSUM](https://en.wikipedia.org/wiki/CUSUM) on the standardised changes $`z_n`$, for
the drift no single day shows:

```math
S^+_n = \max\left(0,\ S^+_{n-1} + z_n - k\right), \qquad S^-_n = \max\left(0,\ S^-_{n-1} - z_n - k\right)
```

with $`k = 0.5`$ and a signal at $`h = 4`$. Day after day at 0.8 of a normal day down never trips
the daily deadband, and the CUSUM gets there in about two weeks. Under a salience of 1.5 it isn't
said, and from 2.5 it leads, with the why from the headlines or a plain "the reason isn't clear
yet". With the S&P's normal day around 0.7%, it takes about a 1% day to get a mention and a 1.7% day
to lead. Falls in the risk assets count 1.25 times a rise, because a bad shock raises future
volatility more than a good one (Engle and Ng's [news impact
curve](https://www.nber.org/papers/w3681.pdf)).

Stories use other measures. One comes back as a follow-up when at least two more sources pick it up
after you heard it, and a fork when its stars have doubled and gained at least 150, two days on at
the earliest.

The markets get one value a day, so a crash that recovers by the close never shows up, and a story
one source runs and nobody else picks up never comes back, however big it is.

## Owning it isn't caring about it

A daily driver has almost nothing written about it that changes anything, while a sport you follow
changes nothing you do and can be the thing you'd most like to hear about, so ownership is a poor
stand-in for interest. [Sharot and
Sunstein](https://ideas.repec.org/a/nat/nathum/v4y2020i1d10.1038_s41562-019-0793-1.html) split the
value of information into what it does for your actions, for how you feel, and for how you think
about the things you care about. Proximity is the first and only the first, so it stays small for
anything you only use. Enthusiasm lives in the shelf weights and the learned interest. A car that's
just how you get about can have its recalls take their turn on the cars shelf (`lead = false`),
while cars as a subject get the weight.

The house's own machinery fails the same test. A restart that everything came back from changes
nothing you'd do, and reporting it is reporting the actuator when the operator wanted the error. So
a restart only gets a line when something's still offline 10 minutes after it, and the backup only
when 30 minutes go by with its last attempt newer than its last success.

## The care model

From the controls side this is a state estimator feeding a selector, and the state is how much you'd
want to hear each thing, as log-odds. For a candidate $`x`$:

```math
\eta(x) = \ln w_s + \mu_s + \mu_{sh} + b_p\,p(x) + b_s\,\sigma(x) + b_v\,v(x) - \ln 2\,\frac{a(x)}{t_{1/2}} - b_h\,H_s
```

| Term | What it is |
|---|---|
| $`w_s`$ | the source's weight in `digest.toml`, the prior |
| $`\mu_s`$, $`\mu_{sh}`$ | what the house has learned about the source and the shelf |
| $`p(x)`$, $`b_p = 1.5`$ | proximity, 0 to 1: the words in `[mine.words]` and the modules your `printer.cfg` uses in `[mine] modules` |
| $`\sigma(x)`$, $`b_s = 0.5`$ | social velocity, the log of stars a day, Hacker News points and other sources on the same story |
| $`v(x)`$, $`b_v = 2`$ | severity, 1 for a safety recall, 0.5 for a security hole or a breaking change |
| $`a(x)`$ | age, which halves the odds every half-life $`t_{1/2}`$ |
| $`H_s`$, $`b_h = 0.7`$ | habituation to the source |

Every post on r/VORONDesign says "Voron", so a word counts in proportion to how unusual it is for
its source, $`w \cdot (1 - f)`$ with $`f`$ the share of that source's items that mention it, once
the source has at least four items to judge by. A story that touches your printer gets
$`e^{1.5} \approx 4.5`$ times the odds of an identical one that doesn't. The coefficients are
guesses, set where they feel right and written down in `[care]` so they can be tested.

Within a shelf the digest picks with probability proportional to $`e^\eta`$, a softmax, so the top
item usually wins without always winning, and shelves are drawn the same way. A few things skip the
line, the way an alarm input overrides a filter: a new safety recall on your car (said once, unless
its source is set not to lead), a market move past the deadband, and a follow-up.

## Learning what you like

The interest terms $`\mu`$ are a Kalman filter, one per source and one per shelf. Your interest is a
level that drifts slowly, and every "more like that" or "less like that" after a briefing is a noisy
measurement of it, $`y = +1`$ or $`-1`$, for every source and shelf in that kit:

```math
K = \frac{P}{P + r}, \qquad \mu \leftarrow \mu + K(y - \mu), \qquad P \leftarrow (1 - K)P
```

Between updates $`P`$ grows by $`q = 0.01`$ a day, because interests drift. Starting from
$`P_0 = 0.15`$ with $`r = 1`$, the first like moves a source by 0.13, about 14% more odds, and ten
in a row take it to 0.6. Each draw samples $`\tilde\mu \sim \mathcal{N}(\mu, P)`$ in place of using
$`\mu`$ itself, which is Thompson sampling, and it means a source you went quiet on still gets the
odd chance to win you back.

Feedback is the scarce part. At one remark a day it takes a couple of weeks for a habit to show, and
the digest has no way to know you already read the OrcaSlicer release notes on your phone, so it'll
happily tell you again. What I'd love to measure, after a couple of months of remarks, is whether
the things it scores high are the things you like.
