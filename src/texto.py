"""
texto.py — Normalizacao e tokenizacao de texto em portugues.

Camada compartilhada pelos dois recuperadores. Cada funcao e usada de forma
diferente por cada metodo:

  - baseline lexical  -> normaliza() + tokeniza()            (sem radicalizacao)
  - recuperador semantico -> normaliza() + tokeniza() + radicaliza()

A separacao e proposital: o baseline representa a "correspondencia de palavras"
descrita no enunciado e NAO foi otimizado. O relatorio isola, em um diagnostico
a parte, quanto do ganho vem da radicalizacao e quanto vem da semantica.
"""

from __future__ import annotations

import re
import unicodedata

# ---------------------------------------------------------------------------
# Stopwords do portugues (lista enxuta, suficiente para o acervo da atividade).
# ---------------------------------------------------------------------------
STOPWORDS = {
    "a", "ao", "aos", "aquela", "aquelas", "aquele", "aqueles", "aquilo", "as",
    "ate", "com", "como", "da", "das", "de", "dela", "delas", "dele", "deles",
    "depois", "do", "dos", "e", "ela", "elas", "ele", "eles", "em", "entre",
    "era", "eram", "essa", "essas", "esse", "esses", "esta", "estas", "este",
    "estes", "eu", "foi", "foram", "ha", "isso", "isto", "ja", "la", "lhe",
    "lhes", "mais", "mas", "me", "mesmo", "meu", "meus", "minha", "minhas",
    "muito", "na", "nao", "nas", "nem", "no", "nos", "nossa", "nossas", "nosso",
    "nossos", "num", "numa", "o", "os", "ou", "para", "pela", "pelas", "pelo",
    "pelos", "por", "qual", "quais", "quando", "que", "quem", "se", "sem",
    "ser", "seu", "seus", "so", "sobre", "sua", "suas", "tambem", "te", "tem",
    "tendo", "ter", "teu", "teus", "tua", "tuas", "um", "uma", "umas", "uns",
    "voce", "voces", "ainda", "onde", "qualquer", "cada", "outro", "outra",
    "outros", "outras", "pode", "podem", "deve", "devem", "sao", "esta",
}

# Padrao de token: palavras OU codigos tecnicos (CNC-LAB-01, ENG-DOC-FUR-009).
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")

# Um token so e tratado como "codigo tecnico" se tiver hifen e algum digito.
_CODIGO_RE = re.compile(r"^[a-z]+(?:-[a-z0-9]+)*-?\d+$")


def normaliza(texto: str) -> str:
    """Minusculas, remocao de acentos e colapso de espacos."""
    texto = texto.lower()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = texto.replace("\u00ba", "o").replace("\u00aa", "a")
    return re.sub(r"\s+", " ", texto).strip()


def e_codigo(token: str) -> bool:
    """True para identificadores como cnc-lab-01, fur-lab-02, eng-doc-cnc-014."""
    return bool(_CODIGO_RE.match(token))


def tokeniza(texto: str, manter_stopwords: bool = False) -> list[str]:
    """Quebra o texto normalizado em tokens, preservando codigos com hifen."""
    brutos = _TOKEN_RE.findall(normaliza(texto))
    saida: list[str] = []
    for t in brutos:
        if e_codigo(t):
            saida.append(t)          # codigo inteiro: cnc-lab-01
            saida.extend(p for p in t.split("-") if p)   # e suas partes
            continue
        if "-" in t:
            saida.extend(p for p in t.split("-") if p)
            continue
        if len(t) == 1 and not t.isdigit():
            continue
        if not manter_stopwords and t in STOPWORDS:
            continue
        saida.append(t)
    return saida


# ---------------------------------------------------------------------------
# Radicalizador leve para portugues (inspirado no RSLP, versao reduzida).
# Objetivo: aproximar formas flexionadas -- "lubrificante"/"lubrificacao",
# "vibracao"/"vibrar", "fixacao"/"fixar" -- sem depender de biblioteca externa.
# ---------------------------------------------------------------------------
_SUFIXOS_NOMINAIS = (
    "amentos", "imentos", "amento", "imento",
    "acoes", "icoes", "ancias", "encias", "ancia", "encia",
    "mente", "idades", "idade", "istas", "ista",
    "antes", "entes", "ante", "ente",
    "agens", "agem", "ador", "adora", "adores", "adoras",
    "ivos", "ivas", "ivo", "iva",
    "osos", "osas", "oso", "osa",
    "icos", "icas", "ico", "ica",
    "ais", "eis", "veis", "vel",
    "acao", "icao", "cao",
    "arem", "aram", "ando", "endo", "indo",
    "ar", "er", "ir", "ado", "ada", "ados", "adas", "ido", "ida", "idos", "idas",
)


def radicaliza(token: str) -> str:
    """Reduz o token ao seu radical aproximado."""
    if e_codigo(token) or token.isdigit():
        return token
    t = token
    if len(t) > 4 and t.endswith("s") and not t.endswith("ss"):
        t = t[:-1]                                  # plural simples
    for suf in _SUFIXOS_NOMINAIS:
        if t.endswith(suf) and len(t) - len(suf) >= 4:
            t = t[: -len(suf)]
            break
    if len(t) > 4 and t[-1] in "aeo":
        t = t[:-1]                                  # vogal tematica final
    return t


def tokeniza_radical(texto: str) -> list[str]:
    """Pipeline do recuperador semantico: tokens radicalizados."""
    return [radicaliza(t) for t in tokeniza(texto)]
