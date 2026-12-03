#!/usr/bin/env python3
"""Solicita e baixa um download GBIF; não publica dados sem validação.

A consulta usa filtros COUNTRY, STATE_PROVINCE e OCCURRENCE_STATUS.
A seleção taxonômica deve ser validada contra a checklist e versão usadas
na extração de referência antes de ativar o workflow de produção.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

API = "https://api.gbif.org/v1"
# Checklist associada à extração original, sujeita à confirmação da versão.
CHECKLIST_KEY = "7ddf754f-d193-4cc9-b351-99906754a03b"
# IDs do campo taxonKey da referência. Preservados sem equivalência presumida.
TAXON_KEYS = ["7BTFT", "6ZSD6", "B7856", "6ZSD8"]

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
        "sendNotification": True,
        "format": "SIMPLE_CSV",
        "checklistKey": CHECKLIST_KEY,
        "predicate": predicate(),
    }
    response = requests.post(
        f"{API}/occurrence/download/request",
        json=request_body,
        auth=(user, password),
        timeout=60,
    )
    response.raise_for_status()
    download_key = response.text.strip().strip('"')

    deadline = time.time() + 60 * 60
    status = None
    while time.time() < deadline:
        status_response = requests.get(
            f"{API}/occurrence/download/{download_key}",
            timeout=60,
        )
        status_response.raise_for_status()
        status = status_response.json()
        state = status.get("status")
        print(f"Download {download_key}: {state}")
        if state == "SUCCEEDED":
            break
        if state in {"CANCELLED", "FAILED"}:
            raise RuntimeError(f"Download GBIF terminou com status {state}: {status}")
        time.sleep(30)
    else:
        raise TimeoutError(f"Tempo esgotado aguardando download {download_key}")

    zip_response = requests.get(
        f"{API}/occurrence/download/request/{download_key}.zip",
        timeout=180,
    )
    zip_response.raise_for_status()
    raw_dir = Path("data/raw")
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = raw_dir / f"gbif-{download_key}.zip"
    zip_path.write_bytes(zip_response.content)

    import zipfile
    with zipfile.ZipFile(zip_path) as archive:
        csv_names = [n for n in archive.namelist() if n.lower().endswith(".csv")]
        if not csv_names:
            raise RuntimeError("O ZIP GBIF não contém arquivo CSV.")
        archive.extract(csv_names[0], raw_dir)
        extracted_csv = raw_dir / csv_names[0]

    metadata = {
        "download_key": download_key,
        "download_url": f"https://www.gbif.org/occurrence/download/{download_key}",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "request": request_body,
        "extracted_csv": str(extracted_csv),
        "note": "Aguardando validação contra CSV de referência; não publicar sem aprovação.",
    }
    Path("data/raw/latest-download-metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Download salvo em {zip_path}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
