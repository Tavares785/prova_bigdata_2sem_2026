# Análise dos resultados

Fonte dos números: saídas reais dos estágios (`./run.sh`) em
`docs/dados/amostra/` e `docs/dados/escala/`, e as métricas calculadas por
`docs/scripts/calcular_numeros.py` em `docs/dados/numeros.json`. A escala é
o volume padrão do gerador (5.000.000 de eventos, seed 42), processada
localmente. O que depende da execução na AWS está marcado como
**[PENDENTE]**.

## 1. Resultados na amostra

Saída do `pipeline` (`pipeline_summary.json`), conferida estágio a estágio:

| Indicador | Valor | Estágio |
|---|---|---|
| `event_counts` | view 40 · add_to_cart 14 · purchase 6 | `stream` |
| `products_por_categoria` | eletronicos 4 · livros 3 · moda 3 | `nosql` |
| `usuarios_com_receita` | 6 (de 39 usuários com algum evento) | `rdd` |
| receita por categoria | eletronicos 679,58 · livros 885,52 · moda 251,16 | `sql` |
| `categorias_ranqueadas` | livros, eletronicos, moda | `dw` |
| participação (`pct_share`) | 48,76% · 37,42% · 13,83% (soma 100,01%) | `viz` |
| `top_category` | livros | `dw` |
| `ml_accuracy` | 0,9444 | `ml` |
| `sentiment_counts` | neg 10 · neu 3 · pos 2 | `nlp` |
| palavras distintas nos títulos | 14 (mais frequentes: premium e umbrella, 4 cada) | `wordcount` |

Só 3 das 5 categorias aparecem, porque os 10 produtos da amostra caíram em
3 delas. A soma das participações dá 100,01% por causa do arredondamento de
cada linha em 2 casas, como pede o contrato (`docs/DECISOES.md`, seção viz).

## 2. Resultados em escala (5 milhões de eventos)

| Indicador | Valor | Origem |
|---|---|---|
| eventos por tipo | view 3.002.011 (60,04%) · add_to_cart 1.497.651 (29,95%) · purchase 500.338 (10,01%) | Parquet + gold `funil_por_categoria` (as duas batem) |
| produtos por categoria | casa 50.240 · eletronicos 50.217 · esporte 49.497 · livros 49.879 · moda 50.167 | `nosql` |
| usuários com receita | 50 (todos) | `rdd` |
| top categorias (`rank`) | 1 casa · 2 eletronicos · 3 moda · 4 livros · 5 esporte | `dw` |
| acurácia do modelo | **0,8112** | `ml` |
| sentimentos | neg 416.584 · neu 416.760 · pos 416.656 | `nlp` |
| palavras distintas nos títulos | 18 (vocabulário fechado do gerador) | `wordcount` |

Receita por categoria (`sql`, igual valor a valor à gold `receita_por_categoria`
do job ETL local e ao modelo dimensional):

| rank | categoria | receita (R$) | participação |
|---:|---|---:|---:|
| 1 | casa | 25.766.547,13 | 20,20% |
| 2 | eletronicos | 25.745.953,17 | 20,18% |
| 3 | moda | 25.674.345,26 | 20,12% |
| 4 | livros | 25.315.759,77 | 19,84% |
| 5 | esporte | 25.076.682,32 | 19,66% |

Tempos nesta máquina (2 vCPU, `./run.sh`, incluindo a partida da JVM): sql
8,9 s; rdd 14,8 s; ml 39,3 s; nlp 4,3 s; job ETL completo (silver +
quarentena + gold) 78,5 s. O job aceitou 100% dos registros (nenhum vai para
a quarentena com os dados do gerador).

**Amostra × escala.** O ranking muda por completo: livros, 1º na amostra, é
4º na escala, e as participações passam de 48,76/37,42/13,83% para cerca de
20% cada. Com 6 compras, a amostra serve para **testar regras**, não para
tirar conclusões de negócio. Na escala, as diferenças entre categorias são
pequenas (2,75% entre a 1ª e a 5ª) e compatíveis com o sorteio uniforme do
gerador.

