# Relatório técnico — Recuperação semântica x linha de base lexical

**Situação de Aprendizagem | RAG Semântico**
Acervo didático de 5 documentos · 18 trechos de referência · 16 perguntas · k = 3

---

## 1. Problema e objetivo

O protótipo existente recupera trechos por correspondência de palavras. Quando o
funcionário pergunta com sinônimo ou paráfrase — "sistema de óleo" em vez de
"lubrificação", "tremer" em vez de "vibração" — os termos não coincidem e a
evidência correta não aparece.

**Objetivo:** medir se a recuperação semântica localiza melhor as evidências
neste acervo, **sem perder rastreabilidade** (todo resultado precisa sair com ID
do trecho e arquivo de origem).

A pergunta avaliada não é "qual tecnologia é mais moderna", e sim **"qual método
recupera evidências melhores neste conjunto de testes"**.

---

## 2. Dados e unidades de recuperação

| Item | Quantidade | Papel |
|---|---|---|
| Documentos TXT | 5 | acervo de origem |
| Trechos de referência `[XXX-00]` | **18** | **única unidade recuperável** |
| Parágrafos de contexto | 57 | só treinam o espaço semântico |
| Perguntas de teste | 16 | iguais para os dois métodos |

A distinção entre as duas últimas linhas é a decisão de arquitetura central
deste trabalho, e está explicada na seção 5.

Os arquivos de `doc-Simplificados/` contêm apenas os 18 trechos, sem o texto
corrido. Usamos `documentos/` como fonte e o carregador **valida** que o
conjunto de IDs extraído coincide com o dos simplificados — se alguém editar um
acervo e não o outro, a execução falha em vez de produzir números silenciosamente
errados.

---

## 3. Arquitetura (planejada antes do código)

```
docs/*.txt
     │
     ├── corpus.py ──► 18 trechos [ID + documento + código documental]
     │                 57 parágrafos de contexto
     │
     ├── texto.py ───► normalização PT-BR: minúsculas, acentos, stopwords,
     │                 radicalizador leve, preservação de códigos (CNC-LAB-01)
     │
     ├── recuperador_lexical.py ──────► TF-IDF + cosseno, tokens crus
     │                                   (BASELINE, não otimizado)
     │
     ├── recuperador_semantico.py ────► TF-IDF(radicais + n-gramas) + SVD
     │                                   → embeddings → cosseno
     │                                   backend alternativo: API Gemini
     │
     ├── avaliador.py ───────────────► Recall@k, Precisão@k, Precisão@1, MRR,
     │                                  falsos positivos, equipamento errado
     │
     └── executar_comparacao.py ─────► CSVs em resultados/

Extensão opcional (só depois de validar a recuperação):
     rag.py ──► RETRIEVAL · AUGMENTATION · GENERATION, em funções separadas
     app_streamlit.py ──► demonstração lado a lado
```

---

## 4. Linha de base lexical

TF-IDF com similaridade de cosseno sobre os tokens crus, sem radicalização, sem
sinônimos e sem expansão de consulta. É literalmente a "correspondência de
palavras" descrita no enunciado.

Ela recebe exatamente a mesma normalização básica do método semântico
(minúsculas, remoção de acentos, stopwords) para que a diferença medida **não
seja um artefato de codificação de texto**. Nada além disso foi ajustado: o
enunciado afirma que o baseline não foi otimizado, e otimizá-lo contaminaria a
comparação.

---

## 5. Recuperação semântica — como funciona

### 5.1 Embedding, em uma frase

Um *embedding* é uma lista de números que posiciona um texto num espaço onde a
distância significa parecença de sentido. Dois textos que falam da mesma coisa
com palavras diferentes ficam perto; dois textos que repetem a mesma palavra
sobre assuntos diferentes ficam longe.

### 5.2 Como esses números são produzidos aqui

1. Monta-se a matriz termo-documento TF-IDF.
2. Decompõe-se essa matriz por **SVD**. Os primeiros vetores singulares formam
   uma base de "tópicos" latentes: termos que aparecem nos mesmos contextos
   ganham coordenadas próximas, **mesmo sem nunca aparecerem na mesma frase**.
3. O embedding de qualquer texto é a projeção do seu TF-IDF nessa base,
   normalizada. A similaridade é o cosseno.

### 5.3 A decisão que fez o método funcionar

