"""
rag.py — Extensao opcional: RAG com as tres etapas separadas.

O enunciado so permite ligar a geracao DEPOIS de validar a recuperacao, e
exige separar as camadas. Elas estao em funcoes distintas e independentes:

    RETRIEVAL     recupera()   — so busca trechos; nao usa LLM.
    AUGMENTATION  monta_contexto() — so formata o prompt; nao usa LLM.
    GENERATION    gera()       — so chama a LLM com o prompt ja pronto.

Regras anti-alucinacao aplicadas (derivadas de [MAN-01] e [MAN-02]):

 1. A LLM recebe EXCLUSIVAMENTE os trechos recuperados. Nao ha conhecimento
    externo autorizado no prompt.
 2. Toda afirmacao deve vir seguida do ID do trecho e do arquivo de origem.
 3. Se o contexto nao contiver a resposta, a instrucao obriga a frase de
    ausencia de evidencia -- e proibe explicitamente inventar numeros.
 4. LIMIAR DE CONFIANCA: se o melhor score ficar abaixo de LIMIAR_SCORE, a
    geracao nem e chamada. O sistema responde ausencia de evidencia por conta
    propria. Isso evita gastar uma chamada e, principalmente, evita oferecer a
    uma LLM um contexto fraco que ela tentaria "completar".
 5. VERIFICACAO POS-GERACAO: a resposta e varrida atras de IDs citados. Se
    citar um ID que nao estava no contexto, a resposta e bloqueada.

Importante, e dito tambem no relatorio: um score alto NAO certifica que a
resposta esteja correta. O limiar reduz respostas sobre contexto fraco, mas
nao transforma similaridade em verdade.

Uso (a chave vem de .env.local ou da variavel de ambiente — ver src/config.py):
    python src/rag.py "Qual a temperatura maxima do CNC?"
    python src/rag.py --sem-llm "..."     # so recuperacao, sem chamar a LLM
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import carrega_env, chave_gemini
from corpus import Trecho, carrega_acervo
from recuperador_semantico import RecuperadorSemantico

LIMIAR_SCORE = 0.25

# Modelo de geracao. O Google aposenta modelos periodicamente: em dez/2026 o
# gemini-2.5-flash deixou de aceitar novos usuarios. Por isso o nome NAO fica
# fixo no codigo -- pode ser trocado em .env.local (MODELO_LLM=...) sem mexer
# aqui. Para ver o que a sua chave oferece:
#     python src/rag.py --listar-modelos
MODELO_LLM_PADRAO = "gemini-3.5-flash"

FRASE_SEM_EVIDENCIA = (
    "Nao ha evidencia suficiente no acervo consultado para responder a essa "
    "pergunta. Consulte o procedimento oficial ou a equipe responsavel."
)

INSTRUCOES = """Voce e um assistente de consulta documental tecnica.

REGRAS OBRIGATORIAS:
1. Responda UNICAMENTE com base nos TRECHOS fornecidos abaixo. Voce nao tem
   nenhuma outra fonte autorizada.
2. Cite, apos cada afirmacao, o identificador do trecho e o arquivo de origem,
   no formato [ID | arquivo].
3. Se os trechos nao contiverem a informacao pedida, responda exatamente:
   "{frase_ausencia}"
   Nunca estime, deduza ou invente valores numericos, codigos, torques,
   temperaturas ou passos de procedimento que nao estejam escritos nos trechos.
4. Se dois trechos se contradisserem, aponte a divergencia e indique que o caso
   exige revisao humana. Nao escolha um dos lados.