**Na AWS:** [PENDENTE: tempo do Glue Job (`ExecutionTime`) com 200 mil e 5
milhões de eventos, resultado da consulta `01_gold_receita_por_categoria.sql`
no Athena (deve repetir a tabela acima) e bytes escaneados nas consultas 03
a 06, a preencher em `aws-lab/nuvem.md` seções 2.1 e 3 depois da execução no
Learner Lab].

## 3. Avaliação crítica do modelo

Estágio `ml`: `DecisionTreeClassifier(random_state=42)` sobre `price`,
`price_ratio` e `user_bucket`, prevendo `converteu`, com
`train_test_split(test_size=0.3, random_state=42)`.

### 3.1 Linha de base escolhida

**Classe majoritária ("ninguém compra"), definida no conjunto de treino.**

Por que esta: com classes desbalanceadas, é o classificador trivial que a
acurácia mais favorece, então é a régua mínima. Um modelo que não a supera
não aprendeu nada que valha usar. Ela também não olha o teste: a classe
majoritária é a do treino (0 nas duas bases). Um sorteio estratificado daria
acurácia esperada menor (0,9² + 0,1² = 0,82 com 10% de positivos), uma
régua mais fraca que esconderia o problema.

### 3.2 Resultados

![Árvore de decisão contra a linha de base](img/ml_modelo_vs_baseline.png)

| | Amostra: árvore | Amostra: linha de base | Escala: árvore | Escala: linha de base |
|---|---:|---:|---:|---:|
| linhas de teste (positivos) | 18 (2) | 18 (2) | 1.500.000 (149.927) | 1.500.000 (149.927) |
| **acurácia** | **0,9444** | 0,8889 | **0,8112** | **0,9000** |
| precisão (compra) | 1,0000 | 0,0000 | 0,0989 | 0,0000 |
| recall (compra) | 0,5000 | 0,0000 | 0,1097 | 0,0000 |
| F1 (compra) | 0,6667 | 0,0000 | 0,1040 | 0,0000 |
| acurácia no treino | 1,0000 | | 0,9995 | |

Matrizes de confusão (linhas = real, colunas = previsto; 0 = não compra,
1 = compra):

| | Amostra: árvore | Escala: árvore |
|---|---|---|
| real 0 | 16 · 0 | 1.200.281 · 149.792 |
| real 1 | 1 · 1 | 133.479 · 16.448 |

### 3.3 Leitura crítica

1. **Na escala, o modelo é pior que não fazer nada.** A acurácia de 0,8112
   fica **8,9 pontos abaixo** da linha de base (0,9000). A árvore erra
   149.792 não compras ao chamá-las de compra, para acertar só 16.448 das
   149.927 compras reais.
2. **A precisão do modelo é igual à taxa de compra.** Quando a árvore diz
   "compra", acerta 9,89% das vezes, praticamente a proporção de compras no
   teste (149.927 / 1.500.000 = 9,995%). Isso é o que se espera de um
   **palpite aleatório**: as features não carregam sinal. A causa está no
   gerador. `gerar_dados.py` sorteia `event_type` com pesos fixos (6:3:1),
   independentemente do usuário, do produto e do preço, e `price` é o preço
   de catálogo vezes um fator uniforme entre 0,9 e 1,1. Nenhuma das três
   features pode prever a compra, e o teto real do problema é a própria
   linha de base.
3. **Sobreajuste.** Sem limite de profundidade, a árvore decorou o treino:
   acurácia de 0,9995 no treino contra 0,8112 no teste, com profundidade
   143 e 644.969 folhas para 3.500.000 linhas.
4. **A acurácia de 0,9444 da amostra é enganosa.** O teste tem **18 linhas e
   2 compras**. A árvore acerta 17 e a linha de base 16: a vantagem é **uma
   única linha**, e cada linha vale 5,56 pontos de acurácia. O recall de
   0,50 é uma compra em duas. Com esse tamanho, não há como distinguir sorte
   de aprendizado. A escala mostra que foi sorte.
