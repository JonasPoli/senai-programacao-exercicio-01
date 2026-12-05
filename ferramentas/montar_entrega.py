# -*- coding: utf-8 -*-
"""
montar_entrega.py — Gera o ZIP de entrega.

Monta ENTREGA_RAG_Semantico.zip com codigo, dependencias, instrucoes, CSVs de
resultado, gabarito do grupo e relatorio.

TRAVA DE SEGURANCA: o enunciado proibe entregar chaves de API. Este script
recusa qualquer arquivo com nome de segredo e, alem disso, VARRE o conteudo de
todo arquivo de texto atras de algo que pareca uma chave. Se achar, ele ABORTA
sem gerar o ZIP, em vez de avisar e seguir.

Uso:  python ferramentas/montar_entrega.py
"""

from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "ENTREGA_RAG_Semantico.zip"

PASTAS = ["src", "dados", "resultados", "ferramentas", "docs"]
ARQUIVOS = [
    "README.md",
    "RELATORIO_TECNICO.md",
    "RELATORIO_TECNICO.docx",
    "PESQUISA_TECNOLOGICA.md",
    "REGISTRO_USO_IA.md",
    "requirements.txt",
    "app_streamlit.py",
    ".env.local.exemplo",
]

# Nomes que jamais podem entrar no pacote.
NOMES_PROIBIDOS = {".env", ".env.local", ".env.production", "secrets.json", "credentials.json"}
SUFIXOS_PROIBIDOS = {".key", ".pem", ".p12", ".pfx"}
SUFIXOS_IGNORADOS = {".zip", ".pyc"}

# Padroes que denunciam uma chave colada em arquivo.
PADROES_SEGREDO = [
    re.compile(r"AIza[0-9A-Za-z_\-]{30,}"),                       # Google API key
    re.compile(r"\bsk-[A-Za-z0-9]{20,}"),                         # OpenAI
    re.compile(r"(?i)\b(api[_-]?key|token|secret)\s*[:=]\s*[\"']?[A-Za-z0-9_\-]{20,}"),
]
EXTENSOES_TEXTO = {".py", ".md", ".txt", ".csv", ".json", ".yml", ".yaml", ".cfg", ".ini", ".exemplo"}


def e_proibido(caminho: Path) -> bool:
    return caminho.name in NOMES_PROIBIDOS or caminho.suffix.lower() in SUFIXOS_PROIBIDOS


def varre_segredo(caminho: Path) -> list[str]:
    """Devolve as ocorrencias suspeitas encontradas no arquivo."""
    if caminho.suffix.lower() not in EXTENSOES_TEXTO:
        return []
    try:
        texto = caminho.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    achados = []
    for padrao in PADROES_SEGREDO:
        for m in padrao.finditer(texto):
            trecho = m.group(0)
            # o proprio arquivo de padroes e os exemplos vazios nao contam
            if caminho.name == "montar_entrega.py" or trecho.rstrip("=").endswith(("=", ":")):
                continue
            achados.append(f"{caminho.relative_to(RAIZ)}: {trecho[:18]}...")
    return achados


def coleta() -> list[Path]:
    itens: list[Path] = []
    for nome in ARQUIVOS:
        p = RAIZ / nome
        if p.is_file() and not e_proibido(p):
            itens.append(p)
    for pasta in PASTAS:
        for p in sorted((RAIZ / pasta).rglob("*")):
            if not p.is_file():
                continue
            if "__pycache__" in p.parts or p.suffix.lower() in SUFIXOS_IGNORADOS:
                continue
            if e_proibido(p):
                print(f"  recusado (nome de segredo): {p.relative_to(RAIZ)}")
                continue
            itens.append(p)
    return itens


def main() -> int:
    itens = coleta()

    suspeitos = [s for p in itens for s in varre_segredo(p)]
    if suspeitos:
        print("\nABORTADO: possivel chave de API encontrada no conteudo dos arquivos.")
        for s in suspeitos:
            print(f"  {s}")
        print("\nRemova a chave e rode de novo. O ZIP NAO foi gerado.")
        return 1

    if DESTINO.exists():
        DESTINO.unlink()
    with zipfile.ZipFile(DESTINO, "w", zipfile.ZIP_DEFLATED) as z:
        for p in itens:
            z.write(p, p.relative_to(RAIZ).as_posix())

    kb = DESTINO.stat().st_size / 1024
    print(f"\nZIP gerado: {DESTINO.name}  ({kb:.0f} KB, {len(itens)} arquivos)")
    print("Varredura de segredos: nada encontrado.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
