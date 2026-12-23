"""Servidor MCP local, para testar com o Claude ou o ChatGPT sem a AWS. Só para dados fictícios: não tem login.

python local/servidor.py [distribuidora|clinica]   ->  http://127.0.0.1:8000/mcp
"""
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from uuid import uuid4

from ambiente import EMPRESAS, RAIZ, Ambiente, conector_mcp


def evento(metodo, caminho, corpo, usuario, cabecalhos=None):
    """Imita o que o API Gateway entrega ao conector depois de conferir o login."""
    return {"headers": dict(cabecalhos or {}), "body": corpo, "isBase64Encoded": False,
            "requestContext": {"http": {"method": metodo, "path": caminho}, "requestId": str(uuid4()), "domainName": "127.0.0.1",
                               "authorizer": {"jwt": {"claims": {"sub": usuario}}}}}


def criar(usuario, porta=8000):
    class Porta(BaseHTTPRequestHandler):
        def responder(self):
            if self.path != "/mcp":
                return self.send_error(404)
            corpo = self.rfile.read(min(int(self.headers.get("content-length") or 0), 1_000_000)).decode("utf-8", "replace")
            r = conector_mcp.tratar(evento(self.command, self.path, corpo, usuario, self.headers))
            dados = r["body"].encode()
            self.send_response(r["statusCode"])
            for k, v in {**r["headers"], "content-length": str(len(dados))}.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(dados)
        do_GET = do_POST = do_DELETE = responder
        log_message = lambda *a: None
    return HTTPServer(("127.0.0.1", porta), Porta)


if __name__ == "__main__":
    empresa = sys.argv[1] if len(sys.argv) > 1 else "distribuidora"
    ambiente = Ambiente(RAIZ / ".local")
    print(f"{empresa}: http://127.0.0.1:8000/mcp  (Ctrl+C para parar)")
    try:
        criar(EMPRESAS[empresa]).serve_forever()
    except KeyboardInterrupt:
        ambiente.parar()
