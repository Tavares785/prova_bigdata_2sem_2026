# Visualização

Os gráficos foram gerados a partir do `dashboard_dataset.csv`, saída do estágio `viz`, calculado sobre a amostra.

## Gráfico 1: receita por categoria

![Receita por categoria](img/receita_por_categoria.png)

**Pergunta de negócio:** qual categoria gera mais receita de compras?

**Leitura:** livros lidera com 885,52, seguida por eletrônicos (679,58) e moda (251,16).

**Justificativa:** o gráfico de barras permite comparar valores absolutos entre categorias distintas pelo comprimento das barras, que é a codificação visual mais precisa. Os rótulos mostram o valor exato de cada uma.

## Gráfico 2: participação na receita

![Participação na receita](img/participacao_receita.png)

**Pergunta de negócio:** quanto cada categoria representa da receita total?

**Leitura:** livros responde por 48,76% da receita, eletrônicos por 37,42% e moda por 13,83%. As duas primeiras somam mais de 86%.

**Justificativa:** o gráfico de rosca (pizza com furo) mostra a parte de cada categoria em relação ao todo. Funciona bem aqui porque há apenas três categorias e a soma é 100%.

## Observação

Os percentuais somam 100,01% por causa do arredondamento de cada linha em duas casas, conforme a regra do enunciado.
