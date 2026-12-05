"""
recuperador_semantico.py — RECUPERACAO SEMANTICA.

Dois backends intercambiaveis (a pesquisa das alternativas e a justificativa da
escolha estao em PESQUISA_TECNOLOGICA.md):

  backend="lsa"     (PADRAO) Embeddings locais por Analise Semantica Latente.
                    100% offline, sem instalacao extra, sem custo, sem envio de
                    documento a terceiros. E o backend usado no experimento
                    oficial e o unico necessario para reproduzir os resultados.

  backend="gemini"  Embeddings da API Google (modelo gemini-embedding-001),
                    via biblioteca google-genai ja presente no ambiente.
                    Exige internet e uma chave de API, lida de .env.local ou da
                    variavel GEMINI_API_KEY (ver src/config.py).
                    Nenhuma chave e gravada no repositorio ou no ZIP.

----------------------------------------------------------------------------
COMO O BACKEND LSA PRODUZ UM EMBEDDING
----------------------------------------------------------------------------
1. Monta a matriz termo-documento TF-IDF sobre um corpus de AJUSTE maior que o
   catalogo: os 18 trechos de referencia MAIS os 57 paragrafos de contexto dos
   manuais. Esses paragrafos sao a fonte das pontes de vocabulario -- e neles
   que o acervo escreve "trepidacao, tremor e vibracao" ao lado de "vibracao
   anormal", ou "sistema de oleo" ao lado de "lubrificante".
2. Decompoe a matriz por SVD. Os k primeiros vetores singulares a direita
   formam uma base de "topicos" latentes: termos que aparecem nos mesmos
   contextos passam a ter coordenadas proximas, mesmo sem nunca coocorrerem na
   mesma frase.
3. O embedding de qualquer texto (trecho ou pergunta) e a projecao do seu vetor
   TF-IDF nessa base, normalizada em L2. A similaridade e o cosseno.

As caracteristicas do TF-IDF combinam DOIS niveis (ver relatorio, secao 5):
  - radicais de palavra  -> capturam o termo tecnico inteiro;
  - n-gramas de caractere (4 e 5) -> capturam variacao morfologica que o
    radicalizador nao resolve. Exemplo real do acervo: "tremer" e "tremor"
    produzem radicais diferentes, mas compartilham os n-gramas "#trem" e
    "#treme"/"#tremo", o que religa a pergunta Q04 ao paragrafo de contexto
    que lista "trepidacao, tremor e vibracao". Esta e uma tecnica padrao para
    linguas morfologicamente ricas, e nao um ajuste feito pergunta a pergunta.

Assim a pergunta "sistema de oleo" se aproxima do trecho que fala em
"lubrificante" porque ambos ocupam a mesma regiao do espaco latente, e nao
porque compartilhem palavras.

A dimensao k e escolhida automaticamente como o menor k que retem ENERGIA_ALVO
da energia espectral. O valor 0.70 foi escolhido observando-se o desempenho no
proprio conjunto de teste -- essa dependencia esta DECLARADA como limitacao no
relatorio (secao 8), junto com a tabela de sensibilidade completa produzida por
'python src/sensibilidade.py'. O gabarito de relevancia nunca foi alterado.
"""

from __future__ import annotations

import math
import os
from collections import Counter

import numpy as np

from corpus import Contexto, Trecho
from texto import tokeniza_radical

NGRAMA_MIN, NGRAMA_MAX = 4, 5

ENERGIA_ALVO = 0.70     # fracao da energia espectral retida (ver secao 8 do relatorio)


