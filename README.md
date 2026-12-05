# RAG Semântico — Recuperação lexical x semântica em acervo técnico

Situação de Aprendizagem · Lógica de Programação · aula 04 / exercício 01

Compara dois recuperadores de trechos sobre o mesmo acervo didático de manuais
industriais fictícios, nas mesmas 16 perguntas e com o mesmo k = 3:

- **baseline lexical** — TF-IDF + cosseno sobre tokens crus (correspondência de
  palavras, não otimizado);
- **recuperador semântico** — embeddings locais por LSA (TF-IDF + SVD), com
  backend opcional pela API Gemini.

**Resultado:** Recall@3 de **0,656 → 0,844**; nas 13 perguntas que têm resposta
no acervo, o semântico acerta **100%** no top-3. Detalhes, limitações e análise
crítica em [`RELATORIO_TECNICO.md`](RELATORIO_TECNICO.md).

---

## Requisitos

- Python 3.10 ou superior
- `numpy` — **é a única dependência obrigatória**

```bash
pip install -r requirements.txt
```

O experimento oficial roda **offline**, sem chave de API e sem baixar modelo.
`streamlit`/`pandas` só são necessários para a interface, e `google-genai` só
para as extensões opcionais.

---

## Como executar

### 1. Experimento completo (gera todos os CSVs)

```bash
python src/executar_comparacao.py
```

Imprime as métricas na tela e grava em `resultados/`:

| Arquivo | Conteúdo |
|---|---|
| `resultados_lexical.csv` | top-3 do baseline por pergunta, com ID, fonte, score e métricas |
| `resultados_semantico.csv` | o mesmo para o recuperador semântico |
| `metricas_comparacao.csv` | métricas agregadas dos dois métodos |
| `analise_por_pergunta.csv` | comparação lado a lado, com veredito por pergunta |
| `metricas_por_categoria.csv` | recall por categoria (paráfrase, código exato, …) |

Opções: `--k 5` muda o número de trechos; `--backend gemini` usa a API.

### 2. Diagnósticos de honestidade experimental

```bash
python src/sensibilidade.py
```

Mostra a sensibilidade ao hiperparâmetro e a ablação que separa o ganho de
pré-processamento do ganho de semântica. Gera
`resultados/diagnostico_sensibilidade.csv`.

### 3. Interface de demonstração (opcional)

```bash
streamlit run app_streamlit.py
```

Digite uma pergunta e veja os dois recuperadores lado a lado, com ID, arquivo de
origem e similaridade.

### 4. Conferir o catálogo de trechos

```bash
python src/corpus.py
```

### 5. RAG com geração (opcional — exige chave)

Sem chave nenhuma, use `--sem-llm` para ver a recuperação e o prompt montado:

```bash
python src/rag.py --sem-llm "Qual é o torque de aperto do mandril?"
```

Para ligar a geração, configure a chave de **uma** destas duas formas:

**(a) arquivo `.env.local`** — persiste entre terminais, é o jeito mais prático:

```bash
cp .env.local.exemplo .env.local     # depois cole a chave após o "="
python src/rag.py "Qual a temperatura máxima do CNC?"
```

**(b) variável de ambiente** — some ao fechar o terminal, é o mais seguro:

```powershell
$env:GEMINI_API_KEY="sua-chave"
python src/rag.py "Qual a temperatura máxima do CNC?"
```

Se as duas existirem, **a variável de ambiente vence**. Obtenha a chave em
<https://aistudio.google.com/apikey>.

#### Se der erro de modelo indisponível

O Google aposenta modelos periodicamente — o `gemini-2.5-flash` deixou de
aceitar novos usuários em dezembro de 2026. Por isso o nome do modelo **não
está fixo no código**. Veja o que a sua chave acessa:

```bash
python src/rag.py --listar-modelos
```

e escolha outro acrescentando uma linha ao `.env.local`:

```
MODELO_LLM=gemini-3.5-flash
```

Se o modelo configurado não existir, o programa explica o problema e indica a
correção, em vez de estourar um traceback — e a recuperação, que é a parte
avaliada do trabalho, continua funcionando normalmente.

> **A chave nunca entra no projeto entregue.** `.env.local` está no
> `.gitignore`, e `ferramentas/montar_entrega.py` tem duas travas: recusa
> arquivos com nome de segredo **e** varre o conteúdo de todos os arquivos de
> texto atrás de algo que pareça uma chave — se achar, aborta sem gerar o ZIP.

### 6. Gerar o ZIP de entrega

```bash
python ferramentas/montar_entrega.py
```

---

## Estrutura

```
exercicio01/
├── README.md                     este arquivo
├── RELATORIO_TECNICO.md          relatório (resultados, limitações, análise crítica)
├── RELATORIO_TECNICO.docx        mesma coisa, para entrega
├── PESQUISA_TECNOLOGICA.md       alternativas pesquisadas, fontes e justificativa
├── REGISTRO_USO_IA.md            registro de uso de IA
├── requirements.txt
├── app_streamlit.py
├── .env.local.exemplo            modelo de configuração (sem chave)
├── .gitignore              interface de demonstração
│
├── docs/                         acervo fornecido (não modificado)
│   ├── documentos/               manuais completos — fonte do experimento
│   ├── doc-Simplificados/        só os trechos — usado para validar o catálogo
│   ├── perguntas_teste.csv       as 16 perguntas
│   └── Situação de Aprendizagem.pdf
│
├── dados/
│   ├── trechos.csv               catálogo dos 18 trechos (gerado)
│   └── referencia_relevancia.csv gabarito do grupo, com justificativa
│
├── src/
│   ├── texto.py                  normalização PT-BR, radicalizador
│   ├── corpus.py                 leitura do acervo e catálogo
│   ├── recuperador_lexical.py    baseline
│   ├── recuperador_semantico.py  LSA local + backend Gemini
│   ├── avaliador.py              métricas e análise de erros
│   ├── executar_comparacao.py    experimento oficial
│   ├── sensibilidade.py          sensibilidade e ablação
│   ├── config.py                 leitura da chave de API (.env.local)
│   └── rag.py                    RETRIEVAL / AUGMENTATION / GENERATION
│
├── ferramentas/
│   ├── montar_entrega.py         gera o ZIP, com varredura de segredos
│   └── md_para_docx.py           converte o relatório para DOCX
│
└── resultados/                   CSVs gerados
```

---

## Reprodutibilidade

O backend padrão é determinístico: empates são desfeitos por ID e não há
amostragem. Rodar duas vezes produz exatamente os mesmos CSVs. Não há download
de modelo nem chamada de rede.

---

## Avisos

Todos os procedimentos, códigos e valores dos documentos são **fictícios e de
uso exclusivamente educacional**. Não aplicar em máquinas reais.

A similaridade **não certifica** correção, atualidade nem suficiência do trecho
— o relatório mostra um caso em que uma pergunta **sem resposta no acervo**
pontua mais alto que uma pergunta que o sistema acerta. Para decisões críticas,
exija procedimentos oficiais e revisão humana.
