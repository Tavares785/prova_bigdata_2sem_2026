# Análise dos resultados

Os números vêm de execuções reais no container da prova, sem rede:
* resultados dos estágios na amostra: `docs/evidencias/testes/rodada-completa.txt` (EV-TST-12) e `docs/evidencias/local/saidas-amostra/saidas-fase4-20261207-173039/`;
* modelo e sentimento: `scripts/metricas_analise.py` (EV-LOC-05) sobre a amostra, o volume pequeno (20 000 eventos) e a escala padrão (5 000 000 eventos);
* receita e funil em escala: o job ETL local (EV-LOC-03).

## 1. Resultados

| Indicador | Amostra (60 eventos) | Volume pequeno (20 000) | Escala (5 000 000) |
|---|---|---|---|
| Eventos `view` / `add_to_cart` / `purchase` | 40 / 14 / 6 | 12 114 / 5 899 / 1 987 | 3 002 011 / 1 497 651 / 500 338 |
| Produtos por categoria | eletronicos 4, livros 3, moda 3 | 5 categorias, 1 000 produtos | 5 categorias, 250 000 produtos |
| Usuários com receita | 6 | 50 | 50 |
| Receita por categoria | livros 885,52; eletronicos 679,58; moda 251,16 | moda 107 189,71; livros 99 081,99; esporte 95 531,10; eletronicos 92 897,71; casa 91 298,55 | casa 25 766 547,13; eletronicos 25 745 953,17; moda 25 674 345,26; livros 25 315 759,77; esporte 25 076 682,32 |
| Categoria de `rank` 1 | livros (48,76% da receita) | moda | casa |
| Acurácia do modelo (estágio `ml`) | **0,9444** (17 de 18) | 0,8165 | 0,8112 |
| Linha de base (classe majoritária) | 0,8889 | **0,8995** | **0,9000** |
| Sentimento neg / neu / pos | 10 / 3 / 2 | 1 654 / 1 632 / 1 714 | 416 584 / 416 760 / 416 656 |

A receita em escala é a da gold do job, que bate com o estágio `sql` sobre os mesmos arquivos (comparação `IGUAIS` em EV-LOC-03). Na escala, a receita das 5 categorias varia só 2,7% (25,08 a 25,77 milhões): o gerador sorteia categorias de maneira uniforme, então o ranking em escala é praticamente um empate. Na amostra, a liderança de `livros` vem de 2 compras caras, não de uma preferência.

## 2. Avaliação crítica do modelo

**Linha de base escolhida:** prever sempre a classe majoritária (`converteu = 0`, `DummyClassifier(strategy="most_frequent")`), treinada e avaliada na mesma divisão do estágio (`test_size=0.3`, `random_state=42`).

**Por que essa:** com 10% de compras (6 de 60 na amostra; 500 338 de 5 milhões na escala), um modelo que nunca prevê compra acerta ~90% sem aprender nada. Qualquer acurácia tem de ser comparada a esse piso, e não a 50%.

**O que os números mostram.**
* **Na amostra,** a árvore (0,9444) supera a linha de base (0,8889) por **um único acerto**: 17 contra 16 de 18 linhas de teste. A matriz de confusão é `[[16, 0], [1, 1]]`: acertou 1 das 2 compras do teste. Com 18 linhas, cada acerto muda a acurácia em 5,6 pontos. A diferença não tem significância estatística.
* **Em escala, o modelo é pior que a linha de base:** 0,8112 contra 0,9000. A precisão da classe 1 é 0,0989 e o recall 0,1097, ou seja, ele acerta 16 448 de 149 927 compras e erra 149 792 vezes ao prever compra. A árvore sem limite de profundidade chegou a 143 níveis e 644 969 folhas: decorou o treino.
* **A causa está nos dados, não só no modelo:** `price`, `price_ratio` e `user_bucket` quase não carregam informação sobre a conversão, porque no gerador o tipo de evento é sorteado com pesos fixos 6:3:1, independente do preço e do usuário. A acurácia da árvore está perto do que daria um sorteio com a mesma proporção (0,9² + 0,1² = 0,82). A importância das features (`price` 0,64, `price_ratio` 0,26, `user_bucket` 0,09) mede quanto a árvore usou cada uma para decorar, não quanto elas explicam.