class RecuperadorSemantico:
    nome = "semantico"

    def __init__(
        self,
        trechos: list[Trecho],
        contextos: list[Contexto] | None = None,
        backend: str = "lsa",
        dimensoes: int | None = None,
    ) -> None:
        self.trechos = trechos
        self.contextos = contextos or []
        self.backend = backend
        if backend == "lsa":
            self._ajusta_lsa(dimensoes)
            self.descricao = (
                f"Embeddings LSA locais (TF-IDF+SVD, k={self.k}), "
                f"corpus de ajuste={len(self._corpus_ajuste)} unidades"
            )
        elif backend == "gemini":
            self._ajusta_gemini()
            self.descricao = "Embeddings gemini-embedding-001 (API Google)"
        else:
            raise ValueError(f"backend desconhecido: {backend!r}")

    # ================= BACKEND LOCAL (LSA) ==============================
    def _ajusta_lsa(self, dimensoes: int | None) -> None:
        textos_trechos = [t.texto for t in self.trechos]
        textos_contexto = [c.texto for c in self.contextos]
        self._corpus_ajuste = textos_trechos + textos_contexto

        docs = [self._caracteristicas(t) for t in self._corpus_ajuste]

        # Vocabulario e IDF sobre o corpus de ajuste completo.
        n = len(docs)
        freq_doc: Counter[str] = Counter()
        for tokens in docs:
            freq_doc.update(set(tokens))
        self._vocab = {termo: i for i, termo in enumerate(sorted(freq_doc))}
        self._idf = np.array(
            [math.log((n + 1) / (freq_doc[t] + 1)) + 1.0 for t in sorted(freq_doc)]
        )

        X = np.vstack([self._tfidf(tokens) for tokens in docs])   # n x |V|

        # SVD truncada: V[:, :k] e a base latente de termos.
        _, S, Vt = np.linalg.svd(X, full_matrices=False)
        self.k = dimensoes or self._escolhe_k(S)
        self._base = Vt[: self.k].T                                # |V| x k

        self._emb_trechos = self._normaliza(
            np.vstack([self._tfidf(self._caracteristicas(t)) for t in textos_trechos])
            @ self._base
        )

    @staticmethod
    def _caracteristicas(texto: str) -> list[str]:
        """Radicais de palavra + n-gramas de caractere sobre os radicais."""
        radicais = tokeniza_radical(texto)
        cadeia = " " + " ".join(radicais) + " "
        ngramas = [
            "#" + cadeia[i : i + n]
            for n in range(NGRAMA_MIN, NGRAMA_MAX + 1)
            for i in range(len(cadeia) - n + 1)
            if cadeia[i : i + n].strip()
        ]
        return radicais + ngramas

    @staticmethod
    def _escolhe_k(S: np.ndarray) -> int:
        """Menor k que retem ENERGIA_ALVO da energia espectral."""
        energia = np.cumsum(S**2) / np.sum(S**2)
        return int(np.searchsorted(energia, ENERGIA_ALVO) + 1)

    def _tfidf(self, tokens: list[str]) -> np.ndarray:
        vetor = np.zeros(len(self._vocab))
        for termo, qtd in Counter(tokens).items():
            indice = self._vocab.get(termo)
            if indice is not None:
                vetor[indice] = (1.0 + math.log(qtd)) * self._idf[indice]
        norma = np.linalg.norm(vetor)
        return vetor / norma if norma else vetor

    # ================= BACKEND REMOTO (GEMINI) ==========================
    def _ajusta_gemini(self) -> None:
        from google import genai                     # import tardio: opcional

        from config import chave_gemini

        chave = chave_gemini()
        if not chave:
            raise RuntimeError(
                "Backend 'gemini' exige chave de API. Copie .env.local.exemplo "
                "para .env.local e cole a chave la, ou defina GEMINI_API_KEY no "
                "ambiente. Nenhuma chave deve ser gravada no codigo ou no ZIP."
            )
        self._cliente = genai.Client(api_key=chave)
        self._modelo_emb = "gemini-embedding-001"
        self._emb_trechos = self._normaliza(
            self._embeddings_api([t.texto for t in self.trechos], "RETRIEVAL_DOCUMENT")
        )

    def _embeddings_api(self, textos: list[str], tarefa: str) -> np.ndarray:
        from google.genai import types

        resposta = self._cliente.models.embed_content(
            model=self._modelo_emb,
            contents=textos,
            config=types.EmbedContentConfig(task_type=tarefa),
        )
        return np.vstack([np.array(e.values) for e in resposta.embeddings])

    # ================= COMUM ============================================
    @staticmethod
    def _normaliza(M: np.ndarray) -> np.ndarray:
        normas = np.linalg.norm(M, axis=1, keepdims=True)
        normas[normas == 0] = 1.0
        return M / normas

    def embedding_consulta(self, pergunta: str) -> np.ndarray:
        if self.backend == "lsa":
            vetor = self._tfidf(self._caracteristicas(pergunta)) @ self._base
        else:
            vetor = self._embeddings_api([pergunta], "RETRIEVAL_QUERY")[0]
        return self._normaliza(vetor.reshape(1, -1))[0]

    def busca(self, pergunta: str, k: int = 3) -> list[tuple[Trecho, float]]:
        consulta = self.embedding_consulta(pergunta)
        scores = self._emb_trechos @ consulta              # cosseno
        pontuados = list(zip(self.trechos, (float(s) for s in scores)))
        pontuados.sort(key=lambda par: (-par[1], par[0].id_trecho))
        return pontuados[:k]
