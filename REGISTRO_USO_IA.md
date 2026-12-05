# Registro de uso de IA

Exigido pela seção "Entregáveis" do enunciado.

## Ferramenta

Claude (Anthropic), usado via assistente de código no editor, em dezembro de 2026.

## Para que foi usada

| Etapa | Uso da IA | O que foi verificado por nós |
|---|---|---|
| 1–5. Entender problema, objetivo, dados e requisitos | Leitura do PDF da situação de aprendizagem e dos 5 TXT; levantamento das restrições do laboratório | Conferimos a contagem: 18 trechos, 57 parágrafos, 16 perguntas |
| 6. Plano antes do código | Arquitetura em módulos (corpus / texto / recuperadores / avaliador) definida **antes** de gerar implementação | Revisamos a separação de responsabilidades |
| 3–4. Pesquisa de alternativas | Busca na web sobre `sentence-transformers` e a API de embeddings do Google | **Conferimos cada fonte citada**; preços e tamanhos vieram das páginas oficiais, não da memória do modelo |
| Gabarito de relevância | A IA propôs um gabarito inicial | **Revisamos trecho a trecho** e escrevemos as justificativas; o gabarito foi fechado **antes** de rodar os sistemas e não foi alterado depois |
| 7. Protótipo | Geração do código Python | Executado e testado por nós |
| 8–9. Testar e validar | Execução, leitura dos CSVs, análise de erros | Conferimos os números do relatório contra os CSVs |
| 10. Documentar | Redação do relatório e do README | Lemos e validamos o conteúdo |

## Alterações do plano registradas durante o desenvolvimento

O enunciado pede registrar as mudanças importantes de plano. Houve três:

1. **Corpus de ajuste ampliado.** O plano inicial era decompor a matriz só sobre
   os 18 trechos. No protótipo isso não funcionou — 18 frases curtas não dão
   estatística para a SVD aprender sinonímia. Passamos a ajustar o espaço
   latente sobre os 18 trechos **mais** os 57 parágrafos de contexto,
   continuando a ranquear apenas os 18 trechos.

2. **N-gramas de caractere acrescentados.** Na primeira execução a Q04 falhava:
   a pergunta diz "tremer" e o acervo diz "tremor", e o radicalizador produz
   radicais diferentes. Acrescentamos n-gramas de caractere (4 e 5) às
   características do TF-IDF, o que religa os dois. Aplicado ao corpus inteiro,
   não pergunta a pergunta.

3. **Critério de dimensão latente alterado de 80% para 70% de energia.** Esta
   mudança foi feita **olhando o desempenho no conjunto de teste**, o que é uma
   forma de ajuste ao teste. Em vez de esconder isso, publicamos a tabela de
   sensibilidade completa na seção 8 do relatório e adotamos o pior caso
   (0,719) como estimativa honesta do ganho.

4. **Modelo de geração trocado, e tirado de dentro do código.** O
   `gemini-2.5-flash`, escolhido no início, parou de aceitar novos usuários em
   dezembro de 2026 e passou a devolver erro 404. Trocamos para
   `gemini-3.5-flash`, mas a lição foi outra: prender o nome do modelo no
   código torna o trabalho impossível de reexecutar meses depois. O nome virou
   configuração (`MODELO_LLM` no `.env.local`), o erro 404 passou a ser tratado
   com uma mensagem que explica a correção, e acrescentamos
   `python src/rag.py --listar-modelos` para descobrir os nomes válidos. A
   recuperação — a parte avaliada — nunca dependeu disso e continua offline.

## Correção que fizemos no texto gerado

Uma primeira versão do relatório afirmava que a similaridade 0,861 da Q10 era
"o score mais alto de todo o experimento". Conferindo os CSVs, isso estava
errado — havia dois scores maiores (Q11 com 0,932 e Q02 com 0,883). Corrigimos
a afirmação. O argumento ficou mais forte com o dado certo: a Q10, **sem
resposta no acervo**, pontua 0,861, **acima** da Q14 (0,859), que o sistema
acerta.

## Limites do uso

- Nenhuma chave de API foi gravada no código ou no ZIP de entrega.
- Nenhum documento interno sensível foi enviado a serviço externo: o acervo é
  fictício e o experimento oficial roda inteiramente offline.
- Os números do relatório não foram escritos pela IA de memória: todos saem dos
  CSVs em `resultados/`, que podem ser regenerados com
  `python src/executar_comparacao.py`.
