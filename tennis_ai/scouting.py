"""Compare the same pairing on three surfaces, holding the date constant."""
from .data import SURFACES, DataError


def compare_courts(data, first, second, as_of):
    rows = []
    for court in SURFACES:
        try:
            result = data.predict(first, second, court, as_of)
        except DataError as error:
            rows.append({"court": court, "p1": None, "error": str(error)})
            continue
        rows.append({
            "court": court,
            "p1": result["probability_p1"],
            "confidence": result["confidence"],
            "warnings": result["warnings"],
        })

    estimates = [row["p1"] for row in rows if row["p1"] is not None]
    return {
        "courts": rows,
        "favorite_changes": bool(estimates and min(estimates) < .5 < max(estimates)),
        "spread_pp": round((max(estimates) - min(estimates)) * 100, 2)
                     if len(estimates) > 1 else None,
    }


def court_summary(comparison, first, second):
    lines = []
    for row in comparison["courts"]:
        p = row["p1"]
        if p is None:
            label = "estimate unavailable"
        elif p == .5:
            label = "even at 50%"
        else:
            name = first if p > .5 else second
            label = f"{name} at {max(p, 1-p):.2f}%"
        lines.append(f"{row['court']}: {label}")
    if comparison["favorite_changes"]:
        lines.append("The favorite changes with the surface.")
    elif any(row["p1"] is not None for row in comparison["courts"]):
        lines.append("There is no change of favorite across the available estimates.")
    if comparison["spread_pp"] is not None:
        lines.append(f"{first}'s estimate varies by {comparison['spread_pp']:.2f} percentage points across the available courts.")
    return "\n".join(lines)
