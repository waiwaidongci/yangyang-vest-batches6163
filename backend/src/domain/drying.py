"""Fit candidate drying-time models and judge them against reserved wave actuals."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import re

from .spec import (
    ACTUAL_COLUMNS,
    MAX_DRY_MIN,
    MAX_LEDGER_MIN,
    MAX_READING_RATIO,
    MAX_UNLOAD_MIN,
    MIN_ACTUAL_ROWS,
    RACK_BANKS,
    READING_RATIO_SETS,
)

# The old version is the staff estimate carried by the ledger itself.
OLD_VERSION = "staff-estimate"

_BATCH_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
_INTEGER = re.compile(r"[0-9]{1,5}")


@dataclass(frozen=True)
class DryingActual:
    batch_id: str
    rack_bank: str
    wave_no: int
    reading_ratio: float
    estimated_dry_min: int
    actual_dry_min: int
    holdout: bool


def ratio_set(reading_ratio: float) -> str:
    for name, (lower, upper) in READING_RATIO_SETS.items():
        if lower <= reading_ratio and (upper is None or reading_ratio < upper):
            return name
    raise ValueError(f"reading_ratio {reading_ratio} falls outside every reading-ratio set")


def parse_actuals(raw_rows: list[dict[str, str]]) -> tuple[list[DryingActual], int]:
    """Record only de-racked batches; actual dry time runs from hang start to unload."""
    if not isinstance(raw_rows, list) or not raw_rows:
        raise ValueError("the actuals ledger must contain rows")
    expected_columns = set(ACTUAL_COLUMNS)
    recorded = []
    skipped = 0
    ids = set()
    wave_holdout = {}
    for line, row in enumerate(raw_rows, start=2):
        if not isinstance(row, dict) or row.keys() != expected_columns:
            raise ValueError(f"CSV line {line}: expected exactly the published actual columns")
        if any(not isinstance(value, str) for value in row.values()):
            raise ValueError(f"CSV line {line}: every value must be a CSV string")
        batch_id = row["batch_id"].strip()
        if not _BATCH_ID.fullmatch(batch_id) or batch_id in ids:
            raise ValueError(f"CSV line {line}: expected a valid, unique batch_id")
        rack_bank = row["rack_bank"].strip()
        if rack_bank not in RACK_BANKS:
            raise ValueError(f"CSV line {line}: rack_bank must be standard or airflow")
        wave_no = _read_integer(row, line, "wave_no", 1, 9999)
        estimated = _read_integer(row, line, "estimated_dry_min", 1, MAX_DRY_MIN)
        hang_start = _read_integer(row, line, "hang_start_min", 0, MAX_LEDGER_MIN)
        holdout_text = row["holdout"].strip()
        if holdout_text not in ("0", "1"):
            raise ValueError(f"CSV line {line}: holdout must be 0 or 1")
        holdout = holdout_text == "1"
        try:
            ratio = Decimal(row["reading_ratio"].strip())
        except InvalidOperation as exc:
            raise ValueError(f"CSV line {line}: reading_ratio must be numeric") from exc
        if not ratio.is_finite() or not 0 < ratio <= MAX_READING_RATIO:
            raise ValueError(f"CSV line {line}: reading_ratio must be finite and within (0, {MAX_READING_RATIO:g}]")
        if not row["unloaded_min"].strip():
            # Still on the rack: an unrecorded batch contributes nothing.
            skipped += 1
            continue
        unloaded = _read_integer(row, line, "unloaded_min", hang_start + 1, MAX_UNLOAD_MIN)
        if wave_holdout.setdefault(wave_no, holdout) != holdout:
            raise ValueError(f"CSV line {line}: wave {wave_no} must be reserved for acceptance as a whole")
        ids.add(batch_id)
        recorded.append(DryingActual(
            batch_id, rack_bank, wave_no, float(ratio), estimated, unloaded - hang_start, holdout,
        ))
    if len(recorded) < MIN_ACTUAL_ROWS:
        raise ValueError(f"expected at least {MIN_ACTUAL_ROWS} de-racked batches")
    return recorded, skipped


def estimate_new(actual: DryingActual, coefficients: dict[str, float]) -> int:
    return max(1, round(coefficients[actual.rack_bank] * actual.estimated_dry_min))


def fit_candidate(actuals: list[DryingActual]) -> dict:
    """Fit per-bank corrections on non-reserved waves and score both versions on the holdout."""
    fit_rows = [actual for actual in actuals if not actual.holdout]
    holdout_rows = [actual for actual in actuals if actual.holdout]
    if not fit_rows:
        raise ValueError("every recorded wave is reserved for acceptance; nothing is left to fit")
    if not holdout_rows:
        raise ValueError("reserve at least one whole wave of actuals for acceptance before fitting")
    coefficients = {}
    for bank in RACK_BANKS:
        bank_rows = [actual for actual in fit_rows if actual.rack_bank == bank]
        if bank_rows:
            numerator = sum(actual.estimated_dry_min * actual.actual_dry_min for actual in bank_rows)
            denominator = sum(actual.estimated_dry_min ** 2 for actual in bank_rows)
            coefficients[bank] = numerator / denominator
    unfitted = sorted({actual.rack_bank for actual in holdout_rows} - coefficients.keys())
    if unfitted:
        raise ValueError(f"rack banks {', '.join(unfitted)} have only reserved waves; nothing is left to fit")
    sets = {}
    for name in READING_RATIO_SETS:
        rows = [actual for actual in holdout_rows if ratio_set(actual.reading_ratio) == name]
        sets[name] = {
            "batch_count": len(rows),
            "old_total_abs_min": sum(abs(actual.estimated_dry_min - actual.actual_dry_min) for actual in rows),
            "new_total_abs_min": sum(abs(estimate_new(actual, coefficients) - actual.actual_dry_min) for actual in rows),
            "old_underestimated": sum(1 for actual in rows if actual.estimated_dry_min < actual.actual_dry_min),
            "new_underestimated": sum(1 for actual in rows if estimate_new(actual, coefficients) < actual.actual_dry_min),
        }
    populated = [stats for stats in sets.values() if stats["batch_count"]]
    return {
        "coefficients": coefficients,
        "fit_wave_numbers": sorted({actual.wave_no for actual in fit_rows}),
        "holdout_wave_numbers": sorted({actual.wave_no for actual in holdout_rows}),
        "fit_batch_count": len(fit_rows),
        "holdout_batch_count": len(holdout_rows),
        "holdout_coverage": sorted({actual.rack_bank for actual in holdout_rows}),
        "ratio_sets": sets,
        "passes_error_gate": all(stats["new_total_abs_min"] < stats["old_total_abs_min"] for stats in populated),
    }


def decide_version(evaluation: dict | None, rack_banks: list[str]) -> tuple[str, list[str]]:
    """Judge one order: missing holdout coverage or worse underestimation keeps the old version."""
    if evaluation is None:
        return "old", ["no_signed_model"]
    reasons = []
    missing = [bank for bank in rack_banks if bank not in evaluation["holdout_coverage"]]
    if missing:
        reasons.append("missing_holdout:" + ",".join(missing))
    for name, stats in evaluation["ratio_sets"].items():
        if stats["batch_count"] and stats["new_underestimated"] > stats["old_underestimated"]:
            reasons.append(f"underestimate_regression:{name}")
    return ("old", reasons) if reasons else ("new", [])


def _read_integer(row: dict[str, str], line: int, key: str, lower: int, upper: int) -> int:
    text = row[key].strip()
    value = int(text) if _INTEGER.fullmatch(text) else None
    if value is None or not lower <= value <= upper:
        raise ValueError(f"CSV line {line}: {key} must be an integer between {lower} and {upper}")
    return value
