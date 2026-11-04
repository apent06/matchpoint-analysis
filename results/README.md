# Saved results

[results_2026-08-15.txt](results_2026-08-15.txt) contains the saved walk-forward output: 11,921 predictions across 11 windows. Of these, 11,915 had closing odds for a direct model/market comparison.

| Metric on matches with odds | Model | Market baseline |
|---|---:|---:|
| Brier score | 0.2260 | 0.2058 |
| Log loss | 0.6434 | 0.5965 |

Both metrics measure probability error; lower is better. The market baseline performed better in this run. The raw file also contains calibration buckets and a historical staking simulation.

These are saved historical results. The raw spreadsheets are not bundled, and rerunning with updated data or today's default date window can produce different numbers.

```bash
python -m analysis.report
python cli.py backtest > results/backtest.txt
```
