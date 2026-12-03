#!/usr/bin/env python3
"""Valida uma extração GBIF e gera os arquivos consumidos pelo dashboard.

Inclui metadados do catálogo GBIF para cada datasetKey encontrado na extração.

Mantém todos os registros validados. Coordenadas sinalizadas por problemas
geoespaciais são preservadas nos dados, mas marcadas para não serem plotadas.
"""
from __future__ import annotations
import json
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
import requests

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

    def gbif_json(url: str):
        try:
            response = requests.get(url, timeout=20, headers={"User-Agent": "ObservatorioTrintareisSP/1.0"})
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError):
            return {}

    dataset_sources = []
    for key, count in sorted(dataset_counts.items(), key=lambda item: item[1], reverse=True):
        item = gbif_json(f"https://api.gbif.org/v1/dataset/{key}")
        org_key = item.get("publishingOrganizationKey")
        organization = gbif_json(f"https://api.gbif.org/v1/organization/{org_key}") if org_key else {}
        dataset_sources.append({
            "dataset_key": key,
            "title": item.get("title") or "Metadados não disponíveis no catálogo GBIF",
            "record_count": count,
            "doi": item.get("doi"),
            "license": item.get("license"),
            "license_label": (
                "CC BY-NC-ND 4.0" if "by-nc-nd/4.0" in str(item.get("license", "")).lower()
                else "CC BY-NC 4.0" if "by-nc/4.0" in str(item.get("license", "")).lower()
                else "CC BY 4.0" if "licenses/by/4.0" in str(item.get("license", "")).lower()
                else "CC0 1.0" if "publicdomain/zero/1.0" in str(item.get("license", "")).lower()
                else item.get("license") or "Não informado nos metadados"
            ),
            "publisher": organization.get("title") or organization.get("endorsedBy") or None,
            "dataset_url": f"https://www.gbif.org/dataset/{key}",
            "homepage": item.get("homepage"),
            "type": item.get("type"),
        })

    coordinate_counts = {
        str(k): int(v) for k, v in df["coordinateQuality"].value_counts().items()
    }
    repeated_location_date = (
        int(df.duplicated(["eventDate", "decimalLatitude", "decimalLongitude"]).sum())
        if {"eventDate", "decimalLatitude", "decimalLongitude"}.issubset(df.columns)
        else 0
    )
    basis_counts = (
        {str(k): int(v) for k, v in df["basisOfRecord"].fillna("Não informado").value_counts().items()}
        if "basisOfRecord" in df else {}
    )
    license_counts = (
        {str(k): int(v) for k, v in df["license"].fillna("Não informado").value_counts().items()}
        if "license" in df else {}
    )
    issue_counts = {}
    for token in ("GEODETIC_DATUM_INVALID", "SUSPECTED_NEGATED_LONGITUDE"):
        issue_counts[token] = int(issues.str.contains(token, regex=False).sum())
    # GBIF pode exportar datas completas, datas parciais e intervalos.
    # Para resumir a cobertura temporal, interpreta o início da data/intervalo.
    date_values = df["eventDate"].fillna("").astype(str).str.slice(0, 10) if "eventDate" in df else pd.Series(dtype="string")
    dates = pd.to_datetime(date_values, format="mixed", errors="coerce", utc=True)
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
        "dataset_sources": dataset_sources,
        "basis_of_record": basis_counts,
        "record_licenses": license_counts,
        "coordinate_quality": coordinate_counts,
        "coordinate_issues": issue_counts,
        "date_coverage": {
            "earliest": dates.min().date().isoformat() if dates.notna().any() else None,
            "latest": dates.max().date().isoformat() if dates.notna().any() else None,
            "missing_or_invalid": int(dates.isna().sum()),
        },
        "records_with_repeated_event_date_and_coordinates": repeated_location_date,
        "records_with_uncertainty_over_1000m": (
            int((pd.to_numeric(df["coordinateUncertaintyInMeters"], errors="coerce") > 1000).sum())
            if "coordinateUncertaintyInMeters" in df else None
        ),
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