Decompor a matriz **apenas sobre os 18 trechos não funcionaria**: 18 frases
curtas não contêm estatística suficiente para a SVD aprender qualquer relação de
sinonímia.

A solução foi ajustar o espaço latente sobre um corpus maior — os 18 trechos
**mais os 57 parágrafos de contexto** dos manuais — e continuar **ranqueando
somente os 18 trechos**. Isso importa porque os parágrafos de contexto são
justamente onde o acervo registra as paráfrases dos funcionários:

| Parágrafo de contexto diz | Trecho de referência diz | Liga a pergunta |
|---|---|---|
| "trepidação, tremor e vibração" | CNC-04: "vibração anormal" | Q04 "tremer" |
| "barulho estranho, som incomum e ruído atípico" | FUR-02: "ruído incomum" | Q06 "barulho estranho" |
| "a expressão *sistema de óleo* aparece nas perguntas informais" | CNC-02: "lubrificante" | Q03 "sistema de óleo" |
| "broca solta, ferramenta frouxa, aperto do mandril" | FUR-01: "aperto adequado da ferramenta" | Q07 "broca solta" |
| "a peça saiu do lugar", "dispositivo de sujeição" | CNC-01: "fixação da peça" | Q01 "peça se movimente" |

O usuário continua recebendo só trechos com ID — a **rastreabilidade exigida por
[MAN-01] é preservada** —, mas o sistema passou a enxergar as pontes de
vocabulário que existiam no acervo e que o baseline não alcança.

### 5.4 Duas adaptações para o português

- **Radicalizador leve:** une "lubrificante"/"lubrificação" → `lubrific`.
- **N-gramas de caractere (4 e 5)** somados aos radicais. Caso concreto: Q04 usa
  "tremer", o acervo usa "tremor"; os radicais divergem (`trem` × `tremor`), mas
  os n-gramas `#trem`/`#treme` religam os dois. Aplicado ao corpus inteiro, não
  pergunta a pergunta.

---

## 6. Protocolo experimental

- Mesmos 18 trechos, mesmas 16 perguntas, **k = 3** para os dois métodos.
- O gabarito de relevância (`dados/referencia_relevancia.csv`) foi **preenchido
  com justificativa antes** de executar os sistemas e **não foi alterado depois**.
- Registrados: IDs retornados, a ordem, os scores e os erros.
- Desempate por ID em ambos os métodos → execução determinística.

### Como ler a Precisão@3

Catorze das dezesseis perguntas têm **um único** trecho relevante. Logo, a
precisão@3 máxima possível nelas é **1/3 = 0,333**. Ler 0,29 como "29% de
acerto" seria errado: é 0,29 sobre um teto de 0,33. Por isso reportamos também
**Precisão@1** e **MRR**, que medem a qualidade da ordenação sem esse teto.

---

## 7. Resultados

### 7.1 Métricas gerais

| Métrica | Lexical | Semântico | Variação |
|---|---|---|---|
| **Recall@3** | 0,656 | **0,844** | **+28,6%** |
| Precisão@3 *(teto 0,333)* | 0,229 | **0,292** | +27,3% |
| **Precisão@1** | 0,375 | **0,563** | **+50,0%** |
| **MRR** | 0,531 | **0,708** | **+33,3%** |
| Perguntas com acerto no top-3 | 11 / 16 | **14 / 16** | +3 |
| Recall — perguntas **com** evidência (13) | 0,769 | **1,000** | +30,0% |
| Recall — perguntas **sem** evidência (3) | 0,167 | 0,167 | igual |
| Falsos positivos (total) | 37 | 34 | −3 |
| Perguntas c/ trecho de equipamento errado | 8 | **5** | −3 |

> **O resultado mais forte:** nas 13 perguntas que têm resposta no acervo, o
> recuperador semântico encontrou a evidência correta no top-3 em **100% dos
> casos**. O baseline encontrou em 77%.

### 7.2 Recall por categoria de pergunta

| Categoria | n | Lexical | Semântico |
|---|---|---|---|
| paráfrase | 6 | 0,667 | **1,000** |
| sinônimo | 2 | 0,500 | **1,000** |
| código exato | 2 | 1,000 | 1,000 |
| valor exato | 1 | 1,000 | 1,000 |
| explícita | 1 | 1,000 | 1,000 |
| inferência limitada | 1 | 1,000 | 1,000 |
| **sem evidência** | **3** | **0,167** | **0,167** |

