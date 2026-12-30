# Setup

## Offline demo

Use a fresh project folder for the demo. Synthetic data and real match history should be kept in separate folders.

```bash
git clone --branch matchpoint-ai https://github.com/apent06/matchpoint-analysis.git
cd matchpoint-analysis
python -m venv .venv
```

Activate the environment with the command for your shell:

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```bash
# macOS or Linux
source .venv/bin/activate
```

Then run:

```bash
python -m pip install -r requirements.txt
python cli.py synth --players 120 --matches 6000
python cli.py elo
python cli.py train
python -m uvicorn api.main:app --reload
```

The synthetic data makes it possible to exercise the pipeline without downloading real matches. Run `elo` before `train`: the model reads the point-in-time ratings written onto each match row.

Open http://127.0.0.1:8000. Stop the server with Ctrl+C. If your system uses `py` instead of `python`, substitute that command throughout.

## Real match data

Start from a separate checkout with no synthetic database. Install the dependencies as above, then create a `data` folder and download ATP and WTA season spreadsheets from [Tennis-Data](https://www.tennis-data.co.uk/data.php).

Give WTA files a `w` prefix, such as `w2026.xlsx`; keep ATP filenames such as `2026.xlsx`. The loader uses that prefix to identify the tour.

```bash
python cli.py init
python cli.py load-tennisdata data/
python cli.py elo
python cli.py train
python cli.py baselines
python cli.py backtest
```

Import all seasons into a fresh database if upgrading from the earlier surname-only player keys. Within the same schema, re-downloading a season and running the loader again updates existing matches instead of duplicating them. Rebuild Elo and retrain after changing the match data. `python cli.py check` reports how old the inputs are.

The source spreadsheets are not bundled with the repository. The saved historical results will not necessarily match a run using newer spreadsheets or a different date window. Use `--start` and `--end` with `train` and `backtest` to select an explicit period.

## Browser interface

Select players from the search dropdowns so the request contains their stored IDs. Two players can share a display name.

Choose a surface and tournament level. Market prices are optional; leave them blank to see only the model prediction. The explanation shows how the prediction changes when individual comparisons are set to neutral. It is a model sensitivity check, not a causal explanation.

Freshness warnings identify old or incomplete player history. They are separate from the model's win probability.

## Useful commands

```bash
python cli.py check
python cli.py review
python cli.py migrate
python tests/test_pipeline.py
python tests/test_model.py
python -m analysis.bias_test
python -m analysis.underdog_test
python -m analysis.report
```

The daily API pull is optional and needs `API_TENNIS_KEY`. The offline demo and spreadsheet loader do not use it.

## Common setup problems

- **No model file:** run `python cli.py train` before requesting a prediction.
- **No module named api:** run the server command from the project root.
- **Missing Elo features:** run `python cli.py elo`, then retrain.
- **Stale inputs:** refresh the spreadsheets, reload, rebuild Elo, and retrain. Inactive players can still have stale histories.
- **Ambiguous player name:** choose the intended player from the dropdown.

If GNU Make is installed, `make demo`, `make test`, and `make serve` are shortcuts for the demo, checks, and server commands.
