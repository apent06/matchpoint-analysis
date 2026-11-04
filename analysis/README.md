# Analysis scripts

Run these from the project root after loading real match data into `tennis.db`.

- `bias_test.py` compares market-implied probabilities with outcomes for favorites and underdogs.
- `underdog_test.py` compares outcomes in subsets defined by earlier form and opponent quality.
- `report.py` summarizes a saved backtest file.

```bash
python -m analysis.bias_test
python -m analysis.underdog_test
python -m analysis.report
python -m analysis.report results/backtest.txt
```

The first two scripts examine market prices directly; they do not use the prediction model. Differences in a sample do not by themselves establish a reliable pricing error.
