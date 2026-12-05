"""
app_streamlit.py — Interface de demonstracao.

Permite digitar uma pergunta e comparar, lado a lado, o que cada recuperador
devolve, com ID, documento de origem e similaridade. A geracao por LLM e
opcional e so aparece se houver GEMINI_API_KEY no ambiente.

Executar:  streamlit run app_streamlit.py
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from config import estado_chave
from corpus import carrega_acervo, carrega_perguntas
from rag import LIMIAR_SCORE, responde
from recuperador_lexical import RecuperadorLexical
from recuperador_semantico import RecuperadorSemantico

RAIZ = Path(__file__).resolve().parent

st.set_page_config(page_title="RAG Semantico — Acervo Didatico", layout="wide")


@st.cache_resource
def carrega_sistema():
    trechos, contextos = carrega_acervo()
    return trechos, contextos, RecuperadorLexical(trechos), RecuperadorSemantico(trechos, contextos)


trechos, contextos, lexical, semantico = carrega_sistema()

st.title("Recuperacao lexical x semantica em acervo tecnico")
st.caption(
    "Documentos ficticios de uso exclusivamente educacional. "
    "A similaridade nao certifica correcao, atualidade nem suficiencia do trecho."
)

with st.sidebar:
    st.header("Configuracao")
    k = st.slider("Trechos retornados (k)", 1, 5, 3)
    st.markdown("---")
    st.markdown(f"**Catalogo:** {len(trechos)} trechos")
    st.markdown(f"**Contexto:** {len(contextos)} paragrafos")
    st.markdown(f"**Baseline:** {lexical.descricao}")
    st.markdown(f"**Semantico:** {semantico.descricao}")
    st.markdown("---")
    diag = estado_chave()
    chave_ok = bool(diag["chave"])

    usar_llm = st.checkbox(
        "Gerar resposta com LLM (opcional)",
        value=False,
        disabled=not chave_ok,
        help="Chave lida de .env.local ou da variavel GEMINI_API_KEY. "
             "Ela nunca e gravada no codigo nem no ZIP de entrega.",
    )

    # Mensagem especifica para cada situacao, com a acao exata a tomar.
    if diag["estado"] == "arquivo":
        st.success(
            f"Chave carregada de `{diag['arquivo'].name}` "
            f"({len(diag['chave'])} caracteres). Geracao disponivel."
        )

    elif diag["estado"] == "ambiente":
        st.success(
            f"Chave carregada da variavel de ambiente `{diag['variavel']}`. "
            "Geracao disponivel."
        )

    elif diag["estado"] == "arquivo_sem_chave":
        st.error("Falta a chave de API — a geracao esta desligada.")
        st.markdown(
            f"""O arquivo `{diag['arquivo'].name}` **existe**, mas o campo
`GEMINI_API_KEY` esta **vazio**.

**O que fazer:**

1. Abra `{diag['arquivo'].name}` na raiz do projeto
2. Cole a chave logo depois do `=`, **sem aspas**:
   `GEMINI_API_KEY=AIzaSy...`
3. Salve o arquivo e clique no botao abaixo

Obtenha a chave em [aistudio.google.com/apikey](https://aistudio.google.com/apikey).
"""
        )

    else:  # sem_arquivo
        st.error("Arquivo de configuracao nao encontrado — geracao desligada.")
        aviso_modelo = (
            ""
            if diag["exemplo"]
            else "\n> **Atencao:** `.env.local.exemplo` tambem nao foi encontrado.\n"
        )
        st.markdown(
            f"""Nao existe `.env.local` na raiz do projeto.

**O que fazer:**

1. Copie o modelo, no terminal, dentro da pasta do projeto:
   `cp .env.local.exemplo .env.local`
2. Abra `.env.local` e cole a chave depois do `=`, **sem aspas**
3. Salve o arquivo e clique no botao abaixo
{aviso_modelo}
Obtenha a chave em [aistudio.google.com/apikey](https://aistudio.google.com/apikey).
"""
        )

    if not chave_ok:
        st.caption(
            "Sem a chave o app continua funcionando para **recuperacao** — que e "
            "a parte avaliada do trabalho. Apenas a geracao de texto por LLM "
            "fica indisponivel."
        )
        if st.button("Ja colei a chave — verificar de novo"):
            st.rerun()

perguntas = carrega_perguntas()
opcoes = ["(digitar outra)"] + [f"{p['id_pergunta']} — {p['pergunta']}" for p in perguntas]
escolha = st.selectbox("Pergunta do conjunto de teste", opcoes)
padrao = "" if escolha.startswith("(") else escolha.split("—", 1)[1].strip()
pergunta = st.text_input("Pergunta", value=padrao, placeholder="Digite sua pergunta...")

if pergunta:
    col_lex, col_sem = st.columns(2)

    def mostra(coluna, titulo, recuperador):
        with coluna:
            st.subheader(titulo)
            for pos, (t, score) in enumerate(recuperador.busca(pergunta, k=k), start=1):
                st.markdown(
                    f"**{pos}. `[{t.id_trecho}]` — similaridade {score:.3f}**  \n"
                    f"<small>fonte: `{t.documento}` · documento `{t.codigo_documental}`</small>",
                    unsafe_allow_html=True,
                )
                st.write(t.texto)
                st.divider()

    mostra(col_lex, "Baseline lexical", lexical)
    mostra(col_sem, "Recuperacao semantica", semantico)

    st.markdown("---")
    st.subheader("Resposta com citacao de fontes")
    saida = responde(semantico, pergunta, k=k, usar_llm=usar_llm)
    if saida["melhor_score"] < LIMIAR_SCORE:
        st.warning(
            f"Melhor similaridade {saida['melhor_score']:.3f} abaixo do limiar "
            f"{LIMIAR_SCORE}. A geracao foi bloqueada."
        )
    if saida.get("erro"):
        st.error("**Falha na geracao da resposta.**")
        st.code(saida["erro"], language=None)
        st.caption(
            "Os trechos acima vieram da recuperacao, que nao depende da LLM e "
            "continua valendo. Se o erro falar em modelo indisponivel, rode "
            "`python src/rag.py --listar-modelos` e ajuste `MODELO_LLM` "
            "no `.env.local`."
        )
    elif saida.get("resposta"):
        st.info(saida["resposta"])
    elif not chave_ok:
        st.warning(
            "**Resposta nao gerada: falta a chave de API.** Veja as instrucoes na "
            "barra lateral, a esquerda. Os trechos acima vieram da recuperacao, "
            "que funciona sem chave nenhuma."
        )
    else:
        st.caption(
            "Geracao desativada. Marque **Gerar resposta com LLM** na barra "
            "lateral para habilitar."
        )
    st.caption(f"motivo: {saida['motivo']}")
    st.caption(
        "Atencao: similaridade alta nao significa resposta correta. Na pergunta sobre "
        "torque do mandril o trecho FUR-01 aparece com score alto e mesmo assim nao "
        "responde a pergunta."
    )

st.markdown("---")
with st.expander("Resultados do experimento (16 perguntas, k=3)"):
    caminho = RAIZ / "resultados" / "analise_por_pergunta.csv"
    if caminho.exists():
        st.dataframe(pd.read_csv(caminho, encoding="utf-8-sig"), use_container_width=True)
    else:
        st.write("Execute `python src/executar_comparacao.py` para gerar os resultados.")

with st.expander("Catalogo completo de trechos"):
    st.dataframe(
        pd.DataFrame(
            [{"id": t.id_trecho, "documento": t.documento, "texto": t.texto} for t in trechos]
        ),
        use_container_width=True,
    )