5. **Desbalanceamento.** `purchase` é 10,0% dos eventos na amostra (6 de 60)
   e 10,01% na escala. A acurácia premia acertar a classe dominante: 90%
   sem aprender nada. Por isso a avaliação precisa olhar **precisão, recall
   e F1 da classe rara** (todos ≈ 0,10 na escala) e a matriz de confusão,
   não só a acurácia que o contrato pede.

**O que eu mudaria** (fora da configuração fixa do contrato): divisão
estratificada (`stratify=y`) e validação cruzada; árvore com `max_depth` e
`min_samples_leaf` ajustados, ou `class_weight="balanced"`; métricas de
classe rara (F1, curva precisão-recall e AUC-PR). Principalmente,
**features com sinal**: histórico do usuário (quantas views e carrinhos
antes), tempo desde a última visita, desconto em relação ao preço de
catálogo da época. Sem isso, nenhum algoritmo supera a linha de base nestes
dados.

## 4. Por que `event_type_idx` não pode ser feature

`event_type_idx` é o índice do próprio `event_type` (0 = view,
1 = add_to_cart, 2 = purchase), e o rótulo `converteu` é definido em
`gerar_dados.py` como `1 if event_type == "purchase" else 0`. Os dois são a
**mesma informação**, como mostra a tabela cruzada calculada na escala:

| `event_type_idx` | `converteu` = 0 | `converteu` = 1 |
|---:|---:|---:|
| 0 (view) | 3.002.011 | 0 |
| 1 (add_to_cart) | 1.497.651 | 0 |
| 2 (purchase) | 0 | 500.338 |

Usar a coluna é **vazamento de rótulo** (*target leakage*). Rodei a mesma
árvore incluindo `event_type_idx`: a acurácia vai para **1,0000** na amostra
e na escala, com precisão, recall e F1 iguais a 1 e nenhum erro na matriz
de confusão. O modelo só aprende a regra "se idx = 2, então compra". Em
produção, a previsão é útil **antes** de o evento acontecer, e nesse momento
o tipo do evento é justamente o que se quer descobrir. O modelo seria
perfeito no teste e inútil no uso real. Por isso o estágio `ml` exclui a
coluna, e o teste `test_ml_nao_usa_event_type_idx` garante isso.

## 5. Sentimento calculado × rating

Tabela cruzada real (sentimento do estágio `nlp` × `rating` de
`reviews.jsonl`):

**Amostra (15 reviews)**

| sentimento | rating 1 | 2 | 3 | 4 | 5 | rating médio |
|---|---:|---:|---:|---:|---:|---:|
| neg | 5 | 5 | 0 | 0 | 0 | 1,50 |
| neu | 0 | 0 | 3 | 0 | 0 | 3,00 |
| pos | 0 | 0 | 0 | 2 | 0 | 4,00 |

**Escala (1.250.000 reviews)**

| sentimento | rating 1 | 2 | 3 | 4 | 5 | rating médio |
|---|---:|---:|---:|---:|---:|---:|
| neg | 207.701 | 208.883 | 0 | 0 | 0 | 1,50 |
| neu | 0 | 0 | 416.760 | 0 | 0 | 3,00 |
| pos | 0 | 0 | 0 | 208.363 | 208.293 | 4,50 |

A concordância entre o sentimento e a faixa da nota (1 a 2 = neg, 3 = neu,
4 a 5 = pos) é de **100% nas duas bases**. O mapa de calor está em
`docs/visualizacao.md`.

Isso **não prova que o léxico é bom**. O gerador escreve as reviews com
apenas **9 frases fixas**, cada uma com nota coerente (pos → 4 ou 5,
neg → 1 ou 2, neu → 3), e todas as palavras decisivas estão no léxico. Por
frase, na escala:

