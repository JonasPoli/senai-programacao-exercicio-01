"""
avaliador.py — Metricas de recuperacao e analise de erros.

Metricas por pergunta (com k=3, igual para os dois metodos):

  recall@k     fracao dos trechos relevantes que apareceram no top-k.
  precisao@k   fracao do top-k que e relevante. ATENCAO: 14 das 16 perguntas
               tem um unico trecho relevante, logo a precisao@3 maxima
               possivel nelas e 1/3 = 0.333. O teto nao e 1.0, e comparar o
               valor absoluto com 100% seria um erro de leitura.
  precisao@1   o primeiro resultado esta certo? (mede a ordenacao)
  rr           reciproco da posicao do primeiro acerto (0 se nao houve).
               A media dos rr e o MRR.

As perguntas marcadas como 'sem evidencia' entram nas medias gerais, mas sao
tambem reportadas isoladamente: nelas o comportamento desejado nao e "acertar
um trecho", e sim recuperar a regra que manda declarar a ausencia [MAN-02] e
nao apresentar um valor inventado.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ResultadoPergunta:
    id_pergunta: str
    pergunta: str
    categoria: str
    metodo: str
    ids_recuperados: list[str]
    scores: list[float]
    documentos: list[str]
    relevantes: list[str]
    sem_evidencia: bool

    recall: float = field(init=False)
    precisao: float = field(init=False)
    precisao_em_1: float = field(init=False)
    rr: float = field(init=False)
    acertos: list[str] = field(init=False)
    falsos_positivos: list[str] = field(init=False)
    equipamento_errado: list[str] = field(init=False)

    def __post_init__(self) -> None:
        k = len(self.ids_recuperados)
        encontrados = [i for i in self.ids_recuperados if i in self.relevantes]
        self.acertos = encontrados
        self.falsos_positivos = [i for i in self.ids_recuperados if i not in self.relevantes]
        self.recall = len(encontrados) / len(self.relevantes) if self.relevantes else 0.0
        self.precisao = len(encontrados) / k if k else 0.0
        self.precisao_em_1 = (
            1.0 if self.ids_recuperados and self.ids_recuperados[0] in self.relevantes else 0.0
        )
        self.rr = 0.0
        for posicao, ident in enumerate(self.ids_recuperados, start=1):
            if ident in self.relevantes:
                self.rr = 1.0 / posicao
                break
        self.equipamento_errado = self._detecta_equipamento_errado()

    # -- analise qualitativa ---------------------------------------------
    _PREFIXO_EQUIP = {"CNC": "CNC", "FUR": "furadeira", "MOT": "motor"}

    def _detecta_equipamento_errado(self) -> list[str]:
        """
        Trechos recuperados que falam de um equipamento diferente do citado na
        pergunta. MAN-* e SEG-* sao transversais e nunca contam como erro de
        equipamento.
        """
        texto = self.pergunta.lower()
        alvo = None
        if "cnc" in texto or "usinagem" in texto:
            alvo = "CNC"
        elif "furadeira" in texto or "broca" in texto or "mandril" in texto:
            alvo = "FUR"
        elif "motor" in texto:
            alvo = "MOT"
        if alvo is None:
            return []
        return [
            i
            for i in self.ids_recuperados
            if i.split("-")[0] in self._PREFIXO_EQUIP and not i.startswith(alvo)
        ]

    def como_linha(self) -> dict:
        return {
            "id_pergunta": self.id_pergunta,
            "pergunta": self.pergunta,
            "categoria": self.categoria,
            "metodo": self.metodo,
            "sem_evidencia": "sim" if self.sem_evidencia else "nao",
            "relevantes_referencia": ";".join(self.relevantes),
            "top1_id": self.ids_recuperados[0] if self.ids_recuperados else "",
            "top2_id": self.ids_recuperados[1] if len(self.ids_recuperados) > 1 else "",
            "top3_id": self.ids_recuperados[2] if len(self.ids_recuperados) > 2 else "",
            "top1_documento": self.documentos[0] if self.documentos else "",
            "top2_documento": self.documentos[1] if len(self.documentos) > 1 else "",
            "top3_documento": self.documentos[2] if len(self.documentos) > 2 else "",
            "top1_score": round(self.scores[0], 4) if self.scores else 0.0,
            "top2_score": round(self.scores[1], 4) if len(self.scores) > 1 else 0.0,
            "top3_score": round(self.scores[2], 4) if len(self.scores) > 2 else 0.0,
            "ordem_recuperada": ";".join(self.ids_recuperados),
            "acertos": ";".join(self.acertos),
            "falsos_positivos": ";".join(self.falsos_positivos),
            "equipamento_errado": ";".join(self.equipamento_errado),
            "recall_em_k": round(self.recall, 4),
            "precisao_em_k": round(self.precisao, 4),
            "precisao_em_1": round(self.precisao_em_1, 4),
            "reciproco_posicao": round(self.rr, 4),
        }


def avalia(resultados: list[ResultadoPergunta], k: int) -> dict:
    """Agrega as metricas de um metodo, no total e por recorte."""
    def media(valores: list[float]) -> float:
        return round(sum(valores) / len(valores), 4) if valores else 0.0

    com_evid = [r for r in resultados if not r.sem_evidencia]
    sem_evid = [r for r in resultados if r.sem_evidencia]

    return {
        "metodo": resultados[0].metodo if resultados else "",
        "k": k,
        "n_perguntas": len(resultados),
        "recall_em_k": media([r.recall for r in resultados]),
        "precisao_em_k": media([r.precisao for r in resultados]),
        "precisao_em_1": media([r.precisao_em_1 for r in resultados]),
        "mrr": media([r.rr for r in resultados]),
        "perguntas_com_ao_menos_1_acerto": sum(1 for r in resultados if r.acertos),
        "recall_perguntas_com_evidencia": media([r.recall for r in com_evid]),
        "recall_perguntas_sem_evidencia": media([r.recall for r in sem_evid]),
        "n_sem_evidencia": len(sem_evid),
        "total_falsos_positivos": sum(len(r.falsos_positivos) for r in resultados),
        "perguntas_com_equipamento_errado": sum(1 for r in resultados if r.equipamento_errado),
    }


def metricas_por_categoria(resultados: list[ResultadoPergunta]) -> dict[str, dict]:
    """Recall medio por categoria de pergunta (parafrase, codigo exato, ...)."""
    porcat: dict[str, list[ResultadoPergunta]] = {}
    for r in resultados:
        porcat.setdefault(r.categoria, []).append(r)
    return {
        cat: {
            "n": len(itens),
            "recall_em_k": round(sum(i.recall for i in itens) / len(itens), 4),
            "precisao_em_1": round(sum(i.precisao_em_1 for i in itens) / len(itens), 4),
        }
        for cat, itens in sorted(porcat.items())
    }