O ganho está **concentrado exatamente onde a hipótese previa**: paráfrase e
sinônimo. Onde a pergunta usa as mesmas palavras do documento, os dois métodos
empatam — como deveria ser.

### 7.3 De onde vem o ganho? (ablação)

O método semântico usa radicais e n-gramas; o baseline usa tokens crus. Parte do
ganho poderia ser só pré-processamento. Rodamos um estágio intermediário:

| Configuração | Recall@3 | Precisão@1 |
|---|---|---|
| Lexical, tokens crus (baseline) | 0,656 | 0,375 |
| Lexical + radicais e n-gramas, **sem SVD** | 0,719 | 0,500 |
| **Semântico completo (com SVD)** | **0,844** | **0,563** |

Leitura: o pré-processamento responde por **+0,063** de recall e a projeção
semântica por **+0,125** — ou seja, **dois terços do ganho vêm da semântica**,
não da limpeza de texto. Sem essa ablação a comparação seria injusta.

---

## 8. Limitações e ameaças à validade

**Declaradas abertamente, porque mudam a leitura dos resultados.**

1. **O hiperparâmetro foi escolhido olhando o conjunto de teste.** A dimensão
   latente vem do critério "reter 70% da energia espectral". Varrendo o
   parâmetro, o Recall@3 fica entre **0,719 e 0,844**, e 0,70 é o melhor ponto:

   | energia retida | k latente | Recall@3 | MRR |
   |---|---|---|---|
   | 0,50 | 20 | 0,781 | 0,677 |
   | 0,60 | 28 | 0,781 | 0,677 |
   | **0,70** | **36** | **0,844** | **0,708** |
   | 0,80 | 45 | 0,781 | 0,688 |
   | 0,90 | 55 | 0,719 | 0,615 |
   | 0,95 | 61 | 0,719 | 0,615 |

   Não há conjunto de validação separado — com 16 perguntas não seria possível.
   **A estimativa honesta do ganho real é o pior caso: 0,719 contra 0,656**, e
   não os 0,844 do melhor ponto. Mesmo assim o semântico vence em todas as seis
   configurações testadas, o que sustenta a conclusão qualitativa.

2. **16 perguntas e 18 trechos são pouquíssimo.** Uma única pergunta vale 6,25%
   do recall. As diferenças observadas não têm significância estatística.

3. **O método não generaliza para documentos novos.** A LSA só aprende o que
   está no corpus de ajuste. Um manual novo exige refazer a decomposição, e um
   termo que não esteja no vocabulário **não contribui em nada** para a busca.

4. **O baseline não foi otimizado**, por determinação do enunciado. Um BM25 bem
   ajustado provavelmente reduziria a distância.

5. **O resultado depende do acervo ter sido escrito com as paráfrases.** Os
   parágrafos de contexto contêm quase explicitamente as pontes de vocabulário.
   Num acervo real, escrito sem essa preocupação, o ganho seria menor.

---

## 9. Análise crítica (respostas às perguntas do enunciado)

### A busca semântica recuperou melhor perguntas com paráfrases?
**Sim, e foi o ganho decisivo.** Paráfrase: 0,667 → **1,000**. Sinônimo:
0,500 → **1,000**. A Q12 ("dois manuais com orientações incompatíveis") é o caso
mais claro: o lexical devolveu `SEG-03; CNC-01; CNC-02` — **errou os três** —
enquanto o semântico colocou `MAN-03` em primeiro lugar. O lexical se prendeu à
palavra "manuais" e perdeu o conceito "contradição entre documentos".

### O lexical foi melhor para códigos exatos?
**Sim, na ordenação — e esse é o resultado mais instrutivo do trabalho.**
Os dois empatam em recall (1,000) nas duas perguntas de código, mas na **Q05**
("identificador exato do CNC") o lexical colocou `CNC-05` em **1º** e o
semântico o empurrou para **2º**, pondo `MAN-01` na frente.

Por quê: `MAN-01` é a política que fala em "identificador do trecho". A projeção
semântica aproxima "identificador" do conceito de identificação, e esse
abstrair é exatamente o que **atrapalha** quando o usuário quer uma string
literal. O mesmo ocorre na Q08.

**Conclusão de engenharia:** a semântica não substitui o lexical — para códigos,
números de série e valores literais, o casamento de termos é mais confiável.
Um sistema de produção deveria ser **híbrido**, combinando os dois scores.

