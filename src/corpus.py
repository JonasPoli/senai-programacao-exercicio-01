"""
corpus.py — Leitura do acervo e montagem do catalogo de trechos.

O acervo tem dois niveis de granularidade, e o projeto usa os dois de forma
deliberada:

  1. TRECHOS DE REFERENCIA (unidade de recuperacao)
     Os blocos "PASSAGEM DE REFERENCIA [XXX-00]" dos manuais completos.
     Sao 18 trechos com identificador estavel. SOMENTE eles sao ranqueados e
     devolvidos ao usuario -- e isso que garante a rastreabilidade exigida
     pela politica documental [MAN-01].

  2. PARAGRAFOS DE CONTEXTO (apenas para treinar o espaco semantico)
     O restante do texto corrido dos manuais. Esses paragrafos nao aparecem
     nos resultados, mas sao essenciais: e neles que o acervo registra as
     parafrases usadas pelos funcionarios ("trepidacao, tremor e vibracao";
     "barulho estranho, som incomum e ruido atipico"; "sistema de oleo").
     Ao decompor a matriz termo-documento sobre esse conjunto maior, o
     recuperador semantico aprende as pontes entre o vocabulario da pergunta
     e o vocabulario do manual.

Decisao registrada: os arquivos de 'doc-Simplificados' contem apenas os 18
trechos, sem o texto de contexto. Usamos 'documentos/' como fonte e validamos
que o conjunto de IDs extraido coincide com o dos simplificados.
"""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, asdict
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DIR_COMPLETOS = RAIZ / "docs" / "documentos" / "documentos"
DIR_SIMPLES = RAIZ / "docs" / "doc-Simplificados" / "doc-Simplificados"
DIR_DADOS = RAIZ / "dados"

_RE_PASSAGEM = re.compile(r"^PASSAGEM DE REFER[EÊ]NCIA\s*\[([A-Z]+-\d+)\]\s*(.*)$", re.S)
_RE_SIMPLES = re.compile(r"^\[([A-Z]+-\d+)\]\s*(.*)$", re.S)
_RE_COD_DOC = re.compile(r"C[oó]digo documental:\s*(\S+)")


@dataclass(frozen=True)
class Trecho:
    """Unidade recuperavel, com rastreabilidade completa."""
    id_trecho: str
    documento: str        # nome do arquivo de origem
    codigo_documental: str
    texto: str


@dataclass(frozen=True)
class Contexto:
    """Paragrafo usado apenas para aprender o espaco semantico."""
    documento: str
    texto: str


def _blocos(caminho: Path) -> list[str]:
    bruto = caminho.read_text(encoding="utf-8")
    return [b.strip() for b in re.split(r"\n\s*\n", bruto) if b.strip()]


def carrega_acervo() -> tuple[list[Trecho], list[Contexto]]:
    """Le os manuais completos e separa trechos de referencia e contexto."""
    if not DIR_COMPLETOS.is_dir():
        raise FileNotFoundError(f"Pasta de documentos nao encontrada: {DIR_COMPLETOS}")

    trechos: list[Trecho] = []
    contextos: list[Contexto] = []

    for caminho in sorted(DIR_COMPLETOS.glob("*.txt")):
        texto_arquivo = caminho.read_text(encoding="utf-8")
        m = _RE_COD_DOC.search(texto_arquivo)
        codigo_doc = m.group(1) if m else "(nao informado)"

        for bloco in _blocos(caminho):
            achado = _RE_PASSAGEM.match(bloco)
            if achado:
                id_trecho, corpo = achado.group(1), achado.group(2)
                trechos.append(
                    Trecho(
                        id_trecho=id_trecho,
                        documento=caminho.name,
                        codigo_documental=codigo_doc,
                        texto=" ".join(corpo.split()),
                    )
                )
            else:
                # Cabecalhos, avisos e separadores nao ajudam o espaco semantico.
                if bloco.startswith("AVISO:") or set(bloco) <= set("=- \n"):
                    continue
                limpo = " ".join(bloco.split())
                if len(limpo) < 60:
                    continue
                contextos.append(Contexto(documento=caminho.name, texto=limpo))

    _valida_contra_simplificados(trechos)
    return trechos, contextos


def _valida_contra_simplificados(trechos: list[Trecho]) -> None:
    """Confere que os IDs extraidos batem com a versao simplificada do acervo."""
    if not DIR_SIMPLES.is_dir():
        return
    ids_simples: set[str] = set()
    for caminho in DIR_SIMPLES.glob("*.txt"):
        for bloco in _blocos(caminho):
            achado = _RE_SIMPLES.match(bloco)
            if achado:
                ids_simples.add(achado.group(1))
    ids_completos = {t.id_trecho for t in trechos}
    if ids_simples and ids_simples != ids_completos:
        faltando = sorted(ids_simples - ids_completos)
        sobrando = sorted(ids_completos - ids_simples)
        raise ValueError(
            "Catalogo divergente entre 'documentos' e 'doc-Simplificados'. "
            f"Faltando={faltando} Sobrando={sobrando}"
        )


def carrega_perguntas() -> list[dict[str, str]]:
    """Le o CSV de perguntas de teste (tem BOM: utf-8-sig)."""
    caminho = RAIZ / "docs" / "perguntas_teste.csv"
    with caminho.open(encoding="utf-8-sig", newline="") as fh:
        return [
            {k: (v or "").strip() for k, v in linha.items()}
            for linha in csv.DictReader(fh)
        ]


def carrega_referencia() -> dict[str, dict]:
    """
    Le o gabarito de relevancia do grupo.

    Retorna {id_pergunta: {"relevantes": [...], "sem_evidencia": bool,
                           "justificativa": str}}
    """
    caminho = DIR_DADOS / "referencia_relevancia.csv"
    if not caminho.exists():
        raise FileNotFoundError(
            f"Gabarito ausente: {caminho}. Ele deve ser preenchido ANTES de "
            "executar os recuperadores (protocolo experimental)."
        )
    ref: dict[str, dict] = {}
    with caminho.open(encoding="utf-8-sig", newline="") as fh:
        for linha in csv.DictReader(fh):
            ids = [x.strip() for x in linha["trechos_relevantes"].split(";") if x.strip()]
            ref[linha["id_pergunta"].strip()] = {
                "relevantes": ids,
                "sem_evidencia": linha["sem_evidencia"].strip().lower() == "sim",
                "justificativa": linha["justificativa"].strip(),
            }
    return ref


def exporta_catalogo(trechos: list[Trecho]) -> Path:
    """Grava dados/trechos.csv — o catalogo de trechos com IDs."""
    DIR_DADOS.mkdir(exist_ok=True)
    destino = DIR_DADOS / "trechos.csv"
    with destino.open("w", encoding="utf-8-sig", newline="") as fh:
        escritor = csv.DictWriter(
            fh, fieldnames=["id_trecho", "documento", "codigo_documental", "texto"]
        )
        escritor.writeheader()
        for t in trechos:
            escritor.writerow(asdict(t))
    return destino


if __name__ == "__main__":
    trechos, contextos = carrega_acervo()
    destino = exporta_catalogo(trechos)
    print(f"Trechos de referencia : {len(trechos)}")
    print(f"Paragrafos de contexto: {len(contextos)}")
    print(f"Perguntas de teste    : {len(carrega_perguntas())}")
    print(f"Catalogo gravado em   : {destino}")
    for t in trechos:
        print(f"  [{t.id_trecho}] {t.documento:28s} {t.texto[:70]}...")
