"""Integração ao vivo em http://127.0.0.1:8000, mostrando cada passo. Só local e com dados fictícios.

O banco fica em .local e guarda as vendas novas. Para recomeçar, feche e apague a pasta .local.
"""
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

import ambiente as amb
from servidor import evento

import calculo
import relatorio

USUARIO = amb.EMPRESAS["distribuidora"]
CORES = {"MCP": 35, "LAMBDA": 33, "BANCO": 36, "CÓDIGO": 32, "GRAVOU": 31, "S3": 34}
EVENTOS = []


def mostrar(tipo, texto):
    EVENTOS.append({"tipo": tipo, "texto": texto})
    print(f"{time.strftime('%H:%M:%S')} \033[{CORES[tipo]}m{tipo:7}\033[0m {texto}", flush=True)


def observar(modulo, nome):
    original = getattr(modulo, nome)

    def novo(*a, **k):
        inicio = time.perf_counter()
        r = original(*a, **k)
        mostrar("CÓDIGO", f"{modulo.__name__}.{nome}() em {(time.perf_counter() - inicio) * 1000:.0f} ms")
        return r
    setattr(modulo, nome, novo)


def ver_sql(sql, linhas):
    mostrar("GRAVOU" if sql.startswith("INSERT") else "BANCO", f"{' '.join(sql.split())[:150]} -> {linhas} linha(s)")


def nova_venda(ambiente, valor):
    """Faz o papel do WhatsApp da iZap. A aplicação em si continua só lendo o banco."""
    if not 0 < valor <= 100000:
        raise ValueError("valor inválido")
    with ambiente.como_dono() as q:
        return q("INSERT INTO izap.venda SELECT e.id, 'N' || to_char(clock_timestamp(), 'YYMMDDHH24MISSMS'), c.id, e.data_referencia, CAST(:valor AS numeric), "
                 "'Pix', e.data_referencia, e.data_referencia, 'Venda feita na demonstração' FROM izap.acesso a JOIN izap.empresa e ON e.id = a.empresa_id "
                 "JOIN izap.comprador c ON c.empresa_id = e.id WHERE a.usuario = :usuario AND c.nome = 'Bar do Tonho' RETURNING codigo",
                 valor=str(valor), usuario=USUARIO)[0]


def ultimas(ambiente):
    with ambiente.como_aplicacao(silencio=True) as q:
        q("SELECT set_config('izap.usuario', :usuario, true)", usuario=USUARIO)
        return {"total": q("SELECT count(*) AS n FROM izap.venda")[0]["n"], "vendas": q(
            "SELECT v.codigo, c.nome AS cliente, CAST(v.valor AS text) AS valor, v.meio FROM izap.venda v JOIN izap.comprador c "
            "ON c.empresa_id = v.empresa_id AND c.id = v.comprador_id ORDER BY v.data DESC, v.codigo DESC LIMIT 5")}


def main():
    print("Ligando o PostgreSQL...", flush=True)
    ambiente = amb.Ambiente(Path(os.environ.get("IZAP_BANCO", amb.RAIZ / ".local")))
    ambiente.observar = ver_sql
    for nome in ("resumo_vendas", "cobrancas", "diagnostico_split", "projecao", "antes_e_depois"):
        observar(calculo, nome)
    observar(relatorio, "gerar_excel")
    invocar, guardar = amb.conector_mcp.chamar, amb.funcoes.guardar_excel

    def lambda_(nome, pedido):
        mostrar("LAMBDA", f"funcoes.{nome} iniciou")
        r = invocar(nome, pedido)
        mostrar("LAMBDA", f"funcoes.{nome} terminou")
        return r

    def s3(caminho):
        mostrar("S3", f"guardou {caminho.name} (pasta local no lugar do S3)")
        return guardar(caminho)
    amb.conector_mcp.chamar, amb.funcoes.guardar_excel = lambda_, s3

    class Porta(BaseHTTPRequestHandler):
        log_message = lambda *a: None

        def enviar(self, status, dados, tipo="application/json"):
            self.send_response(status)
            self.send_header("content-type", tipo)
            self.send_header("content-length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def do_GET(self):
            if self.path == "/local/estado":
                return self.enviar(200, json.dumps({"eventos": EVENTOS[-200:], **ultimas(ambiente)}).encode())
            arquivo = ambiente.arquivos / Path(unquote(self.path)).name
            if self.path.startswith("/local/arquivo/") and arquivo.is_file():
                return self.enviar(200, arquivo.read_bytes(), "application/octet-stream")
            self.enviar(404, b"{}")

        def do_POST(self):
            corpo = self.rfile.read(int(self.headers.get("content-length") or 0)).decode()
            if self.path == "/mcp":
                pedido = json.loads(corpo)
                mostrar("MCP", f"{pedido['method']} {pedido.get('params', {}).get('name', '')}")
                r = amb.conector_mcp.tratar(evento("POST", "/mcp", corpo, USUARIO, self.headers))
                return self.enviar(r["statusCode"], r["body"].encode())
            try:
                self.enviar(200, json.dumps(nova_venda(ambiente, float(json.loads(corpo)["valor"]))).encode())
            except (ValueError, KeyError, TypeError):
                self.enviar(400, b'{"erro": "valor invalido"}')

    print("Integração pronta em http://127.0.0.1:8000. Os passos aparecem aqui. Ctrl+C para parar.\n", flush=True)
    try:
        ThreadingHTTPServer(("127.0.0.1", 8000), Porta).serve_forever()
    except KeyboardInterrupt:
        ambiente.parar()


if __name__ == "__main__":
    main()
