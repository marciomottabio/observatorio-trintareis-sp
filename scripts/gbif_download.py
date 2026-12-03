#!/usr/bin/env python3
"""Solicita um download GBIF, extrai o Darwin Core Archive e produz diagnóstico.

Os dados baixados são candidatos e não são publicados no dashboard
automaticamente. A comparação inicial usa o CSV de referência de 3.249
registros e deve ser interpretada considerando possíveis atualizações GBIF.
"""
from __future__ import annotations

import json
import os
import sys
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

API = "https://api.gbif.org/v1"
CHECKLIST_KEY = "7ddf754f-d193-4cc9-b351-99906754a03b"

# Três táxons selecionados na extração original (COL XR).
# No CSV de ocorrência, taxonKey pode exibir sinônimos; speciesKey
# identifica o conceito de espécie aceito.
TAXON_KEYS = ["7BTFT", "6ZSD6", "7C5FF"]

REFERENCE_TOTAL = 3249
REFERENCE_SPECIES = {
    "Thalasseus maximus": 2445,
    "Sterna hirundinacea": 683,
    "Thalasseus acuflavidus": 121,
}

def predicate() -> dict:
    return {
        "type": "and",
        "predicates": [
            {"type": "equals", "key": "COUNTRY", "value": "BR"},
            {"type": "equals", "key": "STATE_PROVINCE", "value": "São Paulo"},
            {"type": "equals", "key": "OCCURRENCE_STATUS", "value": "PRESENT"},
            {
                "type": "in",
                "key": "TAXON_KEY",
                "values": TAXON_KEYS,
                "checklistKey": CHECKLIST_KEY,
            },
        ],
    }

def main() -> int:
    user = os.getenv("GBIF_USER")
    password = os.getenv("GBIF_PASSWORD")
    email = os.getenv("GBIF_EMAIL")
    if not all((user, password, email)):
        print("Configure GBIF_USER, GBIF_PASSWORD e GBIF_EMAIL.", file=sys.stderr)
        return 2

    request_body = {
        "creator": user,
        "notification_address": [email],
        "sendNotification": True,
        "format": "DWCA",
        "checklistKey": CHECKLIST_KEY,
        "predicate": predicate(),
    }
    # Diagnóstico de conectividade pública antes da operação autenticada.
    health = requests.get(
        f"{API}/occurrence/search", params={"limit": 1}, timeout=30
    )
    print(
        f"GBIF preflight GET: HTTP {health.status_code}; "
        f"URL={health.url}; servidor={health.headers.get('Server', 'n/d')}",
        flush=True,
    )
    health.raise_for_status()

    response = requests.post(
        f"{API}/occurrence/download/request",
        json=request_body,
        auth=(user, password),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        timeout=60,
    )
    if not response.ok:
        safe_headers = {
            k: response.headers.get(k)
            for k in ("Server", "Content-Type", "Date", "Via", "X-Request-Id")
            if response.headers.get(k)
        }
        history = [
            {"status": r.status_code, "url": r.url}
            for r in response.history
        ]
        raise RuntimeError(
            f"GBIF respondeu HTTP {response.status_code} em {response.url}. "
            f"Método={response.request.method}; redirecionamentos={history}; "
            f"cabeçalhos={safe_headers}; resposta={response.text[:2000]!r}"
        )
    download_key = response.text.strip().strip('"')

    deadline = time.time() + 60 * 60
    status = None
    while time.time() < deadline:
        status_response = requests.get(
            f"{API}/occurrence/download/{download_key}", timeout=60
        )
        status_response.raise_for_status()
        status = status_response.json()
        state = status.get("status")
        print(f"Download {download_key}: {state}", flush=True)
        if state == "SUCCEEDED":
            break
        if state in {"CANCELLED", "FAILED"}:
            raise RuntimeError(f"Download GBIF terminou com status {state}: {status}")
        time.sleep(30)
    else:
        raise TimeoutError(f"Tempo esgotado aguardando download {download_key}")

    zip_response = requests.get(
        f"{API}/occurrence/download/request/{download_key}.zip", timeout=180
    )
    zip_response.raise_for_status()
    raw_dir = Path("data/raw")
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = raw_dir / f"gbif-{download_key}.zip"
    zip_path.write_bytes(zip_response.content)

    with zipfile.ZipFile(zip_path) as archive:
        candidates = [
            n for n in archive.namelist()
            if Path(n).name.lower() in {"occurrence.txt", "occurrence.csv"}
        ]
        if not candidates:
            candidates = [
                n for n in archive.namelist()
                if n.lower().endswith((".txt", ".csv"))
                and "citation" not in n.lower()
                and "dataset" not in n.lower()
            ]
        if not candidates:
            raise RuntimeError(f"Não encontrei tabela de ocorrências no ZIP: {archive.namelist()}")
        member = candidates[0]
        extracted_path = raw_dir / Path(member).name
        extracted_path.write_bytes(archive.read(member))

    # Darwin Core Archive: occurrence.txt inclui os termos geográficos completos.
    df = pd.read_csv(extracted_path, sep="\t", low_memory=False, dtype={"gbifID": "string"})
    if df.empty:
        raise RuntimeError("A extração GBIF retornou zero registros.")

    species_col = "species" if "species" in df.columns else "scientificName"
    species_counts = (
        df[species_col].fillna("Não informado").value_counts().to_dict()
        if species_col in df.columns else {}
    )
    report = {
        "download_key": download_key,
        "download_url": f"https://www.gbif.org/occurrence/download/{download_key}",
        "doi": status.get("doi"),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "records_returned": int(len(df)),
        "species_records": {str(k): int(v) for k, v in species_counts.items()},
        "stateProvince_counts": (
            {str(k): int(v) for k, v in df["stateProvince"].fillna("Não informado").value_counts().items()}
            if "stateProvince" in df.columns else {}
        ),
        "countryCode_counts": (
            {str(k): int(v) for k, v in df["countryCode"].fillna("Não informado").value_counts().items()}
            if "countryCode" in df.columns else {}
        ),
        "reference_comparison": {
            "reference_total": REFERENCE_TOTAL,
            "difference_records": int(len(df) - REFERENCE_TOTAL),
            "reference_species": REFERENCE_SPECIES,
            "note": "Diferenças devem ser examinadas; registros atuais podem ter sido adicionados, atualizados ou removidos no GBIF."
        },
        "request": request_body,
        "extracted_file": str(extracted_path),
        "publication_status": "candidate_not_published",
    }
    report_path = raw_dir / "latest-download-metadata.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "download_key": download_key,
        "records_returned": report["records_returned"],
        "species_records": report["species_records"],
        "stateProvince_counts": report["stateProvince_counts"],
        "doi": report["doi"],
        "reference_total": REFERENCE_TOTAL,
    }, ensure_ascii=False, indent=2), flush=True)
    print("Extração salva como candidata; não foi publicada no dashboard.", flush=True)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