| frase (texto completo) | reviews | tokens + | tokens − | sentimento |
|---|---:|---:|---:|---|
| pessimo quebrou rapido nao recomendo | 139.425 | 1 | 3 | neg |
| otima qualidade entrega rapida satisfeito | 139.248 | 4 | 0 | pos |
| razoavel cumpre o basico sem surpresas | 139.011 | 0 | 0 | neu |
| perfeito funcionou super bem gostei bastante | 138.956 | 6 | 0 | pos |
| produto ok dentro do esperado nada demais | 138.897 | 0 | 0 | neu |
| mediano poderia ser melhor mas serve | 138.852 | 0 | 0 | neu |
| ruim veio defeito atendimento horrivel | 138.596 | 0 | 3 | neg |
| decepcionado produto fraco perda de dinheiro | 138.563 | 0 | 3 | neg |
| produto excelente adorei recomendo muito | 138.452 | 4 | 0 | pos |

A primeira frase já mostra a fragilidade. "recomendo" conta como
**positivo** dentro de "nao recomendo", e a frase só sai `neg` porque
"pessimo" e "quebrou" compensam (3 a 1). As frases neutras saem `neu` porque
não têm nenhuma palavra do léxico (0 a 0), não porque o método entenda
neutralidade.

## 6. Limitações da abordagem por léxico e melhorias

Para mostrar as falhas sem inventar resultados, passei frases escritas por
mim pela função `classificar` do próprio estágio `nlp` (lista em
`calcular_numeros.py`, resultado em `numeros.json`, chave `casos_lexico`).
As frases não vêm dos dados:

| Frase de teste | Um leitor diria | Léxico | Por que erra |
|---|---|---|---|
| nao recomendo | neg | **neu** | negação: "nao" (−1) e "recomendo" (+1) se anulam |
| nao gostei | neg | **neu** | idem |
| nao e ruim | pos | **neg** | "nao" conta como negativo mesmo negando algo ruim |
| muito ruim | neg | **neu** | o intensificador "muito" está na lista **positiva** |
| bem ruim | neg | **neu** | idem com "bem" |
| super lento | neg | **pos** | "super" é positivo; "lento" não está no léxico |
| Excelente produto | pos | **neu** | maiúscula: a comparação é exata |
| excelente! | pos | **neu** | pontuação colada ao token |
| entrega ótima | pos | **neu** | acento: o léxico tem "otima", sem acento |
| chegou rapido | pos | **neu** | variação: o léxico tem só "rapida" |
| adorei mas quebrou | neg | **neu** | o contraste ("mas") não pesa mais o que vem depois |
| que perfeito quebrou no primeiro dia | neg | **neu** | ironia |

Resumo das limitações: **negação** ("nao" é tratado como palavra negativa,
não como operador); **intensificadores** contados como sentimento ("muito",
"bem", "super"); **vocabulário fixo** de 14 positivas e 9 negativas (o que
não está na lista vale zero); **forma exata do token** (caixa, acento,
pontuação, flexão); **ironia e contraste**; **sem intensidade** (uma palavra
forte vale o mesmo que uma fraca); e **empate = neutro**, o que mistura
"sem opinião" com "opinião dividida".

**O que eu melhoraria, em ordem de custo:**

1. Normalizar antes de comparar: minúsculas, remoção de acentos e de
   pontuação, e redução de flexões (lematização ou *stemming*). Resolve 4
   dos 12 casos acima.
2. Tratar a negação como operador: inverter a polaridade da palavra
   seguinte (ou da janela até a próxima pontuação) depois de "nao", "nunca",
   "nem". Resolve "nao recomendo", "nao gostei" e "nao e ruim".
3. Tratar intensificadores como multiplicadores, e não como positivos, e
   dar peso maior ao trecho depois de "mas".
4. Usar o próprio `rating` como rótulo para treinar um classificador
   supervisionado (TF-IDF + regressão logística como linha de base, depois
   um modelo de linguagem em português), avaliado com F1 por classe em
   reviews reais. Com dados reais, a concordância de 100% observada aqui
   deixa de ser esperada, e essa avaliação passa a ser obrigatória.
