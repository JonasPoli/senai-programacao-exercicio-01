"""
config.py — Carregamento de segredos a partir de arquivo local.

Le GEMINI_API_KEY (ou GOOGLE_API_KEY) de um arquivo .env.local na raiz do
projeto, para nao ser preciso exportar a variavel a cada terminal novo.

REGRAS DE SEGURANCA APLICADAS:
  - .env.local NUNCA e empacotado no ZIP de entrega (ver
    ferramentas/montar_entrega.py, que recusa ativamente esses nomes).
  - .env.local esta no .gitignore.
  - O que vai versionado e o MODELO .env.local.exemplo, sem chave nenhuma.
  - Uma variavel ja definida no ambiente TEM PRECEDENCIA sobre o arquivo,
    para que `$env:GEMINI_API_KEY="..."` continue funcionando e para nao
    sobrescrever silenciosamente a configuracao de quem roda em servidor.

Nao usamos python-dotenv de proposito: sao 20 linhas, e evita obrigar o
laboratorio a instalar mais um pacote.
"""

from __future__ import annotations

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

# Em ordem de prioridade. O primeiro que existir e lido.
ARQUIVOS_ENV = (".env.local", ".env")

_ja_carregado = False


def carrega_env(forcar: bool = False) -> Path | None:
    """
    Le o arquivo de ambiente e popula os.environ.

    Retorna o caminho do arquivo lido, ou None se nenhum existir.
    Idempotente: so le uma vez por processo, a menos que forcar=True.
    """
    global _ja_carregado
    if _ja_carregado and not forcar:
        return None

    for nome in ARQUIVOS_ENV:
        caminho = RAIZ / nome
        if not caminho.is_file():
            continue

        for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            chave, _, valor = linha.partition("=")
            chave = chave.strip()
            valor = valor.strip().strip('"').strip("'")
            if not chave or not valor:
                continue
            # ambiente real vence o arquivo
            os.environ.setdefault(chave, valor)

        _ja_carregado = True
        return caminho

    _ja_carregado = True
    return None


def chave_gemini() -> str | None:
    """Devolve a chave de API, carregando o .env.local se preciso."""
    carrega_env()
    return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")


def tem_chave() -> bool:
    return bool(chave_gemini())


# ---------------------------------------------------------------------------
# Diagnostico para a interface.
# ---------------------------------------------------------------------------
NOMES_CHAVE = ("GEMINI_API_KEY", "GOOGLE_API_KEY")


def _le_arquivo(caminho: Path) -> dict[str, str]:
    pares: dict[str, str] = {}
    for linha in caminho.read_text(encoding="utf-8-sig").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, _, valor = linha.partition("=")
        pares[chave.strip()] = valor.strip().strip('"').strip("'")
    return pares


def estado_chave() -> dict:
    """
    Inspeciona a configuracao SEM depender do cache, para que a interface
    reflita o arquivo como ele esta agora -- inclusive se o usuario colar a
    chave com o servidor ja rodando.

    estado:
      "ambiente"           chave veio de variavel de ambiente
      "arquivo"            chave veio de .env.local / .env
      "arquivo_sem_chave"  o arquivo existe, mas GEMINI_API_KEY esta vazia
      "sem_arquivo"        nao existe .env.local nem .env
    """
    for nome in NOMES_CHAVE:
        valor = os.environ.get(nome)
        if valor and not _veio_do_arquivo(nome, valor):
            return {"estado": "ambiente", "chave": valor, "variavel": nome,
                    "arquivo": None, "exemplo": (RAIZ / ".env.local.exemplo").exists()}

    for nome_arq in ARQUIVOS_ENV:
        caminho = RAIZ / nome_arq
        if not caminho.is_file():
            continue
        pares = _le_arquivo(caminho)
        for nome in NOMES_CHAVE:
            if pares.get(nome):
                os.environ[nome] = pares[nome]      # aplica sem exigir restart
                return {"estado": "arquivo", "chave": pares[nome], "variavel": nome,
                        "arquivo": caminho, "exemplo": True}
        return {"estado": "arquivo_sem_chave", "chave": None, "variavel": None,
                "arquivo": caminho, "exemplo": (RAIZ / ".env.local.exemplo").exists()}

    return {"estado": "sem_arquivo", "chave": None, "variavel": None,
            "arquivo": None, "exemplo": (RAIZ / ".env.local.exemplo").exists()}


def _veio_do_arquivo(nome: str, valor: str) -> bool:
    """Distingue chave exportada no shell de chave que o proprio carregador pos."""
    for nome_arq in ARQUIVOS_ENV:
        caminho = RAIZ / nome_arq
        if caminho.is_file() and _le_arquivo(caminho).get(nome) == valor:
            return True
    return False