5. Nao autorize intervencao em equipamento. Estes documentos sao simulacoes
   educacionais."""


# =====================================================================
# 1. RETRIEVAL
# =====================================================================
@dataclass
class TrechoRecuperado:
    trecho: Trecho
    score: float


def recupera(recuperador, pergunta: str, k: int = 3) -> list[TrechoRecuperado]:
    """Etapa de recuperacao. Nenhuma LLM envolvida."""
    return [TrechoRecuperado(t, s) for t, s in recuperador.busca(pergunta, k=k)]


# =====================================================================
# 2. AUGMENTATION
# =====================================================================
def monta_contexto(pergunta: str, recuperados: list[TrechoRecuperado]) -> str:
    """Monta o prompt. Nenhuma LLM envolvida."""
    blocos = [
        f"[{r.trecho.id_trecho} | {r.trecho.documento} | "
        f"{r.trecho.codigo_documental} | similaridade={r.score:.3f}]\n{r.trecho.texto}"
        for r in recuperados
    ]
    return (
        f"{INSTRUCOES.format(frase_ausencia=FRASE_SEM_EVIDENCIA)}\n\n"
        f"=== TRECHOS RECUPERADOS ===\n" + "\n\n".join(blocos) + "\n\n"
        f"=== PERGUNTA ===\n{pergunta}\n\n=== RESPOSTA ==="
    )


# =====================================================================
# 3. GENERATION
# =====================================================================
def modelo_llm() -> str:
    """Nome do modelo de geracao: .env.local / ambiente, ou o padrao."""
    carrega_env()
    return os.environ.get("MODELO_LLM") or MODELO_LLM_PADRAO


_CLIENTE = None


def _cliente():
    """
    Cliente da API, criado uma vez e guardado.

    O cache nao e so performance: o Client do google-genai fecha a conexao
    quando e coletado pelo garbage collector. Se ele for criado numa expressao
    temporaria -- _cliente().models.generate_content(...) -- pode ser destruido
    antes da requisicao terminar, e a chamada falha com
    "Cannot send a request, as the client has been closed".
    """
    global _CLIENTE
    if _CLIENTE is not None:
        return _CLIENTE

    from google import genai

    chave = chave_gemini()
    if not chave:
        raise RuntimeError(
            "Chave de API nao encontrada. Escolha um caminho:\n"
            "  (a) copie .env.local.exemplo para .env.local e cole a chave la; ou\n"
            "  (b) defina a variavel: $env:GEMINI_API_KEY=\"...\" (PowerShell).\n"
            "Nunca escreva a chave dentro do codigo."
        )
    _CLIENTE = genai.Client(api_key=chave)
    return _CLIENTE


def lista_modelos() -> tuple[list[str], list[str]]:
    """Devolve (modelos de geracao, modelos de embedding) que a chave acessa."""
    geracao, embedding = [], []
    for m in _cliente().models.list():
        acoes = set(getattr(m, "supported_actions", None) or [])
        nome = m.name.replace("models/", "")
        if "generateContent" in acoes:
            geracao.append(nome)
        if "embedContent" in acoes:
            embedding.append(nome)
    return geracao, embedding


class ModeloIndisponivel(RuntimeError):
    """O modelo configurado nao existe ou nao esta liberado para esta chave."""


def gera(prompt: str) -> str:
    """Etapa de geracao. Unico ponto do sistema que chama uma LLM."""
    from google.genai import errors, types

    nome = modelo_llm()
    try:
        resposta = _cliente().models.generate_content(
            model=nome,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.0),
        )
    except errors.ClientError as erro:
        # O Google aposenta modelos sem aviso. Em vez de estourar um traceback,
        # explicamos o que houve e como corrigir.
        if getattr(erro, "code", None) == 404:
            raise ModeloIndisponivel(
                f"O modelo '{nome}' nao esta disponivel para esta chave.\n"
                f"Rode 'python src/rag.py --listar-modelos' para ver os validos "
                f"e escolha outro em .env.local com a linha:\n"
                f"    MODELO_LLM=<nome-do-modelo>\n\n"
                f"Resposta da API: {erro}"
            ) from erro
        raise
    return (resposta.text or "").strip()


# =====================================================================
# Verificacao e orquestracao
# =====================================================================
def verifica_citacoes(resposta: str, recuperados: list[TrechoRecuperado]) -> list[str]:
    """Devolve os IDs citados na resposta que NAO estavam no contexto."""
    permitidos = {r.trecho.id_trecho for r in recuperados}
    citados = set(re.findall(r"\b([A-Z]{3}-\d{2})\b", resposta))
    return sorted(citados - permitidos)


def responde(recuperador, pergunta: str, k: int = 3, usar_llm: bool = True) -> dict:
    """Orquestra as tres etapas e aplica as travas de seguranca."""
    recuperados = recupera(recuperador, pergunta, k=k)
    melhor = recuperados[0].score if recuperados else 0.0

    fontes = [
        {
            "id_trecho": r.trecho.id_trecho,
            "documento": r.trecho.documento,
            "codigo_documental": r.trecho.codigo_documental,
            "score": round(r.score, 4),
            "texto": r.trecho.texto,
        }
        for r in recuperados
    ]
    base = {"pergunta": pergunta, "fontes": fontes, "melhor_score": round(melhor, 4)}

    if melhor < LIMIAR_SCORE:
        return {**base, "resposta": FRASE_SEM_EVIDENCIA,
                "gerada_por_llm": False,
                "motivo": f"melhor similaridade {melhor:.3f} < limiar {LIMIAR_SCORE}"}

    prompt = monta_contexto(pergunta, recuperados)
    if not usar_llm:
        return {**base, "resposta": None, "gerada_por_llm": False,
                "prompt": prompt, "motivo": "geracao desativada (--sem-llm)"}

    try:
        texto = gera(prompt)
    except (ModeloIndisponivel, RuntimeError) as erro:
        # Falha de configuracao nao derruba a aplicacao: a recuperacao, que e a
        # parte avaliada, continua valendo e as fontes ja estao em 'base'.
        return {**base, "resposta": None, "gerada_por_llm": False,
                "erro": str(erro), "motivo": "falha na geracao"}

    invalidos = verifica_citacoes(texto, recuperados)
    if invalidos:
        return {**base, "resposta": FRASE_SEM_EVIDENCIA, "gerada_por_llm": False,
                "motivo": f"resposta bloqueada: citou IDs fora do contexto {invalidos}"}
    return {**base, "resposta": texto, "gerada_por_llm": True, "motivo": "ok"}


if __name__ == "__main__":
    if "--listar-modelos" in sys.argv:
        geracao, embedding = lista_modelos()
        print(f"\nModelo de geracao em uso: {modelo_llm()}")
        print("\nMODELOS DE GERACAO disponiveis para esta chave:")
        for n in geracao:
            print(f"   {n}")
        print("\nMODELOS DE EMBEDDING disponiveis:")
        for n in embedding:
            print(f"   {n}")
        print("\nPara trocar, acrescente em .env.local:  MODELO_LLM=<nome>")
        sys.exit(0)

    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    usar_llm = "--sem-llm" not in sys.argv
    pergunta = " ".join(args) or "Qual e a temperatura maxima do CNC?"

    trechos, contextos = carrega_acervo()
    recuperador = RecuperadorSemantico(trechos, contextos)
    saida = responde(recuperador, pergunta, usar_llm=usar_llm)

    print(f"\nPERGUNTA: {saida['pergunta']}\n")
    print("FONTES RECUPERADAS (RETRIEVAL):")
    for f in saida["fontes"]:
        print(f"  [{f['id_trecho']}] {f['documento']} ({f['codigo_documental']}) "
              f"sim={f['score']}")
        print(f"      {f['texto'][:100]}...")
    print(f"\nmotivo: {saida['motivo']}")
    if saida.get("erro"):
        print(f"\nERRO NA GERACAO:\n{saida['erro']}")
        sys.exit(1)
    if saida.get("resposta"):
        print(f"\nmodelo: {modelo_llm()}")
        print(f"\nRESPOSTA (gerada por LLM: {saida['gerada_por_llm']}):\n{saida['resposta']}")
    elif saida.get("prompt"):
        print("\nPROMPT MONTADO (AUGMENTATION), geracao nao executada:\n")
        print(saida["prompt"])
