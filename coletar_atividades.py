"""
Etapa 2: coleta as atividades da Garmin e mantém o arquivo atividades.csv.

Comportamento:
  - 1a execução (CSV não existe): busca os últimos 90 dias (ajuste com --dias)
  - execuções seguintes: busca a partir de 3 dias antes da última atividade
    salva, para pegar atividades editadas ou que sincronizaram atrasadas
  - nunca duplica: a chave é o id da atividade (a versão mais nova prevalece)

Tokens: lidos de ~/.garminconnect (ou da pasta indicada em GARMINTOKENS).

Uso:
  python coletar_atividades.py
  python coletar_atividades.py --dias 365
"""

import argparse
import csv
import os
from datetime import date, datetime, timedelta

CSV_PATH = "atividades.csv"
TOKENSTORE = os.path.expanduser(os.environ.get("GARMINTOKENS", "~/.garminconnect"))
SOBREPOSICAO_DIAS = 3
CAMPOS = [
    "id",
    "data_hora_local",
    "tipo",
    "nome",
    "distancia_km",
    "duracao_min",
    "ritmo_min_km",
    "fc_media",
    "fc_max",
    "calorias",
    "ganho_elevacao_m",
]
TIPOS_COM_RITMO = ("running", "walking", "hiking")


def _num(valor, casas=2):
    if valor is None:
        return ""
    return round(float(valor), casas)


def normalizar(a):
    """Converte uma atividade da API em uma linha do CSV."""
    tipo = (a.get("activityType") or {}).get("typeKey", "")
    distancia_m = a.get("distance") or 0
    duracao_s = a.get("duration") or 0

    ritmo = ""
    if distancia_m > 0 and any(t in tipo for t in TIPOS_COM_RITMO):
        seg_por_km = duracao_s / (distancia_m / 1000)
        ritmo = f"{int(seg_por_km // 60)}:{int(round(seg_por_km % 60)):02d}"
        if ritmo.endswith(":60"):  # arredondamento de 59,5+ segundos
            minutos = int(seg_por_km // 60) + 1
            ritmo = f"{minutos}:00"

    return {
        "id": str(a.get("activityId", "")),
        "data_hora_local": a.get("startTimeLocal", ""),
        "tipo": tipo,
        "nome": a.get("activityName", ""),
        "distancia_km": _num(distancia_m / 1000) if distancia_m else "",
        "duracao_min": _num(duracao_s / 60) if duracao_s else "",
        "ritmo_min_km": ritmo,
        "fc_media": _num(a.get("averageHR"), 0),
        "fc_max": _num(a.get("maxHR"), 0),
        "calorias": _num(a.get("calories"), 0),
        "ganho_elevacao_m": _num(a.get("elevationGain"), 0),
    }


def ler_csv(caminho):
    if not os.path.exists(caminho):
        return {}
    with open(caminho, newline="", encoding="utf-8") as f:
        return {linha["id"]: linha for linha in csv.DictReader(f)}


def mesclar(existentes, novas):
    """Une os dois conjuntos pela chave id. A linha nova substitui a antiga."""
    resultado = dict(existentes)
    for linha in novas:
        if linha["id"]:
            resultado[linha["id"]] = {k: str(v) for k, v in linha.items()}
    return sorted(resultado.values(), key=lambda l: l["data_hora_local"])


def gravar_csv(caminho, linhas):
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        w.writeheader()
        w.writerows(linhas)


def data_inicial(existentes, dias):
    if not existentes:
        return date.today() - timedelta(days=dias)
    ultima = max(l["data_hora_local"] for l in existentes.values())
    ultima_data = datetime.strptime(ultima[:10], "%Y-%m-%d").date()
    return ultima_data - timedelta(days=SOBREPOSICAO_DIAS)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dias", type=int, default=90, help="janela da 1a execução")
    args = parser.parse_args()

    from garminconnect import Garmin  # importado aqui para facilitar testes

    existentes = ler_csv(CSV_PATH)
    inicio = data_inicial(existentes, args.dias)
    fim = date.today()

    client = Garmin()
    client.login(TOKENSTORE)
    brutas = client.get_activities_by_date(inicio.isoformat(), fim.isoformat())

    novas = [normalizar(a) for a in brutas]
    linhas = mesclar(existentes, novas)
    gravar_csv(CSV_PATH, linhas)

    antes, depois = len(existentes), len(linhas)
    print(f"Período buscado: {inicio} a {fim}")
    print(f"Atividades recebidas: {len(brutas)} | CSV: {antes} -> {depois} linhas")


if __name__ == "__main__":
    main()
