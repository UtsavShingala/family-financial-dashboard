# The Forecast lab

Does a neural network forecast better than something simple? The page is `/forecast-lab`; the
arithmetic is `research/forecast.py`, the networks `research/networks.py`, the run `jobs/forecast.py`.

## Answer

Tested on 1,228 sessions no method had seen (3 Jan 2022 to 15 Dec 2026), on GOLDBEES, NIFTYBEES,
TCS, ITC and SBIN:

| Question | LSTM | GRU | Yardstick |
|---|---|---|---|
| How big will tomorrow's move be? | no real difference (p 0.12) | no real difference (p 0.47) | GARCH(1,1) |
| What will tomorrow's price be? | no real difference (p 0.21) | no real difference (p 0.35) | same as today |

- So GARCH stays in the app. Nothing here feeds any other page.
- The typical error for gold's next-day price: 1.19% for "same as today", 1.18-1.19% for the networks.
- An LSTM trained on the price level itself, the way most tutorials do it, was five times worse on
  gold (6.47%): the price left the range it had been trained on, and a network cannot extrapolate.
- The direction was right 49-54% of the time, about what saying "up" every day gets.

## Design, fixed and committed before the first run (19c6ca4)

- **Walk-forward.** Fit on the past, forecast the next 125 sessions one day at a time, add them,
  fit again: ten times. Scaling uses past days only. A test rewrites the future and checks that no
  forecast changes.
- **Networks.** One layer of 16 units, the last 22 sessions as input, the average of three seeds,
  early stopping on the last 15% of the past.
- **Scores.** Volatility: QLIKE, which ranks variance forecasts correctly although the true variance
  is never seen. Price: squared error.
- **"Better"** needs a pooled Diebold-Mariano p below 0.05 (Newey-West variance) and a win on at
  least four of the five series.

## What changed after a result was seen

One thing. HAR failed on the two funds alone in the first run; a few freak highs and lows in their
price files had thrown off how it was scaled. That step was corrected (1226d25) and everything was
run again. Every other number came out identical, the networks' included. HAR is still worse than
GARCH, because a fund's intraday range misses moves that happen overnight.

## What this does not show

That no network could do better. These are small, see only a series' own past, and have about a
thousand days to learn from. A larger one with more inputs might find something; it would have to
pass the same test.

## Running it again

```
uv pip install "torch>=2.6"                       # once; the `forecast` extra
uv run --no-sync financial-dashboard forecast     # 15-30 minutes of CPU
```
