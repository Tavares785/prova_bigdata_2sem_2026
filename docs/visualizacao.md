# Visualização

Os gráficos são gerados por `docs/img/gerar_visualizacoes.py` a partir de resultados reais. Eles não são capturas de tela.

* **Gráfico 1:** `dashboard_dataset.csv` do estágio `viz` sobre a amostra.
* **Gráfico 2:** `sentiment.csv` do estágio `nlp`, mais o `rating` de `reviews.jsonl` da amostra.
* **Gráfico 3:** `events.jsonl` e `products.json` do volume pequeno (20 000 eventos, `aws-lab/data/pequeno`). É o mesmo número que a consulta do modelo dimensional produz.

As saídas usadas estão em `docs/evidencias/local/saidas-amostra/saidas-fase4-20261207-173039/`.

Comando, num container com `docs/img/requirements-docs.txt` instalado (o `matplotlib` não faz parte da imagem de correção):

```bash
python docs/img/gerar_visualizacoes.py docs/evidencias/local/saidas-amostra/saidas-fase4-20261207-173039 \
  data/amostra/reviews.jsonl aws-lab/data/pequeno/events.jsonl aws-lab/data/pequeno/products.json
```

## 1. Qual categoria traz mais receita e quanto ela pesa no total?

![Receita e participação por categoria](img/receita_categoria.png)

**Leitura:** `livros` responde por 48,76% da receita da amostra (885,52 de 1 816,26), quase o dobro de `moda` (13,83%), embora as três categorias tenham o mesmo número de compras (2 cada). A diferença está no preço médio dos itens comprados, não no volume.

**Por que barras horizontais:** a pergunta compara valores absolutos entre categorias. O comprimento da barra é a leitura mais precisa para comparar magnitudes, e o rótulo horizontal cabe sem girar. O percentual vai escrito ao lado de cada barra, em vez de num gráfico de pizza: com três fatias de 48,76%, 37,42% e 13,83%, o ângulo é mais difícil de comparar que o comprimento, e a pizza não mostra o valor absoluto. As barras seguem a ordem do `rank` do estágio `dw`.

## 2. O sentimento calculado pelo léxico concorda com a nota dada pelo cliente?

![Sentimento por rating](img/sentimento_rating.png)

**Leitura:** na amostra, a concordância é total. As 10 reviews de nota 1 e 2 saíram `neg`, as 3 de nota 3 saíram `neu` e as 2 de nota 4 saíram `pos`; não há nota 5. No volume pequeno (5 000 reviews) a concordância também é de 100% (EV-LOC-05). Isso acontece porque o gerador só usa 9 textos fixos, cada um ligado a uma faixa de nota. Não prova que o léxico funcionaria com texto real (ver `analise.md`).

**Por que barras empilhadas por rating:** o eixo x é a variável ordinal (nota de 1 a 5), e a cor mostra como cada nota se divide entre os três sentimentos. A pergunta é sobre concordância. Uma barra de uma cor só, para cada nota, já mostra a concordância perfeita. Se houvesse erro, ele apareceria como uma segunda cor na mesma barra. Uma tabela cruzada daria os mesmos números, mas sem mostrar o padrão de uma vez.

## 3. Em qual categoria um aumento de tráfego traz mais compras?

![Conversão por categoria](img/conversao_categoria.png)

**Leitura:** com 20 000 eventos, as views se dividem quase igualmente entre as 5 categorias (2 388 a 2 434), mas `moda` converte 17,87% das views em compra, contra 15,66% de `casa`. Mais tráfego em `moda` renderia mais compras por visita. A diferença entre as três do meio (16,37%, 16,31% e 15,80%) é pequena demais para decidir algo sem mais dados.

**Por que barras ordenadas pela taxa:** é uma razão comparada entre categorias. A ordenação põe a resposta (a maior conversão) no topo, e o rótulo mostra o numerador e o denominador, para o leitor ver que a taxa vem de centenas de compras e não de 2.

## Limitações

* A amostra tem 6 compras e 15 reviews. Os gráficos 1 e 2 mostram o resultado dos estágios, não tendências de negócio.
* O gráfico 3 usa o volume pequeno, e não a escala completa, porque a escala de 5 milhões de eventos só roda no Glue (a VM local tem 3,96 GB).