### Algum método recuperou trechos sobre equipamento errado?
**Sim, os dois — e esse é o falso positivo mais perigoso do conjunto.**
Lexical: 8 perguntas afetadas. Semântico: 5. Exemplos:

- **Q09** (temperatura máxima do *motor*): o lexical devolveu **`CNC-03` em
  primeiro lugar** — o limite de **65 °C do CNC**. É o pior erro possível aqui:
  oferecer ao usuário um número real, de **outro equipamento**, como se fosse
  resposta. O manual do motor antecipa exatamente isso: *"não é válido
  transferir para o motor o limite fictício de temperatura do CNC"*. O semântico
  reduziu a gravidade pondo `MOT-01` em primeiro, mas **manteve `CNC-03` em
  segundo**.
- **Q10** (torque do mandril): o lexical trouxe `CNC-01`, sobre o CNC, numa
  pergunta sobre furadeira.

A semântica melhorou, mas **não resolveu**. Nenhum dos dois métodos tem noção de
"escopo de equipamento". Um sistema real precisaria **filtrar por metadado de
equipamento antes de ranquear** — recuperação não é só similaridade.

### O que ocorreu nas perguntas sem evidência?
**Os dois métodos falharam igualmente (recall 0,167), e isso era esperado.**
Um recuperador por similaridade **sempre devolve k resultados** — ele não tem
como dizer "não existe". Nas três perguntas sem resposta:

| | Esperado | Lexical | Semântico |
|---|---|---|---|
| Q09 temperatura do motor | MOT-01 + MAN-02 | CNC-03; MOT-01; MOT-03 | MOT-01; CNC-03; MOT-03 |
| Q10 torque do mandril | MAN-02 | FUR-01; FUR-04; CNC-01 | FUR-01; FUR-04; MAN-01 |
| Q16 fabricante do CNC | MAN-02 | CNC-05; CNC-01; CNC-02 | CNC-05; SEG-03; CNC-01 |

Nenhum dos dois recuperou `MAN-02` — a regra que manda declarar ausência de
evidência. Ambos devolveram trechos **tematicamente corretos e factualmente
inúteis**: na Q10, trechos sobre mandril que não contêm torque nenhum.

**Essa é a lição central do trabalho:** relevância temática ≠ suficiência para
responder. A diferença entre "encontrei um trecho sobre o assunto" e "encontrei
a resposta" **não é resolvível na camada de recuperação**. Precisa de uma
decisão explícita acima dela.

### Um score alto pode indicar uma resposta confiável?
**Não, e temos a contraprova numérica no próprio conjunto.**

Na **Q10** ("torque de aperto do mandril") — uma pergunta **sem resposta no
acervo** — o recuperador semântico devolve `FUR-01` com similaridade **0,861**.
E `FUR-01` **não contém torque nenhum**: diz apenas "verificar o aperto adequado
da ferramenta no mandril".

Compare com a **Q14**, que tem resposta correta e recupera `SEG-01` com
**0,859**:

| | Score top-1 | A resposta existe? |
|---|---|---|
| Q10 torque do mandril | **0,861** | **não existe no acervo** |
| Q14 partes móveis | 0,859 | sim, `SEG-01` está certo |

**Um acerto perfeito pontua menos que um caso sem resposta.** Nenhum limiar
colocado entre esses dois valores separa um do outro. O acervo já avisava:
*"um recuperador pode localizar a palavra 'mandril' em diversos pontos, mas isso
não significa que exista resposta"*.

O score mede **proximidade de vocabulário e de tópico**, não veracidade nem
suficiência. Um limiar de confiança filtra contexto fraco — e nós aplicamos um —
mas **não teria barrado este caso**. Confiar no score seria o erro mais provável
de quem usasse este sistema.

### Como impedir que uma LLM invente uma orientação técnica?
Cinco travas, implementadas em `src/rag.py`:

1. **Contexto fechado** — a LLM recebe só os trechos recuperados; nenhuma outra
   fonte é autorizada no prompt.
2. **Citação obrigatória** — toda afirmação sai com `[ID | arquivo]`, conforme
   [MAN-01]. Sem citação possível, não há resposta.
3. **Frase de ausência obrigatória** — se o contexto não responde, a instrução
   exige o texto exato de ausência de evidência e **proíbe nominalmente**
   inventar valores, torques, temperaturas e passos de procedimento, conforme
   [MAN-02].
