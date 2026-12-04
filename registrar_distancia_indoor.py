#!/usr/bin/env python3
"""Valida uma Issue de registro indoor e atualiza distancias_manuais.json."""
import csv
import json
import os
import re
import sys
from datetime import datetime, timezone

REPO = "ricardofelippe/garmin-dados"
CSV_PATH = "atividades.csv"
JSON_PATH = "distancias_manuais.json"
MARKER = "<!-- GARMIN_INDOOR_REGISTRO -->"

def field(body, pattern, label):
    match = re.search(pattern, body, re.MULTILINE)
    if not match:
        raise ValueError(f"Campo ausente ou inválido: {label}")
    return match.group(1).strip()

def main():
    event_path = os.environ.get("GITHUB_EVENT_PATH")
    with open(event_path, encoding="utf-8") as f:
        event = json.load(f)
    issue = event.get("issue", {})
    body = issue.get("body") or ""
    if MARKER not in body:
        print("Issue não corresponde ao formulário de distância indoor; ignorando.")
        return 0

    activity_id = field(body, r"^Atividade Garmin ID:\s*(\d+)\s*$", "ID Garmin")
    raw_distance = field(body, r"^Distância \(km\):\s*([0-9]+(?:[.,][0-9]+)?)\s*$", "distância")
    distance = round(float(raw_distance.replace(",", ".")), 2)
    if distance <= 0 or distance > 2000:
        raise ValueError("Distância fora do intervalo permitido.")

    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    activity = next((r for r in rows if r.get("id") == activity_id), None)
    if not activity:
        raise ValueError(f"Atividade {activity_id} não encontrada em atividades.csv. Aguarde a sincronização e tente novamente.")
    if activity.get("tipo") != "indoor_cycling":
        raise ValueError("A atividade selecionada não é do tipo indoor_cycling.")

    try:
        with open(JSON_PATH, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        data = {"versao": 1, "atividades": {}}

    data.setdefault("versao", 1)
    data.setdefault("atividades", {})
    if activity_id in data["atividades"]:
        raise ValueError(f"A atividade {activity_id} já possui distância registrada.")

    data["atividades"][activity_id] = {
        "data_hora_local": activity.get("data_hora_local", ""),
        "distancia_km": distance,
        "origem": "registro_manual",
        "atualizado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "issue": issue.get("html_url", "")
    }
    data["atualizado_em"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    data["observacoes"] = "Distâncias informadas manualmente após os treinos indoor; chave pelo ID da atividade Garmin."
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"Distância {distance:.2f} km registrada para atividade Garmin {activity_id}.")
    return 0

if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        raise SystemExit(1)
