"""As funções Lambda da iZap: uma por ferramenta. Só o conector (conector_mcp.py) pode chamá-las.

Evento: {"usuario": "id do login", "argumentos": {...}, "correlacao": "id do pedido"}
"""
import json
import logging
import os
import tempfile
import time
import uuid
from pathlib import Path

import banco
from ferramentas import executar

logging.getLogger().setLevel(logging.INFO)
VALIDADE_LINK = 600  # segundos
abrir_banco = banco.data_api


def guardar_excel(caminho):
    """Envia o Excel ao S3 e devolve um link temporário."""
    import boto3
    from botocore.config import Config
    s3, balde = boto3.client("s3", config=Config(signature_version="s3v4")), os.environ["BUCKET_RELATORIOS"]
    chave = f"{uuid.uuid4()}/{caminho.name}"
    s3.upload_file(str(caminho), balde, chave)
    return s3.generate_presigned_url("get_object", Params={"Bucket": balde, "Key": chave}, ExpiresIn=VALIDADE_LINK)


def servico(nome):
    def tratar(evento, contexto=None):
        inicio, registro = time.monotonic(), {"servico": nome, "correlacao": evento.get("correlacao"), "resultado": "falha"}
        try:
            with abrir_banco() as consultar:
                dados = banco.carregar(consultar, evento["usuario"])
            with tempfile.TemporaryDirectory() as pasta:
                r = executar(nome, evento.get("argumentos"), dados, pasta)
                if "arquivo" in r:
                    caminho = Path(r["arquivo"])
                    r = {**r, "arquivo": caminho.name, "link": guardar_excel(caminho), "link_vale_minutos": VALIDADE_LINK // 60}
            registro["resultado"] = "recusado" if "erro" in r else "ok"
            return r
        except PermissionError:
            registro["resultado"] = "sem_acesso"
            return {"erro": "Seu usuário ainda não está ligado a uma empresa."}
        finally:  # o registro não leva nome, valor nem mensagem de cliente
            logging.info(json.dumps({**registro, "ms": round((time.monotonic() - inicio) * 1000)}))
    return tratar


antes_e_depois = servico("antes_e_depois")
resumo_vendas = servico("resumo_vendas")
cobrancas_em_atraso = servico("cobrancas_em_atraso")
gerar_relatorio_excel = servico("gerar_relatorio_excel")
