"""
recuperador_lexical.py — LINHA DE BASE LEXICAL (nao otimizada).

Implementa a "correspondencia de palavras" descrita no enunciado: TF-IDF com
similaridade de cosseno sobre os tokens crus da pergunta e dos trechos.

Nao ha radicalizacao, nao ha dicionario de sinonimos, nao ha expansao de
consulta. Isso e intencional: o enunciado afirma que o baseline nao foi
otimizado, e qualquer ajuste aqui contaminaria a comparacao. A unica
normalizacao aplicada e a mesma dos dois metodos (minusculas, acentos,
stopwords), para que a diferenca medida nao seja mero efeito de codificacao.

Ponderacao: TF logaritmico x IDF suavizado, vetores normalizados em L2.
"""

from __future__ import annotations

import math
from collections import Counter

from corpus import Trecho
from texto import tokeniza


class RecuperadorLexical:
    nome = "lexical"
    descricao = "TF-IDF + cosseno sobre tokens crus (baseline nao otimizado)"

    def __init__(self, trechos: list[Trecho]) -> None:
        self.trechos = trechos
        self._tokens = [tokeniza(t.texto) for t in trechos]
        self._idf = self._calcula_idf(self._tokens)
        self._vetores = [self._vetoriza(tk) for tk in self._tokens]

    # -- construcao -------------------------------------------------------
    @staticmethod
    def _calcula_idf(docs: list[list[str]]) -> dict[str, float]:
        n = len(docs)
        freq_doc: Counter[str] = Counter()
        for tokens in docs:
            freq_doc.update(set(tokens))
        return {t: math.log((n + 1) / (df + 1)) + 1.0 for t, df in freq_doc.items()}

    def _vetoriza(self, tokens: list[str]) -> dict[str, float]:
        """TF logaritmico x IDF, normalizado em L2. Termos fora do vocabulario
        do acervo sao descartados (nao ha com o que casar)."""
        tf = Counter(tokens)
        vetor = {
            termo: (1.0 + math.log(qtd)) * self._idf[termo]
            for termo, qtd in tf.items()
            if termo in self._idf
        }
        norma = math.sqrt(sum(v * v for v in vetor.values()))
        if norma:
            vetor = {k: v / norma for k, v in vetor.items()}
        return vetor

    # -- consulta ---------------------------------------------------------
    def busca(self, pergunta: str, k: int = 3) -> list[tuple[Trecho, float]]:
        consulta = self._vetoriza(tokeniza(pergunta))
        pontuados = []
        for trecho, vetor in zip(self.trechos, self._vetores):
            # cosseno: ambos ja estao normalizados -> basta o produto interno
            score = sum(peso * vetor.get(termo, 0.0) for termo, peso in consulta.items())
            pontuados.append((trecho, score))
        # desempate estavel pelo ID, para a execucao ser reprodutivel
        pontuados.sort(key=lambda par: (-par[1], par[0].id_trecho))
        return pontuados[:k]
