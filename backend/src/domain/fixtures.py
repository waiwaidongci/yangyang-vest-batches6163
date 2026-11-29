"""A morning return rush and an afternoon class at Beilan Maritime Training Hall."""

from .spec import ACTUAL_COLUMNS, COLUMNS


def demo_rows() -> list[dict[str, str]]:
    samples = (
        ("VEST-AM-01", 480, 595, 18, 50, 8, "standard"),
        ("VEST-AM-02", 480, 600, 20, 55, 9, "standard"),
        ("VEST-AM-03", 485, 595, 22, 52, 9, "standard"),
        ("VEST-AM-04", 481, 600, 18, 48, 6, "airflow"),
        ("VEST-WET-01", 490, 700, 82, 190, 7, "airflow"),
        ("VEST-WET-02", 492, 750, 85, 200, 5, "airflow"),
        ("VEST-WET-03", 495, 750, 78, 180, 10, "standard"),
        ("VEST-WET-04", 494, 735, 80, 185, 13, "airflow"),
        ("VEST-PM-01", 780, 950, 50, 105, 11, "standard"),
        ("VEST-PM-02", 780, 965, 46, 110, 7, "standard"),
        ("VEST-PM-03", 790, 970, 48, 100, 9, "standard"),
        ("VEST-PM-04", 785, 950, 53, 108, 9, "airflow"),
    )
    return [dict(zip(COLUMNS, map(str, sample), strict=True)) for sample in samples]


def demo_actual_rows() -> list[dict[str, str]]:
    """De-racked wave actuals: waves 1-2 feed fitting, wave 3 is the reserved holdout."""
    samples = (
        ("DRY-A01", "standard", 1, 0.45, 50, 480, 540, 0),
        ("DRY-A02", "standard", 1, 0.72, 55, 481, 547, 0),
        ("DRY-A03", "airflow", 1, 0.50, 48, 482, 535, 0),
        ("DRY-A04", "airflow", 1, 0.90, 52, 483, 540, 0),
        ("DRY-A05", "standard", 1, 0.66, 60, 484, 556, 0),
        ("DRY-A06", "airflow", 1, 0.40, 45, 485, 535, 0),
        ("DRY-B01", "standard", 2, 0.55, 105, 780, 906, 0),
        ("DRY-B02", "standard", 2, 0.88, 110, 781, 913, 0),
        ("DRY-B03", "airflow", 2, 0.62, 100, 782, 892, 0),
        ("DRY-B04", "airflow", 2, 0.35, 108, 783, 902, 0),
        ("DRY-B05", "standard", 2, 0.78, 95, 784, 898, 0),
        ("DRY-B06", "airflow", 2, 0.92, 98, 785, 893, 0),
        ("DRY-C01", "standard", 3, 0.48, 58, 900, 970, 1),
        ("DRY-C02", "standard", 3, 0.70, 52, 901, 963, 1),
        ("DRY-C03", "standard", 3, 0.95, 60, 902, 974, 1),
        ("DRY-C04", "airflow", 3, 0.42, 50, 903, 958, 1),
        ("DRY-C05", "airflow", 3, 0.68, 56, 904, 966, 1),
        ("DRY-C06", "airflow", 3, 0.88, 62, 905, 973, 1),
        # Still on the rack: no unload stamp, so the batch is not recorded.
        ("DRY-D01", "standard", 4, 0.60, 60, 960, "", 0),
    )
    return [dict(zip(ACTUAL_COLUMNS, map(str, sample), strict=True)) for sample in samples]
