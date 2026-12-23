"""Mensagens prontas. Ficam no S3, para mudar o texto sem publicar código.

Se o S3 falhar ou o texto vier com erro, vale a cópia que acompanha o código.
"""
import json
import logging
import os
import time
from pathlib import Path

PADRAO = json.loads((Path(__file__).parent / "mensagens.json").read_text(encoding="utf-8"))
VALIDADE = 300  # segundos
_cache = {"ate": 0.0, "textos": PADRAO}


def _buscar():
    import boto3
    s3 = boto3.client("s3")
    return json.loads(s3.get_object(Bucket=os.environ["BUCKET_MENSAGENS"], Key="pt-BR.json")["Body"].read())


def _atuais():
    if os.environ.get("BUCKET_MENSAGENS") and time.monotonic() >= _cache["ate"]:
        _cache["ate"] = time.monotonic() + VALIDADE
        try:
            _cache["textos"] = {**PADRAO, **_buscar()}
        except Exception as e:  # a resposta ao lojista não pode depender do S3
            logging.warning(json.dumps({"evento": "mensagens_padrao", "erro": type(e).__name__}))
    return _cache["textos"]


def texto(chave, **valores):
    try:
        return _atuais()[chave].format(**valores)
    except (KeyError, ValueError, IndexError, AttributeError):
        return PADRAO[chave].format(**valores)
