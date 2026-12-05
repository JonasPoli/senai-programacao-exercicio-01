"""
executar_comparacao.py — Experimento oficial.

Roda os dois recuperadores sobre EXATAMENTE os mesmos 18 trechos, as mesmas 16
perguntas e o mesmo k=3, aplica o avaliador e grava os CSVs de resultado.

Uso:
    python src/executar_comparacao.py
    python src/executar_comparacao.py --backend gemini      (requer GEMINI_API_KEY)
    python src/executar_comparacao.py --k 5
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from avaliador import ResultadoPergunta, avalia, metricas_por_categoria
from corpus import (
    carrega_acervo,
    carrega_perguntas,
    carrega_referencia,
    exporta_catalogo,
)
from recuperador_lexical import RecuperadorLexical
from recuperador_semantico import RecuperadorSemantico

RAIZ = Path(__file__).resolve().parent.parent
DIR_RESULTADOS = RAIZ / "resultados"


def executa_metodo(recuperador, perguntas, referencia, k) -> list[ResultadoPergunta]:
    saida = []
    for p in perguntas:
        idp = p["id_pergunta"]
        ref = referencia[idp]
        topo = recuperador.busca(p["pergunta"], k=k)
        saida.append(
            ResultadoPergunta(
                id_pergunta=idp,
                pergunta=p["pergunta"],
                categoria=p["categoria"],
                metodo=recuperador.nome,
                ids_recuperados=[t.id_trecho for t, _ in topo],
                scores=[s for _, s in topo],
                documentos=[t.documento for t, _ in topo],
                relevantes=ref["relevantes"],
                sem_evidencia=ref["sem_evidencia"],
            )
        )
    return saida


def grava_csv(caminho: Path, linhas: list[dict]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8-sig", newline="") as fh:
        escritor = csv.DictWriter(fh, fieldnames=list(linhas[0].keys()))
        escritor.writeheader()
        escritor.writerows(linhas)


def main() -> None:
    ap = argparse.ArgumentParser(description="Comparacao lexical x semantico")
    ap.add_argument("--k", type=int, default=3, help="trechos retornados (padrao 3)")
    ap.add_argument("--backend", default="lsa", choices=["lsa", "gemini"])
    args = ap.parse_args()
    k = args.k

    trechos, contextos = carrega_acervo()
    exporta_catalogo(trechos)
    perguntas = carrega_perguntas()
    referencia = carrega_referencia()

    print("=" * 74)
    print("EXPERIMENTO — RECUPERACAO LEXICAL x SEMANTICA")
    print("=" * 74)
    print(f"Trechos no catalogo : {len(trechos)}")
    print(f"Paragrafos contexto : {len(contextos)} (so treinam o espaco semantico)")
    print(f"Perguntas de teste  : {len(perguntas)}")
    print(f"k                   : {k} (igual para os dois metodos)")

    lexical = RecuperadorLexical(trechos)
    semantico = RecuperadorSemantico(trechos, contextos, backend=args.backend)
    print(f"Baseline            : {lexical.descricao}")
    print(f"Semantico           : {semantico.descricao}")

    res_lex = executa_metodo(lexical, perguntas, referencia, k)
    res_sem = executa_metodo(semantico, perguntas, referencia, k)

    grava_csv(DIR_RESULTADOS / "resultados_lexical.csv", [r.como_linha() for r in res_lex])
    grava_csv(DIR_RESULTADOS / "resultados_semantico.csv", [r.como_linha() for r in res_sem])

    met_lex, met_sem = avalia(res_lex, k), avalia(res_sem, k)
    grava_csv(DIR_RESULTADOS / "metricas_comparacao.csv", [met_lex, met_sem])

    # Comparacao lado a lado, pergunta por pergunta.
    lado_a_lado = []
    for a, b in zip(res_lex, res_sem):
        if b.recall > a.recall:
            veredito = "semantico melhor"
        elif b.recall < a.recall:
            veredito = "lexical melhor"
        elif a.recall > 0 and b.rr != a.rr:
            veredito = "empate no recall, ordem diferente"
        else:
            veredito = "empate"
        lado_a_lado.append({
            "id_pergunta": a.id_pergunta,
            "categoria": a.categoria,
            "pergunta": a.pergunta,
            "sem_evidencia": "sim" if a.sem_evidencia else "nao",
            "relevantes_referencia": ";".join(a.relevantes),
            "lexical_top3": ";".join(a.ids_recuperados),
            "semantico_top3": ";".join(b.ids_recuperados),
            "lexical_recall": round(a.recall, 4),
            "semantico_recall": round(b.recall, 4),
            "lexical_precisao_em_1": a.precisao_em_1,
            "semantico_precisao_em_1": b.precisao_em_1,
            "lexical_equip_errado": ";".join(a.equipamento_errado),
            "semantico_equip_errado": ";".join(b.equipamento_errado),
            "veredito": veredito,
        })
    grava_csv(DIR_RESULTADOS / "analise_por_pergunta.csv", lado_a_lado)

    # Metricas por categoria.
    cat_lex = metricas_por_categoria(res_lex)
    cat_sem = metricas_por_categoria(res_sem)
    linhas_cat = [
        {
            "categoria": c,
            "n_perguntas": cat_lex[c]["n"],
            "lexical_recall_em_k": cat_lex[c]["recall_em_k"],
            "semantico_recall_em_k": cat_sem[c]["recall_em_k"],
            "lexical_precisao_em_1": cat_lex[c]["precisao_em_1"],
            "semantico_precisao_em_1": cat_sem[c]["precisao_em_1"],
        }
        for c in sorted(cat_lex)
    ]
    grava_csv(DIR_RESULTADOS / "metricas_por_categoria.csv", linhas_cat)

    # ------------------------------ relatorio em tela ------------------
    print("\n" + "-" * 74)
    print("METRICAS GERAIS")
    print("-" * 74)
    rotulos = [
        ("recall_em_k", f"Recall@{k}"),
        ("precisao_em_k", f"Precisao@{k} (teto 0.333 c/ 1 relevante)"),
        ("precisao_em_1", "Precisao@1 (qualidade da ordenacao)"),
        ("mrr", "MRR"),
        ("perguntas_com_ao_menos_1_acerto", f"Perguntas com acerto no top-{k}"),
        ("recall_perguntas_com_evidencia", "Recall — perguntas com evidencia"),
        ("recall_perguntas_sem_evidencia", "Recall — perguntas sem evidencia"),
        ("total_falsos_positivos", "Falsos positivos (total)"),
        ("perguntas_com_equipamento_errado", "Perguntas c/ equipamento errado"),
    ]
    print(f"{'Metrica':<42}{'Lexical':>14}{'Semantico':>16}")
    for chave, rotulo in rotulos:
        print(f"{rotulo:<42}{met_lex[chave]:>14}{met_sem[chave]:>16}")

    print("\n" + "-" * 74)
    print("RECALL POR CATEGORIA DE PERGUNTA")
    print("-" * 74)
    print(f"{'Categoria':<22}{'n':>3}{'Lexical':>12}{'Semantico':>12}")
    for linha in linhas_cat:
        print(f"{linha['categoria']:<22}{linha['n_perguntas']:>3}"
              f"{linha['lexical_recall_em_k']:>12}{linha['semantico_recall_em_k']:>12}")

    print("\n" + "-" * 74)
    print("PERGUNTA A PERGUNTA")
    print("-" * 74)
    for linha in lado_a_lado:
        marca = {"semantico melhor": "[SEM+]", "lexical melhor": "[LEX+]"}.get(
            linha["veredito"], "[ = ]"
        )
        print(f"{marca} {linha['id_pergunta']} ({linha['categoria']})")
        print(f"       referencia: {linha['relevantes_referencia']}")
        print(f"       lexical   : {linha['lexical_top3']}")
        print(f"       semantico : {linha['semantico_top3']}")

    print("\nCSVs gravados em:", DIR_RESULTADOS)


if __name__ == "__main__":
    main()
