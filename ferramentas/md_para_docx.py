# -*- coding: utf-8 -*-
"""Converte o relatorio Markdown em DOCX (entregavel exigido)."""
import re, sys
from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

src, dst = sys.argv[1], sys.argv[2]
linhas = open(src, encoding="utf-8").read().split("\n")

doc = Document()
st = doc.styles["Normal"]; st.font.name = "Calibri"; st.font.size = Pt(10.5)
for s in ("Heading 1","Heading 2","Heading 3"):
    doc.styles[s].font.color.rgb = RGBColor(0x1F,0x3B,0x63)

def celulas(linha):
    """
    Divide uma linha de tabela Markdown em celulas.

    Divide apenas em "|" NAO escapado: um "\\|" dentro de uma celula e um pipe
    literal (usado, por exemplo, para escrever "[CNC-03 | manual_cnc.txt]"
    dentro de uma tabela) e nao deve criar uma coluna nova.
    """
    partes = re.split(r"(?<!\\)\|", linha.strip())
    if partes and not partes[0].strip():
        partes = partes[1:]
    if partes and not partes[-1].strip():
        partes = partes[:-1]
    return [p.strip().replace("\\|", "|") for p in partes]


def inline(par, txt):
    """Aplica **negrito**, *italico* e `codigo`."""
    for parte in re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", txt):
        if not parte: continue
        if parte.startswith("**") and parte.endswith("**"):
            par.add_run(parte[2:-2]).bold = True
        elif parte.startswith("`") and parte.endswith("`"):
            r = par.add_run(parte[1:-1]); r.font.name="Consolas"; r.font.size=Pt(9.5)
        elif parte.startswith("*") and parte.endswith("*") and len(parte)>2:
            par.add_run(parte[1:-1]).italic = True
        else:
            # remove links markdown, mantendo o texto
            par.add_run(re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", parte))

i = 0
while i < len(linhas):
    ln = linhas[i]
    s = ln.strip()

    if s.startswith("```"):                       # bloco de codigo
        i += 1; buf = []
        while i < len(linhas) and not linhas[i].strip().startswith("```"):
            buf.append(linhas[i]); i += 1
        p = doc.add_paragraph(); p.paragraph_format.left_indent = Inches(0.25)
        r = p.add_run("\n".join(buf)); r.font.name = "Consolas"; r.font.size = Pt(8)
        i += 1; continue

    if s.startswith("|") and i+1 < len(linhas) and re.match(r"^\|[\s:|-]+\|$", linhas[i+1].strip()):
        cab = celulas(s)
        i += 2; corpo = []
        while i < len(linhas) and linhas[i].strip().startswith("|"):
            corpo.append(celulas(linhas[i].strip())); i += 1
        t = doc.add_table(rows=1, cols=len(cab)); t.style = "Light Grid Accent 1"
        for j, c in enumerate(cab):
            cel = t.rows[0].cells[j]; cel.text = ""
            inline(cel.paragraphs[0], c)
            for run in cel.paragraphs[0].runs: run.bold = True
        for linha in corpo:
            cells = t.add_row().cells
            for j, c in enumerate(linha[:len(cab)]):
                cells[j].text = ""; inline(cells[j].paragraphs[0], c)
                for run in cells[j].paragraphs[0].runs: run.font.size = Pt(9)
        doc.add_paragraph(); continue

    if s.startswith("#"):
        n = len(s) - len(s.lstrip("#"))
        inline(doc.add_heading("", level=min(n, 4)), s[n:].strip()); i += 1; continue
    if s.startswith("> "):
        p = doc.add_paragraph(); p.paragraph_format.left_indent = Inches(0.3)
        buf = [s[2:]]; i += 1
        while i < len(linhas) and linhas[i].strip().startswith("> "):
            buf.append(linhas[i].strip()[2:]); i += 1
        inline(p, " ".join(buf))
        for r in p.runs: r.italic = True
        continue
    marcador = re.match(r"^([-*] |\d+\. )", s)
    if marcador:
        estilo = "List Bullet" if s[0] in "-*" else "List Number"
        buf = [re.sub(r"^([-*] |\d+\. )", "", s)]; i += 1
        while i < len(linhas) and linhas[i].startswith(("  ", "	")) and linhas[i].strip():
            buf.append(linhas[i].strip()); i += 1
        inline(doc.add_paragraph(style=estilo), " ".join(buf)); continue
    if s.startswith("---") or not s:
        i += 1; continue
    # paragrafo corrido: junta as linhas quebradas do Markdown ate linha vazia
    buf = [s]; i += 1
    while i < len(linhas):
        prox = linhas[i].strip()
        if (not prox or prox.startswith(("#", "|", ">", "```", "---"))
                or re.match(r"^([-*] |\d+\. )", prox)):
            break
        buf.append(prox); i += 1
    inline(doc.add_paragraph(), " ".join(buf))

doc.save(dst)
print("gravado:", dst)