**Conclusão:** a acurácia alta da amostra é efeito de tamanho, e a da escala está abaixo do piso. O modelo não serve para prever conversão com essas features. A acurácia também é a métrica errada para 10% de positivos: o certo seria reportar precisão, recall, F1 e AUC da classe 1 e usar validação cruzada estratificada.

### Por que `event_type_idx` não pode ser feature

`converteu` é **definido** a partir de `event_type` (1 se o evento é `purchase`), e `event_type_idx` é o mesmo `event_type` em código numérico. A tabela cruzada em escala mostra a relação exata:

| `event_type_idx` | `converteu = 0` | `converteu = 1` |
|---:|---:|---:|
| 0 (`view`) | 3 002 011 | 0 |
| 1 (`add_to_cart`) | 1 497 651 | 0 |
| 2 (`purchase`) | 0 | 500 338 |

Incluí-la dá acurácia **1,0000** nas três bases (medido). Isso é **vazamento do rótulo**: a feature é o próprio rótulo. No uso real, quando se quer prever se um evento de visualização vai virar compra, o tipo do evento futuro não é conhecido. O modelo seria perfeito no teste e inútil em produção. Além disso, o índice impõe uma ordem numérica (0 < 1 < 2) a uma variável categórica.

## 3. Sentimento calculado × `rating`

| `rating` | neg | neu | pos | (escala, 1 250 000 reviews) |
|---:|---:|---:|---:|---|
| 1 | 207 701 | 0 | 0 | |
| 2 | 208 883 | 0 | 0 | |
| 3 | 0 | 416 760 | 0 | |
| 4 | 0 | 0 | 208 363 | |
| 5 | 0 | 0 | 208 293 | |

A concordância é **100%** nas três bases (15/15, 5 000/5 000, 1 250 000/1 250 000): nota 1 e 2 dão `neg`, 3 dá `neu`, 4 e 5 dão `pos`. Nota média por sentimento: neg 1,50, neu 3,00, pos 4,50 (escala).

**Esse resultado não prova que o léxico funciona.** O gerador usa só **9 textos fixos** (contados em escala), 3 por faixa de nota, e o léxico do README foi feito para esses textos. Por exemplo, `"pessimo quebrou rapido nao recomendo"` tem `recomendo` (positivo) e `rapido` não está no léxico (só `rapida`). Ainda assim dá `neg` por 3 a 1. A relação perfeita é uma propriedade dos dados sintéticos e não seria reproduzida com reviews reais.

## 4. Limitações da abordagem de sentimento e o que eu melhoraria

| Limitação | Exemplo nos dados ou no léxico | Melhoria |
|---|---|---|
| Sem negação | `nao recomendo` conta `nao` (−1) e `recomendo` (+1), um empate. Só dá `neg` porque `pessimo` e `quebrou` somam mais | Inverter a polaridade das 2 a 3 palavras depois de `nao`, `nunca` ou `sem` |
| `nao` é negativo sozinho | "não tive problema nenhum" sairia `neg` | Tirar `nao` do léxico e tratá-lo como negação |
| Sem normalização | `Excelente`, `excelente!` e `ótima` não batem com `excelente` e `otima` (testado: `Excelente` → `neu`) | Minúsculas, remover acentos e pontuação antes de comparar |
| Sem flexão | `rapido` não conta, só `rapida`; `gostei` conta, `gostou` não | *Stemming* (RSLP para português) ou lematização |
| Intensificadores contam como sentimento | `muito`, `bastante` e `super` são positivos: "muito ruim" fica empatado | Tratar como modificadores (multiplicam a palavra seguinte) |
| Contagem igual para todas as palavras | `pessimo` pesa o mesmo que `bem` | Pesos por palavra (léxico como o OpLexicon) |
| Sem contexto, ironia ou ordem | "ótimo, quebrou no primeiro dia" | Modelo supervisionado treinado com o `rating` como rótulo fraco (TF-IDF + regressão logística, avaliado com F1 por classe) e depois um modelo de linguagem para português |

O `rating` existe para toda review, então ele daria o rótulo para treinar e medir o classificador. Com textos reais, eu reportaria a concordância por classe e a matriz de confusão sentimento × rating, em vez de só a contagem total.
