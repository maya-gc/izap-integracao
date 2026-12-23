"""Cria ou atualiza o banco com os arquivos NNN_*.sql, uma vez cada.

Na AWS, depois do deploy: python banco/aplicar.py CLUSTER_ARN SEGREDO_MESTRE_ARN SEGREDO_APP_ARN
"""
import json
import os
import sys
from pathlib import Path

PASTA = Path(__file__).parent


def aplicar(consultar, senha):
    """`consultar` precisa ser do dono do banco. Tudo acontece na mesma transação."""
    if not senha.isalnum():
        raise ValueError("a senha da aplicação precisa ter só letras e números")
    if not consultar("SELECT rolname FROM pg_roles WHERE rolname = 'izap_app'"):
        consultar("CREATE ROLE izap_app LOGIN")
    consultar(f"ALTER ROLE izap_app PASSWORD '{senha}'")  # comando sem suporte a parâmetro; senha validada acima
    consultar("CREATE TABLE IF NOT EXISTS public.versao_banco (arquivo text PRIMARY KEY, em timestamptz NOT NULL DEFAULT now())")
    feitos = {x["arquivo"] for x in consultar("SELECT arquivo FROM public.versao_banco")}
    for arquivo in sorted(PASTA.glob("[0-9]*.sql")):
        if arquivo.name not in feitos:
            for passo in arquivo.read_text(encoding="utf-8").split("-- passo\n")[1:]:
                consultar(passo)
            consultar("INSERT INTO public.versao_banco (arquivo) VALUES (:arquivo)", arquivo=arquivo.name)


if __name__ == "__main__":
    import boto3
    sys.path.insert(0, str(PASTA.parent / "src"))
    from banco import data_api
    os.environ["CLUSTER_ARN"], mestre, app = sys.argv[1:4]
    segredo = json.loads(boto3.client("secretsmanager").get_secret_value(SecretId=app)["SecretString"])
    with data_api(segredo=mestre) as consultar:
        aplicar(consultar, segredo["password"])
    print("Banco atualizado.")
