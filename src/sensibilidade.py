"""
sensibilidade.py — Diagnostico de honestidade experimental.

Dois diagnosticos que o relatorio exige para nao vender o resultado como
melhor do que ele e:

A) SENSIBILIDADE A k
   O recuperador semantico tem um hiperparametro (a dimensao latente, derivada
   de ENERGIA_ALVO). Este script roda a avaliacao em varias configuracoes e
   mostra a faixa de desempenho, deixando explicito quanto do resultado
   depende dessa escolha.

B) ABLACAO DO PRE-PROCESSAMENTO
   O baseline usa tokens crus; o semantico usa radicais + n-gramas. Parte do
   ganho poderia vir so do pre-processamento, e nao da semantica. Rodamos um
   "lexical + radicalizacao" (TF-IDF sem SVD, mas com os mesmos radicais) para
   separar os dois efeitos.

Uso:  python src/sensibilidade.py
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import recuperador_semantico as rs
from avaliador import avalia
from corpus import carrega_acervo, carrega_perguntas, carrega_referencia
from executar_comparacao import executa_metodo, grava_csv
from recuperador_lexical import RecuperadorLexical
from recuperador_semantico import RecuperadorSemantico
from texto import tokeniza_radical

RAIZ = Path(__file__).resolve().parent.parent
K = 3


class LexicalComRadical(RecuperadorLexical):
    """Ablacao: TF-IDF lexical, mas com radicais e n-gramas (sem SVD)."""

    nome = "lexical_radicalizado"
    descricao = "TF-IDF + cosseno sobre radicais e n-gramas (ablacao, sem SVD)"

    def __init__(self, trechos):
        self.trechos = trechos
        self._tokens = [RecuperadorSemantico._caracteristicas(t.texto) for t in trechos]
        self._idf = self._calcula_idf(self._tokens)
        self._vetores = [self._vetoriza(tk) for tk in self._tokens]

    def busca(self, pergunta, k=3):
        consulta = self._vetoriza(RecuperadorSemantico._caracteristicas(pergunta))
        pontuados = [
            (t, sum(p * v.get(termo, 0.0) for termo, p in consulta.items()))
            for t, v in zip(self.trechos, self._vetores)
        ]
        pontuados.sort(key=lambda par: (-par[1], par[0].id_trecho))
        return pontuados[:k]


def main() -> None:
    trechos, contextos = carrega_acervo()
    perguntas = carrega_perguntas()
    referencia = carrega_referencia()

    print("=" * 74)
    print("A) SENSIBILIDADE DO RECUPERADOR SEMANTICO A ENERGIA_ALVO / k")
    print("=" * 74)
    print(f"{'energia':>9}{'k latente':>12}{'Recall@3':>11}{'Precisao@1':>13}{'MRR':>9}")

    linhas = []
    energia_original = rs.ENERGIA_ALVO
    for energia in (0.50, 0.60, 0.70, 0.80, 0.90, 0.95):
        rs.ENERGIA_ALVO = energia
        sem = RecuperadorSemantico(trechos, contextos)
        met = avalia(executa_metodo(sem, perguntas, referencia, K), K)
        marca = "  <- usado" if abs(energia - energia_original) < 1e-9 else ""
        print(f"{energia:>9.2f}{sem.k:>12}{met['recall_em_k']:>11}"
              f"{met['precisao_em_1']:>13}{met['mrr']:>9}{marca}")
        linhas.append({
            "experimento": "sensibilidade_k",
            "configuracao": f"energia={energia:.2f}",
            "k_latente": sem.k,
            "recall_em_3": met["recall_em_k"],
            "precisao_em_1": met["precisao_em_1"],
            "mrr": met["mrr"],
            "usado_no_experimento": "sim" if abs(energia - energia_original) < 1e-9 else "nao",
        })
    rs.ENERGIA_ALVO = energia_original

    print("\n" + "=" * 74)
    print("B) ABLACAO — DE ONDE VEM O GANHO?")
    print("=" * 74)
    print(f"{'Metodo':<46}{'Recall@3':>10}{'Prec@1':>9}{'MRR':>9}")

    for recuperador in (
        RecuperadorLexical(trechos),
        LexicalComRadical(trechos),
        RecuperadorSemantico(trechos, contextos),
    ):
        met = avalia(executa_metodo(recuperador, perguntas, referencia, K), K)
        print(f"{recuperador.descricao[:44]:<46}{met['recall_em_k']:>10}"
              f"{met['precisao_em_1']:>9}{met['mrr']:>9}")
        linhas.append({
            "experimento": "ablacao",
            "configuracao": recuperador.nome,
            "k_latente": getattr(recuperador, "k", ""),
            "recall_em_3": met["recall_em_k"],
            "precisao_em_1": met["precisao_em_1"],
            "mrr": met["mrr"],
            "usado_no_experimento": "sim" if recuperador.nome in ("lexical", "semantico") else "nao",
        })

    destino = RAIZ / "resultados" / "diagnostico_sensibilidade.csv"
    grava_csv(destino, linhas)
    print(f"\nCSV gravado em: {destino}")
    print("\nLeitura: a diferenca entre 'lexical' e 'lexical_radicalizado' e o efeito")
    print("do pre-processamento; a diferenca entre 'lexical_radicalizado' e")
    print("'semantico' e o efeito da projecao semantica (SVD) propriamente dita.")


if __name__ == "__main__":
    main()
