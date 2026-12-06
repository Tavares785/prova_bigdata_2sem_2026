# Visualização

Os gráficos são gerados por [`scripts/gerar_graficos.py`](../scripts/gerar_graficos.py)
a partir das saídas do pipeline sobre o dataset em escala (5 milhões de eventos):

```bash
scripts/run_all.sh aws-lab/data/escala out_escala          # estágios em escala
python scripts/gerar_graficos.py --resultados out_escala --dados aws-lab/data/escala --saida docs/img
```

Escolhas comuns aos três: uma cor por papel (azul para a série única; o par
divergente vermelho/cinza/azul para polaridade), rótulos diretos nos valores em vez
de exigir leitura no eixo, grade clara ao fundo e título que diz o que o gráfico
mostra. As cores do gráfico de sentimento passaram num validador de paleta: a
separação entre vizinhas sob simulação de daltonismo é ΔE ≥ 17,9 (deuteranopia),
acima do alvo de 8. O cinza neutro tem contraste baixo com o fundo branco (1,9:1),
o que é compensado com rótulos de % dentro das barras e legenda. A identidade
nunca depende só da cor, e as barras seguem a ordem negativo → neutro → positivo.

O estágio `viz` produz o `dashboard_dataset.csv` que alimenta o gráfico 1. Em escala:

| category | revenue | rank | pct_share |
|---|---|---|---|
| casa | 25766547.13 | 1 | 20.20 |
| eletronicos | 25745953.17 | 2 | 20.18 |
| moda | 25674345.26 | 3 | 20.12 |
| livros | 25315759.77 | 4 | 19.84 |
| esporte | 25076682.32 | 5 | 19.66 |

---

## Gráfico 1: Quais categorias concentram a receita?

![Receita por categoria](img/receita_por_categoria.png)

**Pergunta de negócio:** onde concentrar orçamento de marketing e estoque? Existe
uma categoria que sustenta o faturamento?

**Leitura:** não existe categoria dominante. As 5 faturam entre R$ 25,1 mi e
R$ 25,8 mi (19,66% a 20,20%), e a diferença entre a primeira (casa) e a última
(esporte) é de apenas 0,54 ponto percentual. O risco de receita está diversificado,
e a priorização deve vir de margem ou de crescimento, não de volume atual.

**Por que barras horizontais:** a comparação é de **magnitude** entre categorias
nominais, e o olho compara comprimentos alinhados a uma base comum com mais
precisão do que ângulos (por isso não usei pizza: com fatias de 19,7% a 20,2%, uma
pizza mostraria 5 fatias indistinguíveis). O eixo começa em zero, o que é
obrigatório em barras, e por isso as barras parecem iguais: **é exatamente essa a
mensagem**. Horizontal porque os nomes das categorias ficam legíveis sem rotação, e
a ordem pelo rank reproduz o resultado do estágio `dw`.

---

## Gráfico 2: Em que categoria o carrinho vira compra com mais frequência?

![Funil de conversão](img/funil_conversao.png)

**Pergunta de negócio:** em qual categoria investir numa campanha de recuperação
de carrinho abandonado? (é a mesma pergunta da consulta analítica em
`modelo-dimensional.sql`)

**Leitura:** em todas as categorias, cerca de **1 em cada 3** itens colocados no
carrinho vira compra (média 33,41%). A variação entre categorias (33,29% em livros
a 33,55% em casa) é de 0,26 ponto: pequena demais para justificar uma estratégia
por categoria. O problema de abandono (~2 de cada 3 carrinhos) é **geral**, e uma
campanha única de recuperação atinge todas as categorias igualmente.

**Por que gráfico de pontos (dot plot) com eixo que não começa em zero:** a medida
é uma **taxa**, não uma quantidade acumulada, então o ponto marca a posição sem
sugerir "volume" como uma barra faria. Isso permite ampliar o eixo para 33%–34% e
tornar visíveis diferenças de décimos de ponto. Uma barra com eixo cortado
distorceria a proporção, e por isso o subtítulo avisa explicitamente que o eixo
começa em 33%. A linha tracejada da média geral mostra quem está acima ou abaixo
dela sem obrigar o leitor a calcular. Fonte: as mesmas contagens da tabela gold
`funil_por_categoria` (conferidas no Athena).

---

## Gráfico 3: O sentimento calculado concorda com a nota dada pelo cliente?

![Sentimento por rating](img/sentimento_vs_rating.png)

**Pergunta de negócio:** posso usar o sentimento do texto como indicador de
satisfação (por exemplo, para reviews sem nota ou para monitorar atendimento)?

**Leitura:** a concordância é total: 100% das reviews de 1–2 estrelas são
negativas, 100% das de 3 são neutras e 100% das de 4–5 são positivas, em 1,25
milhão de reviews. Isso reflete o gerador (9 frases fixas com rating coerente), não
a qualidade do léxico. Com texto real, esperaríamos barras misturadas,
principalmente em 3 estrelas e em reviews com negação (ver `analise.md`).

**Por que barras empilhadas em 100%:** a pergunta é sobre a **composição** de cada
nota (que fração é negativa, neutra ou positiva), e não sobre quantas reviews cada
nota tem. Normalizar cada barra em 100% torna as notas comparáveis entre si, mesmo
que tivessem volumes diferentes. As cores formam uma escala **divergente**
(vermelho = negativo, cinza = neutro, azul = positivo), porque sentimento é uma
polaridade com um ponto neutro no meio. A ordem das notas de 1 a 5 de baixo para
cima segue a ordem natural da escala.
