# Model notes

## Features and labels

Each training row describes one match. The order of the two players is randomized so the first position does not reveal the winner. Difference features change sign when the players are swapped.

Features use only matches before the date being predicted. The 35 inputs cover recent form, opponent quality, surface results, ranking, Elo, head-to-head history, and match context. Serve-stat fields are reserved for sources that provide them; they are marked unavailable for Tennis-Data.

Opponent-quality scores include a prior that pulls small records toward a neutral value. This also avoids a weighted-win-rate calculation in which the weights cancel out for an unbeaten player.

## Training and evaluation

Training uses `HistGradientBoostingClassifier`. A later chronological slice is reserved for calibration, and a further slice is used for the final test. Sigmoid calibration is used for smaller calibration sets and isotonic calibration for larger ones. Predictions are clipped to 0.02-0.98 to limit extreme estimates.

The walk-forward evaluation repeatedly trains on earlier matches and scores the next date window. Elo, surface Elo, ranking, and odds-based baselines provide comparisons. Market odds are not training features.

The saved run did not beat the market baseline. Calibration was closer in the middle probability ranges than at the extremes; for example, the 0.9-1.0 bucket predicted 0.932 on average but won 0.810 of its 84 matches. Small buckets should be read cautiously.

## Serving

FastAPI loads the model and builds the same features for a requested matchup. Responses include input freshness, warnings, and a confidence label. A player with no usable history is rejected.

The feature explanation sets comparisons to neutral one at a time and measures the change in predicted probability. It describes sensitivity within this model, not what causes a player to win.

## Limits

- Tennis-Data covers tour-level matches, so histories can miss Challenger results.
- Serve statistics are unavailable from this source.
- Best-of-five is an input flag, not a separate model.
- Feature building queries SQLite repeatedly and would need caching for larger datasets.
- The optional live API adapter is not a continuously running data service.
- Historical backtest results do not establish future betting returns.
