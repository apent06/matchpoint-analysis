"""Print the main numbers from a saved backtest log."""

import argparse
import json
from pathlib import Path


def main():
    default = Path(__file__).resolve().parents[1] / "results/results_2026-08-15.txt"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", nargs="?", type=Path, default=default)
    args = parser.parse_args()
    raw = args.path.read_bytes()
    encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    text = raw.decode(encoding)
    data = json.loads(text[text.index("{"):])
    print("n_predictions:", data["n_predictions"])
    for metric in ("accuracy", "brier", "log_loss"):
        print(f"{metric}: {data[metric]:.4f}")
    print("\n--- vs market ---")
    print(json.dumps(data.get("market_comparison"), indent=2))
    print("\n--- calibration ---")
    for row in data["calibration"]:
        print(f"  {row['bucket']:>9}  n={row['n']:5d}  predicted={row['predicted']:.3f}  observed={row['observed']:.3f}")


if __name__ == "__main__":
    main()
