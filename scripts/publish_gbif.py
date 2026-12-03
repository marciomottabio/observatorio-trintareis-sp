#!/usr/bin/env python3
"""Valida uma extração GBIF e gera os arquivos consumidos pelo dashboard.

Mantém todos os registros validados. Coordenadas sinalizadas por problemas
geoespaciais são preservadas nos dados, mas marcadas para não serem plotadas.
"""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

RAW = Path("data/raw")
OUT = Path("data/processed")
BASELINE_TOTAL = 3249
BASELINE_SPECIES = {
    "Thalasseus maximus": 2445,
    "Sterna hirundinacea": 683,
    "Thalasseus acuflavidus": 121,
}
ALLOWED = set(BASELINE_SPECIES)
SISBIO_KEY = "ffe38a37-d659-4b1a-a935-5a5264e3cc0a"
SISBIO_DOI = "10.71819/wrldzz"


def main() -> None:
    candidates = sorted(
        p for p in RAW.glob("*")
        if p.is_file() and p.suffix.lower() in {".txt", ".csv"}
        and not p.name.startswith("gbif-")
    )
    source = candidates[0] if candidates else None
    if source is None:
        raise SystemExit("Não encontrei tabela de ocorrências TXT/CSV em data/raw.")
    df = pd.read_csv(source, sep="\t", low_memory=False, dtype={"gbifID": "string"})
    required = {
        "gbifID", "species", "countryCode", "stateProvince",
        "occurrenceStatus", "issue", "decimalLatitude", "decimalLongitude"
    }
    missing = sorted(required - set(df.columns))
    if missing:
        raise SystemExit(f"Campos obrigatórios ausentes: {missing}")
    if df.empty:
        raise SystemExit("A extração está vazia.")
    if df["gbifID"].isna().any() or df["gbifID"].duplicated().any():
        raise SystemExit("gbifID ausente ou duplicado; publicação bloqueada.")
    if set(df["countryCode"].dropna()) != {"BR"} or df["countryCode"].isna().any():
        raise SystemExit("A extração contém país diferente de BR ou país ausente.")
    if set(df["stateProvince"].dropna()) != {"São Paulo"} or df["stateProvince"].isna().any():
        raise SystemExit("A extração contém estado diferente de São Paulo ou estado ausente.")
    if set(df["occurrenceStatus"].dropna()) != {"DETECTED"}:
        raise SystemExit("A extração contém status de ocorrência inesperado.")
    if not set(df["species"].dropna()).issubset(ALLOWED):
        raise SystemExit(f"Táxons inesperados: {sorted(set(df.species.dropna()) - ALLOWED)}")
    counts = df["species"].value_counts().to_dict()
    if len(df) < BASELINE_TOTAL or any(
        counts.get(sp, 0) < n for sp, n in BASELINE_SPECIES.items()
    ):
        raise SystemExit(
            f"A extração está abaixo da referência histórica: total={len(df)}, espécies={counts}"
        )

    lat = pd.to_numeric(df["decimalLatitude"], errors="coerce")
    lon = pd.to_numeric(df["decimalLongitude"], errors="coerce")
    issues = df["issue"].fillna("").astype(str)
    valid_range = lat.between(-90, 90) & lon.between(-180, 180)
    has_coordinates = lat.notna() & lon.notna() & valid_range
    coordinate_review = issues.str.contains(
        r"GEODETIC_DATUM_INVALID|SUSPECTED_NEGATED_LONGITUDE", regex=True
    )
    df["coordinateQuality"] = "accepted"
    df.loc[~has_coordinates, "coordinateQuality"] = "missing_or_invalid"
    df.loc[coordinate_review & has_coordinates, "coordinateQuality"] = "review_required"

    OUT.mkdir(parents=True, exist_ok=True)
    records = json.loads(df.to_json(orient="records", force_ascii=False))
    (OUT / "occurrences.json").write_text(
        json.dumps(records, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    download_meta_path = RAW / "latest-download-metadata.json"
    download_meta = (
        json.loads(download_meta_path.read_text(encoding="utf-8"))
        if download_meta_path.exists() else {}
    )
    dataset_counts = (
        {str(k): int(v) for k, v in df["datasetKey"].value_counts().items()}
        if "datasetKey" in df else {}
    )
    coordinate_counts = {
        str(k): int(v) for k, v in df["coordinateQuality"].value_counts().items()
    }
    repeated_location_date = (
        int(df.duplicated(["eventDate", "decimalLatitude", "decimalLongitude"]).sum())
        if {"eventDate", "decimalLatitude", "decimalLongitude"}.issubset(df.columns)
        else 0
    )
    metadata = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "download_key": download_meta.get("download_key"),
        "download_doi": download_meta.get("doi"),
        "download_url": download_meta.get("download_url"),
        "records": int(len(df)),
        "species_records": {str(k): int(v) for k, v in counts.items()},
        "countryCode": "BR",
        "stateProvince": "São Paulo",
        "dataset_records": dataset_counts,
        "coordinate_quality": coordinate_counts,
        "records_with_repeated_event_date_and_coordinates": repeated_location_date,
        "sisbio_dataset": {
            "dataset_key": SISBIO_KEY,
            "title": "Dados de ocorrência de espécies do Sistema de Autorização e Informações de Biodiversidade (SISBio) do ICMBio",
            "doi": SISBIO_DOI,
            "url": "https://ipt.icmbio.gov.br/resource?r=sisbio_ocorrencia",
            "license": "CC-BY 4.0",
        },
        "reference_comparison": {
            "reference_total": BASELINE_TOTAL,
            "records_above_reference": int(len(df) - BASELINE_TOTAL),
            "note": "Validação automática por limites mínimos históricos. A comparação integral por gbifID foi realizada na primeira atualização."
        },
        "methodology": "Todos os registros que passaram pelos filtros taxonômico, geográfico e de status são preservados. Registros com problemas de datum geodésico ou longitude suspeita permanecem na base, mas não são exibidos no mapa até revisão. Registros na mesma data e coordenadas não são automaticamente deduplicados.",
        "publication_status": "published_after_validation",
    }
    (OUT / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({
        "records": len(df),
        "species_records": counts,
        "coordinate_quality": coordinate_counts,
        "repeated_location_date": repeated_location_date,
        "download_key": metadata["download_key"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
