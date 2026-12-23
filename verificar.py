"""Roda todas as verificações ao mesmo tempo e guarda as medidas em docs/medidas.csv.

.venv\\Scripts\\python.exe verificar.py
"""
import csv
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).parent
PY = [sys.executable, "-m"]
TESTAR = [*PY, "coverage", "run", "-p", "--source=src,banco", "testes.py"]
TAREFAS = {
    "testes": [*TESTAR, "Contas", "Seguranca", "Conector", "Aws"],
    "codigo": [*PY, "ruff", "check", "--select", "E9,F,B,S", "--ignore", "S101,S608,B023,B905", "--per-file-ignores", "local/*:S", "src", "banco", "local"],
    "seguranca": [*PY, "bandit", "-q", "-r", "src", "banco", "-s", "B608"],
    "dependencias": [*PY, "pip_audit", "-r", "src/requirements.txt", "--progress-spinner", "off"],
    "infraestrutura": [str(Path(sys.executable).with_name("cfn-lint")), "infra/template.yaml"],
}


def rodar(item):
    inicio = time.monotonic()
    r = subprocess.run(item[1], cwd=RAIZ, capture_output=True, encoding="utf-8", errors="replace")
    return item[0], r.returncode == 0, time.monotonic() - inicio, r.stdout + r.stderr


if __name__ == "__main__":
    inicio = time.monotonic()
    with ThreadPoolExecutor() as fila:
        resultados = list(fila.map(rodar, TAREFAS.items()))
    resultados.append(rodar(("desempenho", [sys.executable, "testes.py", "Desempenho"])))  # sozinho, para a medida valer
    subprocess.run([*PY, "coverage", "combine", "-q"], cwd=RAIZ, capture_output=True)
    cobertura = subprocess.run([*PY, "coverage", "report", "--format=total"], cwd=RAIZ, capture_output=True, encoding="utf-8").stdout.strip()
    for nome, ok, segundos, saida in resultados:
        print(f"{'ok   ' if ok else 'FALHA'} {nome} ({segundos:.0f}s)")
        if not ok:
            print(saida[-3000:])
    testes = sum(int(n) for _, _, _, saida in resultados for n in re.findall(r"^Ran (\d+) test", saida, re.M))
    falhas = [nome for nome, ok, *_ in resultados if not ok]
    print(f"{testes} testes, {cobertura}% do código coberto, {time.monotonic() - inicio:.0f}s")
    medidas = RAIZ / "docs" / "medidas.csv"
    novo = not medidas.exists()
    with open(medidas, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        if novo:
            w.writerow(["quando", "testes", "cobertura_pct", "verificacoes_com_falha", "excel_10_mil_vendas_s"])
        w.writerow([f"{datetime.now():%Y-%m-%d %H:%M}", testes, cobertura, " ".join(falhas) or "nenhuma", re.search(r"excel_10_mil=([\d.]+)", resultados[-1][3])[1]])
    sys.exit(bool(falhas))
