# Visualização

Os dois gráficos foram gerados por `scripts/gerar_ativos_docs.py` a partir dos
resultados da amostra e dos reviews originais. O script também cria o diagrama
de arquitetura em PNG e SVG.

## Receita por categoria

![Receita por categoria](img/receita_por_categoria.png)

- **Pergunta:** qual categoria teve maior receita de compras na amostra?
- **Leitura:** livros lidera com R$ 885,52, seguida de eletrônicos com
  R$ 679,58 e moda com R$ 251,16.
- **Escolha do gráfico:** barras facilitam comparar magnitudes de categorias
  discretas e permitem leitura dos valores monetários.

## Sentimento calculado versus rating

![Sentimento e rating](img/sentimento_vs_rating.png)

- **Pergunta:** como as classes do léxico se distribuem entre as notas?
- **Leitura:** na amostra sintética, reviews negativos têm rating 1–2, neutros
  rating 3 e positivos rating 4; não há review com rating 5.
- **Escolha do gráfico:** mapa de calor exibe contagens em uma matriz de duas
  variáveis categóricas sem sugerir uma sequência contínua.

O número reduzido de reviews e a construção controlada do gerador impedem
generalizar essa relação para clientes reais.
