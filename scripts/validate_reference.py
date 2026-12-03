#!/usr/bin/env python3
"""Auditoria descritiva de um CSV de ocorrência GBIF de trinta-réis.

Não altera nem exclui registros. Gera diagnóstico em JSON e no terminal.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import pandas as pd

EXPECTED_TAXA = {
    "Thalasseus maximus",
    "Sterna hirundinacea",
    "Thalasseus acuflavidus",
}

def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", required=True, help="Caminho do CSV GBIF")
    parser.add_argument("--output", default="data/reference/auditoria-referencia.json")
    args = parser.parse_args()

    path = Path(args.csv)
    if not path.exists():
        parser.error(f"Arquivo não encontrado: {path}")

    df = pd.read_csv(path, sep=None, engine="python", low_memory=False)
    cols = {c.lower(): c for c in df.columns}

    def col(name: str):
        return cols.get(name.lower())

    species_col = col("species") or col("scientificName")
    country_col = col("countryCode")
    state_col = col("stateProvince")
    date_col = col("eventDate") or col("date")
    count_col = col("individualCount")
    gbifid_col = col("gbifID")
    occid_col = col("occurrenceID")
    lat_col, lon_col = col("decimalLatitude"), col("decimalLongitude")

    report = {
        "file": str(path),
        "records": int(len(df)),
        "columns": list(df.columns),
        "missing_required_fields": [
            name for name, value in {
                "species/scientificName": species_col,
                "stateProvince": state_col,
                "countryCode": country_col,
            }.items() if value is None
        ],
    }

    if species_col:
        counts = df[species_col].fillna("Não informado").value_counts()
        report["species_records"] = {str(k): int(v) for k, v in counts.items()}
    if state_col:
        report["stateProvince_counts"] = {
            str(k): int(v) for k, v in
            df[state_col].fillna("Não informado").value_counts().items()
        }
    if country_col:
        report["countryCode_counts"] = {
            str(k): int(v) for k, v in
            df[country_col].fillna("Não informado").value_counts().items()
        }
    for label, field in (("gbifID", gbifid_col), ("occurrenceID", occid_col)):
        if field:
            report[f"{label}_duplicate_rows"] = int(df[field].duplicated(keep=False).sum())
    if date_col:
        dates = pd.to_datetime(df[date_col], errors="coerce", utc=True)
        report["date_min"] = dates.min().isoformat() if dates.notna().any() else None
        report["date_max"] = dates.max().isoformat() if dates.notna().any() else None
        report["invalid_dates"] = int(dates.isna().sum())
    if lat_col and lon_col:
        lat = pd.to_numeric(df[lat_col], errors="coerce")
        lon = pd.to_numeric(df[lon_col], errors="coerce")
        report["records_with_coordinates"] = int((lat.notna() & lon.notna()).sum())
        report["invalid_coordinate_rows"] = int(
            ((lat.notna() & ~lat.between(-90, 90)) |
             (lon.notna() & ~lon.between(-180, 180))).sum()
        )
    if count_col:
        counts = pd.to_numeric(df[count_col], errors="coerce")
        report["individualCount_present"] = int(counts.notna().sum())
        report["individualCount_sum_reported"] = int(counts.sum(min_count=1)) if counts.notna().any() else None

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
