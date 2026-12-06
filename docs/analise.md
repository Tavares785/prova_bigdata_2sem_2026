# Análise dos resultados

Amostra: `data/amostra` (seed 42, 60 eventos). Escala: `gerar_dados.py --modo escala
--seed 42` (5.000.000 de eventos, 250.000 produtos, 1.250.000 reviews). Os estágios
rodaram pelo `run.sh` no container, e a camada gold também pelo Glue na AWS.

## 1. Resultados

| Indicador | Amostra | Escala |
|---|---|---|
| Eventos `view` / `add_to_cart` / `purchase` | 40 / 14 / 6 | 3.002.011 / 1.497.651 / 500.338 |
| Taxa de compra por evento | 10,0% | 10,0% |
| Produtos por categoria | eletronicos 4, livros 3, moda 3 (3 categorias) | casa 50.240 · eletronicos 50.217 · moda 50.167 · livros 49.879 · esporte 49.497 |
| Usuários com receita (`rdd`) | 6 | 50 (todos) |
| Receita total | R$ 1.816,26 | R$ 127.579.287,65 |
| Top categoria (`dw`) | livros (R$ 885,52 · 48,76%) | casa (R$ 25.766.547,13 · 20,20%) |
| Ranking completo | livros, eletronicos, moda | casa, eletronicos, moda, livros, esporte |
| Acurácia do modelo (`ml`) | 0,9444 | 0,8112 |
| Sentimento neg / neu / pos (`nlp`) | 10 / 3 / 2 | 416.584 / 416.760 / 416.656 |
| Palavra mais frequente dos títulos (`wordcount`) | premium, umbrella (4) | initech (50.505) |

Conferências cruzadas:
- A receita por categoria em escala calculada pelo **Spark SQL local** (estágio
  `sql`) e pelo **Glue + Athena** (`gold/receita_por_categoria`) é idêntica até o
  centavo nas 5 categorias. As duas implementações da mesma regra concordam.
- O funil em escala também bate entre o cálculo local e a gold:
  ~33,4% dos itens colocados no carrinho viram compra em todas as categorias.

**Leitura de negócio.** Na amostra, livros parece dominar (48,76% da receita). Em
escala, as 5 categorias ficam entre 19,66% e 20,20%. A "liderança" da amostra
vinha de **6 compras**, e tirar conclusões de amostras pequenas leva a decisões
erradas. Com 500 mil compras, a diferença entre a 1ª e a 5ª categoria é de 0,54
ponto percentual.

## 2. Avaliação crítica do modelo

### Linha de base escolhida: classificador da classe majoritária

Prever sempre "não converte". Escolhi essa linha de base porque:
- as classes são **desbalanceadas** (10% de compras), e nesse caso a acurácia
  sozinha engana: um modelo que nunca prevê compra já acerta 90%;
- é o mínimo que qualquer modelo útil precisa superar e não exige treino;
- deixa claro se as features carregam sinal (o modelo supera o chute?) ou se a
  acurácia vem só do desbalanceamento.

### Resultados (mesma divisão 70/30, `random_state=42`)

> As métricas em escala foram calculadas com scikit-learn 1.9.1 fora do container (o
> Docker ficou indisponível nesse momento). A mesma versão reproduz exatamente a
> acurácia da amostra obtida no container com a versão fixada 1.4.2 (0,9444).

| Métrica | Amostra: árvore | Amostra: base | Escala: árvore | Escala: base |
|---|---|---|---|---|
| Acurácia | 0,9444 | 0,8889 | **0,8112** | **0,9000** |
| Precisão (classe compra) | 1,00 | — | 0,099 | — |
| Recall (classe compra) | 0,50 | 0 | 0,110 | 0 |
| F1 (classe compra) | 0,67 | 0 | 0,104 | 0 |
| Matriz [[VN FP] [FN VP]] | [[16 0] [1 1]] | | [[1.200.281 149.792] [133.479 16.448]] | |
| Profundidade / folhas | 4 / 7 | | 143 / 644.969 | |
| Acurácia no treino | 1,00 | | 0,9995 | |

### Diagnóstico

1. **Na amostra, o modelo parece bom, mas o resultado não tem significado
   estatístico.** O conjunto de teste tem 18 linhas e só **2 compras**. A
   diferença para a linha de base é **um único acerto** (17 contra 16 de 18).
   O intervalo de confiança de 95% (Wilson) para 17/18 vai de 74% a 99% e contém a linha de base.
2. **Em escala, o modelo é pior que a linha de base** (0,8112 contra 0,9000). Ele
   errou 149.792 compras falsas para acertar 16.448 verdadeiras.
3. **A precisão (0,099) é igual à taxa de compras (0,100):** quando o modelo diz
   "compra", ele acerta tanto quanto um sorteio. As features `price`,
   `price_ratio` e `user_bucket` **não carregam informação sobre conversão**, e
   isso se explica pelo gerador: o tipo do evento é sorteado com pesos fixos
   (6 : 3 : 1), independentemente de preço, variação de preço e usuário.
4. **Sobreajuste extremo:** sem limite de profundidade, a árvore cresceu até 143
   níveis e 644.969 folhas para decorar o treino (99,95%). Ela memorizou ruído.