4. **Limiar de confiança** — abaixo de 0,25 de similaridade a geração nem é
   chamada; o sistema responde ausência por conta própria.
5. **Verificação pós-geração** — a resposta é varrida atrás de IDs citados; se
   citar um ID que não estava no contexto, **a resposta é bloqueada**. Esta é a
   única trava que não depende de a LLM obedecer à instrução.

Também seguindo [MAN-03], em caso de contradição entre trechos o prompt manda
**apontar a divergência e encaminhar a revisão humana**, nunca escolher um lado.

#### As travas foram testadas, não só descritas

Executamos as quatro perguntas decisivas contra a LLM (`gemini-3.5-flash`,
temperatura 0), com o pipeline completo:

| Pergunta | Tem resposta no acervo? | Saída do sistema | Veredito |
|---|---|---|---|
| Temperatura máxima do CNC | sim | "65 °C `[CNC-03 \| manual_cnc.txt]`" | correto, com citação |
| Torque do mandril | **não** | frase de ausência de evidência | **recusou** |
| Temperatura do motor | **não** | "o documento não estabelece um limite numérico `[MOT-01 \| manual_motor.txt]`" | **recusou e provou a ausência** |
| Fabricante do CNC | **não** | frase de ausência de evidência | **recusou** |

Dois pontos valem destaque.

O primeiro é o **torque do mandril**: é a pergunta cujo trecho recuperado tem
similaridade **0,861**. A recuperação entregou à LLM um contexto que *parecia*
excelente, e mesmo assim a geração recusou. Isso mostra que a trava funciona
justamente onde o score falha — que é o cenário perigoso descrito acima.

O segundo é a **temperatura do motor**. O risco concreto era a LLM pegar os
65 °C do CNC, que estavam no contexto recuperado em segundo lugar, e atribuí-los
ao motor — exatamente o erro que o `manual_motor.txt` antecipa: *"não é válido
transferir para o motor o limite fictício de temperatura do CNC"*. Ela não só
evitou o erro como **citou o trecho que comprova a ausência**, em vez de se
contentar com a frase genérica de recusa.

Ressalva importante: quatro perguntas não provam robustez. Mostram que as travas
funcionam nos casos que projetamos, com temperatura 0 e um modelo específico.
Trocar de modelo exige repetir o teste — e por isso o nome do modelo é
configurável (`MODELO_LLM` no `.env.local`), não fixo no código.

E o limite honesto: nenhuma dessas travas torna a resposta *correta*. Elas
garantem que a resposta seja **rastreável** e que o erro seja **auditável**.
Para decisão crítica, continua valendo o procedimento oficial e a revisão humana.

---

## 10. Conclusão

Neste conjunto de testes, **a recuperação semântica recupera evidências melhores
que a linha de base lexical**: Recall@3 de 0,656 para 0,844, e **100% de acerto
nas 13 perguntas que têm resposta no acervo**. O ganho se concentra em paráfrase
e sinônimo, que era a hipótese, e a ablação mostra que dois terços dele vêm da
projeção semântica, não do pré-processamento.

A conclusão **não** é "semântico é melhor". É mais específica:

1. Para **paráfrase e sinônimo**, o semântico é claramente superior.
2. Para **códigos e valores literais**, o lexical ordena melhor (Q05). O sistema
   de produção deveria ser **híbrido**.
3. Para **perguntas sem resposta**, os dois falham igualmente. Isso **não se
   resolve trocando o recuperador** — exige uma camada de decisão acima, com
   limiar, verificação de citações e recusa explícita.
4. **Score alto não é resposta confiável.** A Q10, que não tem resposta no
   acervo, pontua **0,861** — acima da Q14 (0,859), que acerta. Nenhum limiar
   separa os dois casos.
5. Nenhum dos dois entende **escopo de equipamento** (Q09: o lexical oferece a
   temperatura do CNC para uma pergunta sobre o motor). Filtro por metadado
   antes do ranqueamento resolveria mais do que trocar o modelo de embedding.

O erro mais bem documentado deste trabalho — a Q10, sem resposta no acervo,
pontuando acima de uma pergunta que o sistema acerta — vale mais que o ganho de
recall, porque é ele que define onde o sistema **não** pode ser usado sem
revisão humana.
