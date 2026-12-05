# Pesquisa de alternativas tecnológicas e justificativa da escolha

*Etapas 3 e 4 do escopo obrigatório.*

A pergunta que guiou a pesquisa **não** foi "qual é a tecnologia mais moderna?",
e sim "qual método recupera evidências melhores neste conjunto de testes, dentro
das restrições reais do laboratório?".

---

## 1. Restrições levantadas antes de pesquisar

| Restrição | Situação no laboratório |
|---|---|
| Instalação | Máquinas da escola, sem privilégio de administrador garantido |
| Internet | Pode estar bloqueada ou instável durante a aula/avaliação |
| Custo | Orçamento zero; não há cartão para API paga |
| Privacidade | O enunciado proíbe enviar documentos internos a APIs públicas sem autorização |
| Idioma | Acervo 100% em português, com termos técnicos e acentuação |
| Reprodutibilidade | O professor precisa rodar o projeto e obter os mesmos números |

Essas seis linhas são os critérios de decisão exigidos pelo item 4 do escopo.

---

## 2. Alternativas investigadas

### Alternativa A — `sentence-transformers` com `paraphrase-multilingual-MiniLM-L12-v2`

Biblioteca local de embeddings neurais. O modelo gera vetores densos de 384
dimensões, cobre cerca de 50 idiomas (inclusive português), tem ~118 M de
parâmetros e licença Apache-2.0. O arquivo de pesos principal tem cerca de
471 MB no repositório oficial, e o limite de entrada é de 128 tokens.

- **A favor:** é a alternativa com melhor qualidade semântica real; entende
  paráfrase de forma genuína; roda offline *depois* de baixado; gratuito.
- **Contra:** não está instalado no ambiente, e a instalação puxa PyTorch
  (vários GB). O download do modelo exige internet na primeira execução.
  O limite de 128 tokens truncaria parte dos parágrafos de contexto.
- **Veredito:** tecnicamente a melhor, **operacionalmente inviável aqui** —
  um laboratório sem internet ou sem permissão de instalação não reproduz o
  experimento, e reprodutibilidade é critério de avaliação.

### Alternativa B — API de embeddings do Google (`gemini-embedding-001`)

Serviço gerenciado, acessível pela biblioteca `google-genai`, que **já está
instalada** neste ambiente.

- **A favor:** qualidade alta, nada para instalar, suporte a português,
  `task_type` dedicado para recuperação (`RETRIEVAL_DOCUMENT` /
  `RETRIEVAL_QUERY`).
- **Contra:** custa US$ 0,15 por milhão de tokens de entrada; **exige
  internet**; exige chave de API, que o enunciado proíbe entregar no ZIP; e
  envia o conteúdo dos documentos a um serviço externo — exatamente o que a
  seção "Segurança e limites" manda evitar sem autorização.
- **Veredito:** viável como **extensão opcional**, não como base do
  experimento oficial.

### Alternativa C — Embeddings locais por Análise Semântica Latente (LSA)

TF-IDF + decomposição em valores singulares (SVD), implementada sobre `numpy`.
É a técnica clássica de recuperação semântica (Deerwester et al., 1990): a SVD
projeta termos e documentos num espaço latente de baixa dimensão onde palavras
que aparecem nos mesmos contextos ficam próximas, mesmo sem nunca coocorrerem
na mesma frase.

- **A favor:** zero instalação (`numpy` já está presente), zero custo, zero
  internet, zero envio de dados a terceiros, execução em menos de um segundo,
  resultado determinístico e portanto perfeitamente reproduzível.
- **Contra:** é "semântica distribucional", não compreensão de linguagem. Só
  aprende relações que **estejam no corpus**; um termo da pergunta que não
  exista no vocabulário do acervo não contribui em nada. Não generaliza para
  documentos novos sem refazer a decomposição.
- **Veredito:** **escolhida para o experimento oficial.**

---

## 3. Decisão e justificativa

| Critério | A — sentence-transformers | B — API Gemini | **C — LSA local** |
|---|---|---|---|
| Instalação | ~GB, PyTorch | nenhuma | **nenhuma** |
| Custo | zero | US$ 0,15/M tokens | **zero** |
| Internet | no 1º download | **sempre** | **nunca** |
| Privacidade | documentos ficam locais | documentos saem da rede | **ficam locais** |
| Português | bom (50 idiomas) | bom | **bom, com adaptação** |
| Reprodutibilidade | depende do download | depende da API e da versão do modelo | **determinística** |
| Qualidade semântica | **alta** | **alta** | média, limitada ao corpus |

**Escolha: alternativa C (LSA local) como método oficial, com a alternativa B
disponível como backend opcional** (`--backend gemini`), para quem tiver chave e
autorização. Assim o trabalho cumpre o item 4 — justificar instalação, custo,
privacidade, idioma e dependência de internet — sem abrir mão de demonstrar a
opção de serviço.

Trocamos deliberadamente qualidade semântica máxima por **reprodutibilidade e
conformidade com as restrições de segurança do enunciado**. A seção 8 do
relatório mede o preço dessa troca.

### Duas adaptações feitas para o português

A LSA pura falhou em casos previsíveis durante o protótipo, e as correções
estão registradas porque mudam a leitura dos resultados:

1. **Radicalizador leve** (`src/texto.py`), para unir "lubrificante" e
   "lubrificação" no mesmo radical `lubrific`.
2. **N-gramas de caractere (4 e 5)** somados aos radicais. Motivo concreto: na
   Q04 a pergunta usa "tremer" e o acervo usa "tremor"; os radicais ficam
   diferentes (`trem` × `tremor`), mas os n-gramas `#trem`/`#treme` religam os
   dois. É técnica padrão para línguas de morfologia rica, aplicada ao corpus
   inteiro e não pergunta a pergunta.

---

## 4. Fontes consultadas

1. Cartão do modelo `paraphrase-multilingual-MiniLM-L12-v2` — Hugging Face.
   <https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2>
2. Arquivos e tamanho dos pesos do mesmo modelo — Hugging Face.
   <https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2/tree/main>
3. Especificações resumidas (118 M parâmetros, 384 dimensões, 50 idiomas).
   <https://www.promptlayer.com/models/paraphrase-multilingual-minilm-l12-v2>
4. "Gemini Embedding now generally available in the Gemini API" — Google
   Developers Blog (preço de US$ 0,15 por 1 M de tokens de entrada).
   <https://developers.googleblog.com/en/gemini-embedding-available-gemini-api/>
5. Documentação oficial de embeddings da API Gemini (`task_type`, limites).
   <https://ai.google.dev/gemini-api/docs/embeddings>
6. Deerwester, S. et al. "Indexing by Latent Semantic Analysis". *Journal of
   the American Society for Information Science*, v. 41, n. 6, 1990 — artigo
   fundador da LSA.
7. Documentação do `numpy.linalg.svd`.
   <https://numpy.org/doc/stable/reference/generated/numpy.linalg.svd.html>

*Consultas realizadas em dezembro de 2026. Preços e tamanhos de modelo mudam;
confira a fonte oficial antes de reutilizar os números.*