Conclusão: a configuração exigida serve para **reprodutibilidade**, não para
produzir um modelo útil. Um relatório que mostrasse só "acurácia 0,94" (amostra)
ou "0,81" (escala) sem a linha de base levaria a pôr em produção um modelo sem
valor.

### Por que `event_type_idx` não pode ser feature

`event_type_idx` é o próprio rótulo codificado de outra forma: `converteu = 1`
exatamente quando `event_type = purchase`, e `event_type_idx = 2` é `purchase`.
Medido em escala:

| `event_type_idx` | `converteu = 0` | `converteu = 1` |
|---|---|---|
| 0 (view) | 3.002.011 | 0 |
| 1 (add_to_cart) | 1.497.651 | 0 |
| 2 (purchase) | 0 | **500.338** |

Com ela, uma árvore de **um único corte** (`event_type_idx > 1,5`) teria acurácia
de 100%. Isso é **vazamento de alvo** (*target leakage*): a feature só é conhecida
depois que o resultado aconteceu. No momento de prever ("este visitante vai
comprar?"), o tipo do evento ainda não existe; se existisse, não haveria o que
prever. O modelo pareceria perfeito na avaliação e seria inútil em produção.

### O que eu faria para ter um modelo útil

- **Mudar o grão da previsão** para sessão ou usuário: "dado o que o usuário fez
  até agora, ele compra nas próximas N horas?"
- **Features de comportamento passado**, calculadas só com eventos anteriores ao
  momento da previsão: nº de views e carrinhos recentes, tempo desde o último
  evento, compras anteriores, preço relativo à média da categoria.
- **Divisão temporal** (treinar no passado, testar no futuro) em vez de aleatória,
  para não usar o futuro no treino.
- **Métricas adequadas ao desbalanceamento:** AUC-PR, F1 e recall com precisão
  mínima, além de calibrar o limiar de decisão.
- **Controlar a complexidade** (`max_depth`, `min_samples_leaf`) e validar com
  validação cruzada.

## 3. Sentimento calculado × rating

| Rating | Amostra | Escala |
|---|---|---|
| 1 ★ | 5 neg | 207.701 neg (100%) |
| 2 ★ | 5 neg | 208.883 neg (100%) |
| 3 ★ | 3 neu | 416.760 neu (100%) |
| 4 ★ | 2 pos | 208.363 pos (100%) |
| 5 ★ | — | 208.293 pos (100%) |

A concordância é **total**: ratings 1–2 → negativo, 3 → neutro, 4–5 → positivo,
sem nenhuma exceção em 1,25 milhão de reviews (gráfico em `visualizacao.md`).

Isso **não** prova que o léxico seja bom. O gerador escolhe uma entre 9 frases
fixas, já rotulada como pos/neg/neu, e sorteia o rating coerente com esse rótulo. O
léxico foi montado com as palavras dessas mesmas frases. A concordância perfeita
mede, na verdade, a coerência interna do gerador.

## 4. Limitações da abordagem de sentimento

1. **Negação.** "pessimo quebrou rapido **nao recomendo**" conta `recomendo` como
   positivo e `nao` como negativo, separadamente. Aqui deu certo por sorte (3 neg
   contra 1 pos), mas "**nao** gostei" daria empate e viraria **neutro**, e
   "nao foi ruim" viraria negativo.
2. **Vocabulário fechado.** Palavras fora do léxico ("maravilhoso", "lixo")
   não contam. Num texto real, a maioria das reviews cairia em neutro por empate
   0 a 0.
3. **Sem tratamento de forma:** acentos ("ótima" ≠ "otima"), maiúsculas
   ("Excelente" ≠ "excelente"), pontuação colada ("bom!") e erros de digitação
   quebram a correspondência exata.
4. **Palavras ambíguas sem contexto:** "muito", "bem" e "super" estão no léxico
   positivo, mas são intensificadores ("muito ruim" dá empate 1 a 1 e vira
   neutro); "rapida" é positiva em "entrega rapida" e negativa em "quebrou rapido".
5. **Peso igual para tudo:** "horrivel" pesa o mesmo que "fraco", e a decisão é
   só pela contagem.
6. **Tokenização por espaço:** "nao-recomendo" ou "ótimo,chegou" viram um token só.

## 5. O que eu melhoraria

- **Pré-processamento:** minúsculas, remoção de acentos e de pontuação antes do
  léxico.
- **Negação com janela:** inverter a polaridade das 2–3 palavras após "nao",
  "nunca", "jamais"; tratar intensificadores ("muito", "super") como
  multiplicadores, e não como positivos.
- **Léxico ponderado** (pesos −2 a +2) ou um léxico maior para português.
- **Modelo supervisionado usando o rating como rótulo fraco:** com 1,25 milhão de
  reviews rotuladas pela nota, treinar TF-IDF + regressão logística, ou um modelo
  de linguagem pré-treinado em português, e avaliar em reviews cuja nota diverge do
  texto.
- **Avaliação de verdade:** separar uma amostra rotulada por pessoas e medir
  precisão e recall por classe, em vez de medir só a concordância com o rating.
- **Escala:** rodar a mesma função em `mapPartitions` no Spark (hoje leva 18 s em
  Python puro para 1,25 milhão de reviews, aceitável, mas não escala para TB).
