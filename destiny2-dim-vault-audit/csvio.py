"""Read and write DIM CSV exports without dropping empty cells."""
from __future__ import annotations

import csv
from pathlib import Path


def read_csv(path: str | Path) -> tuple[list[str], list[dict[str, str]]]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            raise ValueError(f"CSV has no header: {path}")
        rows = []
        for raw in reader:
            rows.append({key: (raw.get(key) or "") for key in reader.fieldnames})
        return list(reader.fieldnames), rows


def write_csv(path: str | Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def perk_columns(fieldnames: list[str]) -> list[str]:
    return [name for name in fieldnames if name.lower().startswith("perks")]


def as_int(value: str, default: int = 0) -> int:
    text = (value or "").strip()
    if not text:
        return default
    try:
        return int(float(text))
    except ValueError:
        return default


def truthy(value: str) -> bool:
    return (value or "").strip().lower() in {"true", "1", "yes"}
