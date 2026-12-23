"""Conexão com a IA. Os três modos usam as mesmas ferramentas.

- claude: API da Anthropic (precisa da variável ANTHROPIC_API_KEY)
- ollama: modelo local, como o Qwen 2.5 de 3B
- demo:   sem IA; respostas prontas por palavra-chave, para apresentar sem internet
"""
import json
import os
import re
import unicodedata
from pathlib import Path

import requests

from ferramentas import FERRAMENTAS, executar


def carregar_env(caminho=Path(__file__).parent / ".env"):
    """Lê CHAVE=valor do arquivo .env, sem trocar o que já existe no sistema."""
    if caminho.exists():
        for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
            chave, igual, valor = linha.partition("=")
            if igual and not linha.lstrip().startswith("#") and valor.strip():
                os.environ.setdefault(chave.strip(), valor.strip().strip("\"'"))


carregar_env()
MODELO_CLAUDE = "claude-haiku-5-5"
MODELO_OLLAMA = "qwen2.5:3b"
OLLAMA = os.environ.get("OLLAMA_URL", "http://localhost:11434")
MAX_RODADAS = 6

INSTRUCOES = """Você é o assistente da iZap e conversa com um lojista ocupado.
- Todo número vem de uma ferramenta. Nunca calcule nem invente.
- O quadro com os números já aparece na tela. Não repita a tabela: diga em até 2 frases curtas o que ela significa.
- Pergunta sobre split, imposto, caixa ou diagnóstico: use só antes_e_depois.
- Gere o Excel apenas quando pedirem detalhes, relatório ou planilha.
- Não use termos técnicos sem explicar. Não recomende regime tributário nem empréstimo; isso é com o contador.
- Fora de vendas, caixa, cobrança e split, diga o que você consegue fazer."""


def _esquema(parametros):
    return {"type": "object", "properties": parametros, "required": []}


def modelos_locais():
    """Modelos já baixados no Ollama. Lista vazia se ele não estiver aberto."""
    try:
        return [m["name"] for m in requests.get(f"{OLLAMA}/api/tags", timeout=2).json()["models"]]
    except (requests.RequestException, ValueError, KeyError):
        return []


def escolher_modo(modelo=None):
    if os.environ.get("ANTHROPIC_API_KEY") and not (modelo and ":" in modelo):
        return "claude"
    return "ollama" if (modelo or MODELO_OLLAMA) in modelos_locais() else "demo"


class Assistente:
    def __init__(self, empresa, modo="auto", modelo=None, pasta=None, ao_chamar=lambda nome, args: None,
                 ao_concluir=lambda nome, resultado: None):
        self.empresa, self.pasta, self.ao_chamar, self.ao_concluir = empresa, pasta, ao_chamar, ao_concluir
        self.modo = escolher_modo(modelo) if modo == "auto" else modo
        self.modelo = modelo or {"claude": MODELO_CLAUDE, "ollama": MODELO_OLLAMA}.get(self.modo, "sem IA")
        self.historico = []
        if self.modo == "claude":
            import anthropic
            self.cliente = anthropic.Anthropic()

    def trocar_empresa(self, empresa):
        self.empresa, self.historico = empresa, []

    def _chamar(self, nome, args):
        self.ao_chamar(nome, args or {})
        resultado = executar(nome, args, self.empresa, self.pasta)
        self.ao_concluir(nome, resultado)
        return resultado

    def perguntar(self, texto):
        antes = len(self.historico)
        try:
            return {"claude": self._claude, "ollama": self._ollama, "demo": self._demo}[self.modo](texto)
        except Exception:
            del self.historico[antes:]  # não deixa a conversa pela metade
            raise

    def _claude(self, texto):
        ferramentas = [{"name": n, "description": d, "input_schema": _esquema(p)} for n, (_, d, p) in FERRAMENTAS.items()]
        self.historico.append({"role": "user", "content": texto})
        for _ in range(MAX_RODADAS):
            r = self.cliente.messages.create(model=self.modelo, max_tokens=2000, system=INSTRUCOES,
                                             tools=ferramentas, messages=self.historico)
            self.historico.append({"role": "assistant", "content": r.content})
            if r.stop_reason != "tool_use":
                return "\n".join(b.text for b in r.content if b.type == "text")
            self.historico.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": b.id,
                 "content": json.dumps(self._chamar(b.name, b.input), ensure_ascii=False)}
                for b in r.content if b.type == "tool_use"]})
        raise RuntimeError("A IA chamou ferramentas demais sem concluir. Tente uma pergunta mais direta.")

    def _ollama(self, texto):
        ferramentas = [{"type": "function", "function": {"name": n, "description": d, "parameters": _esquema(p)}}
                       for n, (_, d, p) in FERRAMENTAS.items()]
        self.historico.append({"role": "user", "content": texto})
        for _ in range(MAX_RODADAS):
            r = requests.post(f"{OLLAMA}/api/chat", timeout=300, json={
                "model": self.modelo, "stream": False, "tools": ferramentas,
                "options": {"temperature": 0, "num_ctx": 8192},
                "messages": [{"role": "system", "content": INSTRUCOES}, *self.historico]})
            if r.status_code == 404:
                raise RuntimeError(f"Modelo não encontrado. Rode: ollama pull {self.modelo}")
            r.raise_for_status()
            msg = r.json()["message"]
            self.historico.append(msg)
            if not msg.get("tool_calls"):
                return re.sub(r"<think>.*?</think>", "", msg.get("content", ""), flags=re.S).strip()
            for c in msg["tool_calls"]:
                f = c["function"]
                self.historico.append({"role": "tool", "tool_name": f["name"],
                                       "content": json.dumps(self._chamar(f["name"], f.get("arguments")), ensure_ascii=False)})
        raise RuntimeError("A IA chamou ferramentas demais sem concluir. Tente uma pergunta mais direta.")

    def _demo(self, texto):
        t = unicodedata.normalize("NFD", texto.lower()).encode("ascii", "ignore").decode()
        tem = lambda *ps: any(p in t for p in ps)
        frases = []
        if tem("venda", "vendi", "fatur"):
            self._chamar("resumo_vendas", {})
            frases.append("Quer ver como o split muda o seu caixa?")
        if tem("split", "imposto", "reforma", "diagnostico", "caixa", "giro", "projec", "antes", "depois"):
            r = self._chamar("antes_e_depois", {})
            frases = ["Se quiser os detalhes para o contador, peça o Excel." if r["split_afeta"] == "sim"
                      else "Você pode seguir como está por enquanto."]
        if tem("cobr", "atras", "devendo", "deve"):
            self._chamar("cobrancas_em_atraso", {})
            frases = ["Comece pelo maior valor. Você decide se envia a mensagem."]
        if tem("relatorio", "excel", "planilha", "detalhe"):
            m = re.search(r"(\d+)\s*semanas", t)
            r = self._chamar("gerar_relatorio_excel", {"semanas": int(m[1])} if m else {})
            frases = ["Feche o Excel, se estiver aberto, e tente de novo." if "erro" in r else "Pode mandar esse arquivo para o seu contador."]
        return " ".join(frases) or "Posso mostrar o antes e depois do split, suas vendas, quem está devendo ou gerar o Excel."
