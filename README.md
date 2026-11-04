# Tennis Match Predictor

Estimate a player's chance of winning an ATP or WTA match, then compare it with Elo ratings and sportsbook odds. The project includes a Python/SQL data pipeline, a calibrated gradient-boosted model, and a FastAPI browser demo.

## Run the demo

Use Python 3.10 or newer and a virtual environment. Start in a fresh clone so the synthetic demo stays separate from real match data.

```bash
python -m pip install -r requirements.txt
python cli.py synth --players 120 --matches 6000
python cli.py elo
python cli.py train
python -m uvicorn api.main:app --reload
```

Open **http://127.0.0.1:8000** and select two players from the search dropdowns. The API documentation is at **/docs**. The demo uses synthetic players and matches; it does not need an API key or data download.

For real data, follow [SETUP.md](SETUP.md).

## What it does

- Loads match spreadsheets into SQLite and matches player names to stored identities.
- Builds 35 features from earlier matches, including recent form, opponent strength, surface results, and Elo.
- Trains a gradient-boosted classifier and calibrates it on a separate chronological slice.
- Evaluates predictions with walk-forward backtesting and simple baselines.
- Shows win probabilities, feature comparisons, and stale-data warnings in the browser.

Sportsbook odds are used for comparison, not as model inputs. Missing player history produces a warning or refusal instead of a prediction based only on defaults.

## Results

The saved walk-forward run contains **11,921 predictions across 11 test windows**. On the 11,915 predictions with closing odds, the model's Brier score was **0.2260**, compared with **0.2058** for the market baseline. Lower is better, so the model did not outperform that baseline in this run.

See [the saved output](results/results_2026-08-15.txt) and [results notes](results/README.md). These are historical results, not a fresh evaluation of today's matches.

## Tests

```bash
python tests/test_pipeline.py
python tests/test_model.py
```

The checks cover name matching, repeat ingestion, point-in-time features, player-order symmetry, calibration bounds, and model behavior on synthetic data.

## Code

- `ingest/`: source adapters, player matching, SQLite storage, and freshness checks.
- `model/`: features, Elo, training, baselines, and backtesting.
- `api/`: FastAPI endpoints and the browser interface.
- `analysis/`: separate checks of market probabilities.

[Model notes](MODEL_NOTES.md) explain the main choices and limitations.

## Data

The historical run used ATP and WTA spreadsheets from [Tennis-Data](http://www.tennis-data.co.uk/). The source spreadsheets and trained model are not included. Download the data separately and follow its usage terms.

The live API adapter is optional and needs `API_TENNIS_KEY`. It is not required for the offline demo.
