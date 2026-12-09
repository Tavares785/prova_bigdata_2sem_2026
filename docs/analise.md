# Análise integrada

## Resultados da amostra

A amostra contém 60 eventos: 40 `view`, 14 `add_to_cart` e 6 `purchase`.
Foram observados 10 produtos em três categorias, 39 usuários distintos e seis
usuários com receita. A receita de compra totaliza R$ 1.816,26: livros
R$ 885,52 (48,76% do top), eletrônicos R$ 679,58 (37,42%) e moda R$ 251,16
(13,83%). As categorias ausentes na amostra não aparecem no ranking.

O pipeline integrado produziu `top_category = livros`, acurácia `0.9444` e
contagens de reviews `neg=10`, `neu=3`, `pos=2`. A divisão do ML contém 42
exemplos de treino (38 classe 0 e 4 classe 1) e 18 de teste (16 classe 0 e 2
classe 1). A baseline que sempre prevê a classe majoritária do treino acerta
16/18 = `0.8889`; a árvore melhora a acurácia observada em cerca de 0,0556, mas isso
representa apenas um acerto adicional no pequeno conjunto de teste.

O léxico classificou 10 reviews como negativos, 3 neutros e 2 positivos. Na
amostra sintética, os 10 reviews negativos têm rating 1 ou 2, os três neutros
rating 3 e os dois positivos rating 4. Essa concordância perfeita resulta do
gerador controlado e de somente 15 linhas; não é evidência de desempenho em
reviews reais.

## Modelo de conversão

O classificador usa somente `price`, `price_ratio` e `user_bucket`, com
`DecisionTreeClassifier(random_state=42)` e a divisão prescrita. A acurácia
medida no conjunto de teste é `0.9444`. A linha de base prevê sempre a classe
majoritária do treino e alcança `0.8889`; a comparação é necessária porque os
rótulos são desbalanceados e uma acurácia sem referência pode parecer alta
mesmo sem discriminar compras.

`event_type_idx` não pode ser feature: é uma codificação do `event_type`, e
`converteu` foi definido diretamente como 1 quando `event_type == purchase`.
Incluí-la revelaria o rótulo na entrada (vazamento de alvo), produzindo uma
métrica artificialmente otimista.

## Execuções em escala

O dataset padrão foi gerado localmente com 5.000.000 eventos, 250.000
produtos, 1.250.000 reviews e 5.000.000 linhas de features. O arquivo
`events.jsonl` tem 653.947.457 bytes; os sete arquivos juntos totalizam
aproximadamente 953 MiB. A geração das features foi feita em lotes para
respeitar a memória disponível, e seus valores foram comparados com a saída do
gerador na amostra.

No teste menor, ETL local e Glue processaram 100.000 eventos (19.967.045 bytes
em sete objetos enviados ao S3), sem registros rejeitados. O job Glue 4.0, com
dois workers G.1X, concluiu em 108 s e consumiu 216 DPU-segundos. O Crawler
chegou a `READY`.

O dataset completo também foi processado no Learner Lab. O Glue 4.0, com dois
workers G.1X, concluiu em 333 s/666 DPU-segundos e, na repetição, em
316 s/632 DPU-segundos; o Crawler concluiu com `SUCCEEDED`. Foram validados
5.000.000 eventos, 250.000 produtos, 1.250.000 reviews e 5.000.000 features,
sem registros rejeitados.

No Athena, a consulta de janeiro de 2024 retornou as mesmas cinco receitas nas
duas organizações físicas, arredondadas a centavos. Para o volume completo, a
tabela não particionada escaneou 419.607 bytes em 702 ms; a particionada por
mês escaneou 23.959 bytes em 792 ms. A partição reduziu os bytes em 94,29%,
com 90 ms adicionais nesta execução. Outra execução levou 623/697 ms, mostrando
variação de latência sem mudança nos bytes. No teste de 100 mil eventos, a
diferença foi de 34.316 bytes/504 ms contra 23.120 bytes/1.054 ms; o tempo
maior na particionada ilustra que overhead de listagem pesa mais em volumes
pequenos.

## Limitações e próximos passos

Os resultados de ML aqui reportados usam apenas as 60 linhas da amostra; a
divisão aleatória não garante avaliação temporal e a acurácia varia muito com
poucos exemplos no teste. Uma linha de
base majoritária, matriz de confusão, precisão/recall por classe e validação
temporal seriam necessárias antes de qualquer uso operacional. Em dados reais,
seria preciso coletar rótulos representativos, monitorar drift e validar o
modelo contra decisões de negócio.

O sentimento é uma contagem lexical literal. A abordagem não detecta ironia,
contexto, erros ortográficos ou composição de frases; por exemplo, `não
recomendo` soma um token negativo (`nao`) e um positivo (`recomendo`). O rating
é um sinal independente e não deve ser tratado como verdade de sentimento.
Uma evolução deve avaliar um modelo de português em conjunto rotulado, medir
F1 por classe e revisar erros com avaliadores humanos.

As métricas do job e do Athena são medições reais do Learner Lab para os
volumes da prova; não são projeções para dados reais ou para 1 TiB.
