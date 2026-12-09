# Visualização

Os gráficos são gerados por [`docs/scripts/gerar_graficos.py`](scripts/gerar_graficos.py)
**somente a partir das saídas reais** do projeto:

- `docs/dados/{amostra,escala}/dashboard_dataset.csv`: saída do estágio `viz`
  (`./run.sh viz`) sobre a amostra e sobre a escala de 5 milhões de eventos;
- `docs/dados/numeros.json`: contagens de eventos, a gold
  `funil_por_categoria` do job ETL da Parte B rodado localmente na escala, e
  a tabela cruzada sentimento × rating calculada a partir de `sentiment.csv`
  (estágio `nlp`).

```bash
python docs/scripts/gerar_graficos.py      # grava docs/img/*.png
```

Critérios comuns: uma única cor para uma única série (nada de cor por
categoria, que sugeriria uma diferença que não existe); eixo de valor
começando em zero nas barras; rótulo de valor direto na marca, para dispensar
a leitura na grade; paleta validada para daltonismo; números no formato
brasileiro.

---

## Gráfico 1: receita por categoria

![Receita por categoria na amostra e na escala](img/receita_por_categoria.png)

**Pergunta de negócio:** *quais categorias concentram a receita, e a
concentração vista na amostra se mantém no volume real?*

**Leitura:** na amostra, **livros** lidera com R$ 885,52 (48,76% do top 3),
mas em 5 milhões de eventos a receita se distribui quase igual entre as 5
categorias, de 19,66% (esporte) a 20,20% (casa). A liderança de livros na
amostra é efeito de haver só 6 compras, não um padrão do negócio.

**Por que barras horizontais:** a pergunta compara **magnitudes** de poucas
categorias com nomes longos, e o comprimento de barras alinhadas no zero é a
comparação mais precisa para o olho. As barras horizontais deixam os nomes
legíveis sem girar o texto. As barras começam em zero de propósito: um eixo
cortado em 25 milhões faria a diferença de 2,75% entre casa e esporte parecer
enorme. A ordem segue o `rank` do estágio `dw`. Os dois painéis têm escalas
próprias (reais e milhões de reais), porque o objetivo é comparar a
**forma** da distribuição, não o valor absoluto. Pizza foi descartada: com 5
fatias de cerca de 20% o ângulo não permite distinguir as diferenças.

---

## Gráfico 2: funil de eventos

![Funil de eventos e taxa de conversão por categoria](img/funil_eventos.png)

**Pergunta de negócio:** *em que etapa da jornada o cliente se perde, e
alguma categoria converte visualização em compra melhor que as outras?*

**Leitura:** de 3.002.011 visualizações, metade (49,9%) vira carrinho e só
**16,7% viram compra**. A maior perda relativa está entre o carrinho e o
pagamento: só 33,4% dos carrinhos (500.338 de 1.497.651) viram compra,
contra 49,9% das visualizações que viram carrinho. São razões de volume: o
gerador não liga os eventos numa sessão, então não é a conversão de cada
cliente.
Entre as categorias, a conversão vai de 16,61% (livros) a 16,75% (casa),
uma diferença de 0,14 ponto percentual. Nenhuma categoria se destaca, então
a ação seria no checkout, que é comum a todas.

**Por que este formato:** o painel da esquerda é um **funil em barras
horizontais ordenadas pela etapa**. A ordem do processo vem de cima para
baixo, e o rótulo em "% das views" mostra a perda acumulada sem precisar de
um segundo eixo. Preferi barras ao desenho clássico de funil (trapézios),
que distorce a área e dificulta comparar etapas. O painel da direita é uma
comparação de **uma taxa entre categorias**, por isso barras ordenadas pelo
valor com escala de 0 a 20%: começar o eixo perto de 16% exageraria
diferenças de centésimos. Os dois painéis ficam lado a lado, cada um com o
seu eixo (contagem e porcentagem), em vez de um gráfico de eixo duplo.

---

## Gráfico 3: sentimento calculado × rating

![Mapa de calor do sentimento calculado contra o rating](img/sentimento_x_rating.png)

**Pergunta de negócio:** *o sentimento calculado pelo léxico concorda com a
nota que o cliente deu? Dá para usá-lo como termômetro de satisfação quando
a nota não existe?*

**Leitura:** nas 1.250.000 reviews da escala, toda review `pos` tem nota 4 ou
5, toda `neu` tem nota 3 e toda `neg` tem nota 1 ou 2: **concordância de
100%** entre o sentimento e a faixa da nota. A diagonal perfeita vem de o
gerador usar só 9 frases fixas, todas cobertas pelo léxico. Com texto real,
a concordância seria menor (ver `docs/analise.md`, seção 5).

**Por que mapa de calor:** são **duas variáveis categóricas cruzadas**
(3 sentimentos × 5 notas), e a pergunta é onde estão as contagens, ou seja,
se a massa fica na diagonal. A matriz com intensidade de cor responde isso
de relance, e cada célula traz o número e o percentual para leitura exata.
Usei escala sequencial de **um só tom** (claro = pouco, escuro = muito),
porque a variável é uma contagem e não tem ponto neutro. Barras empilhadas
por nota também funcionariam, mas escondem as células vazias, e as células
vazias são justamente a informação aqui: nenhum erro fora da diagonal.

---

## Gráfico usado na análise

`docs/img/ml_modelo_vs_baseline.png` compara a árvore de decisão do estágio
`ml` com a linha de base e é discutido em
[`docs/analise.md`](analise.md#3-avaliação-crítica-do-modelo).
