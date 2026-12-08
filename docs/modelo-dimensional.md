# Modelo dimensional da MercadoFacil

DDL e consulta: `docs/modelo-dimensional.sql`. O script `scripts/validar_modelo_dimensional.py` cria o esquema em SQLite, carrega os dados e executa a consulta. Resultado real em `docs/evidencias/local/modelo-dimensional-consulta.txt`.

## Processo de negócio e grão

O processo modelado é a **navegação e compra no marketplace**. O grão da tabela fato principal é **um evento** (uma linha de `events.jsonl`: uma visualização, uma adição ao carrinho ou uma compra).

**Por que o evento e não o pedido ou o dia.** O evento é o menor nível que os dados fornecem e responde a todas as perguntas da prova: receita (só `purchase`), funil (as três etapas) e conversão (compras / views). Um grão de pedido perderia o funil, porque views e carrinhos não são pedidos. Um grão diário pré-agregado não permitiria contar usuários distintos nem recortar por hora. Em escala são 5 milhões de linhas, e um fato de 4 chaves inteiras e 3 medidas em Parquet fica na ordem de dezenas de MB. Não há motivo de custo para agregar antes.

Há um segundo processo, as **avaliações**, num fato à parte (`fato_review`, grão: uma review). Ele não entra em `fato_evento` porque tem outro grão e outras dimensões: uma review não tem usuário nem tempo nos dados.

## Esquema estrela

```
                 dim_tempo
                     │
dim_usuario ── fato_evento ── dim_produto ── fato_review
                     │
              dim_tipo_evento
```

| Tabela | Chave | Conteúdo | Justificativa |
|---|---|---|---|
| `fato_evento` | `event_id` (dimensão degenerada) | FKs `sk_tempo`, `sk_produto`, `sk_usuario`, `sk_tipo_evento`; `ts`; medidas | `event_id` é único (é a regra de duplicata da silver) e não tem atributos próprios, então fica no fato |
| `fato_review` | `review_id` | `sk_produto`; `rating`, `qtd_tokens`, `sentimento` | permite cruzar sentimento × rating por categoria e marca |
| `dim_tempo` | `sk_tempo` = AAAAMMDDHH | data, ano, mês, dia, hora, dia da semana, fim de semana | chave inteligente legível que coincide com a partição por data; hora porque `ts` tem segundos e o gerador emite 1 evento por minuto |
| `dim_produto` | `sk_produto` (substituta) | `product_id` (natural), categoria, marca, título, preço de lista, `valido_de`/`valido_ate`/`atual` | **SCD tipo 2**: se o preço de lista ou a categoria mudar, a receita passada continua na categoria em que a venda aconteceu. A chave substituta é necessária porque o mesmo `product_id` terá várias versões |
| `dim_usuario` | `sk_usuario` | `user_ref` = HMAC do `user_id` | pseudonimização (LGPD, ver `fundamentos.md`); o fato nunca carrega o identificador real |
| `dim_tipo_evento` | `sk_tipo_evento` | `event_type`, `etapa_funil` (1, 2, 3) | domínio pequeno e fechado (3 valores); `etapa_funil` permite ordenar o funil sem `CASE` |

## Medidas

| Medida | Tipo | Aditividade | Regra |
|---|---|---|---|
| `qtd_evento` | inteiro | aditiva | sempre 1; `SUM` dá contagem em qualquer recorte |
| `receita` | `DECIMAL(18,2)` | aditiva | `preco` se `event_type = 'purchase'`, senão 0. É a mesma regra do estágio `sql` e da gold `receita_por_categoria` |
| `preco` | `DECIMAL(18,2)` | não aditiva | preço praticado no evento; usar média, não soma |
| `conversao_pct` (calculada) | — | não aditiva | `compras / views × 100`, sempre recalculada a partir das somas |
| `rating`, `qtd_tokens` | inteiro | semiaditivas | média por produto/categoria |

Guardar `receita` já zerada para eventos que não são compra deixa a medida somável sem filtro e evita o erro de somar o preço de views.

## Pergunta de negócio e consulta

**Pergunta:** *em cada categoria, como está o funil (views, carrinhos, compras), qual a taxa de conversão de view em compra e quanto rende cada view em receita?* A resposta indica em qual categoria um aumento de tráfego (marketing) traz mais receita.

A consulta está no fim de `modelo-dimensional.sql` (marcador `-- @consulta`). Resultado real sobre a **amostra**:

| categoria | views | carrinhos | compras | conversão % | receita | receita por view |
|---|---:|---:|---:|---:|---:|---:|
| livros | 16 | 7 | 2 | 12,5 | 885,52 | 55,35 |
| eletronicos | 16 | 4 | 2 | 12,5 | 679,58 | 42,47 |
| moda | 8 | 3 | 2 | 25,0 | 251,16 | 31,40 |

E sobre o **volume pequeno** (20 000 eventos, `aws-lab/data/pequeno`):

| categoria | views | carrinhos | compras | conversão % | receita | receita por view |
|---|---:|---:|---:|---:|---:|---:|
| moda | 2 434 | 1 194 | 435 | 17,87 | 107 189,71 | 44,04 |
| livros | 2 428 | 1 112 | 396 | 16,31 | 99 081,99 | 40,81 |
| esporte | 2 388 | 1 192 | 391 | 16,37 | 95 531,10 | 40,00 |
| eletronicos | 2 431 | 1 195 | 384 | 15,80 | 92 897,71 | 38,21 |
| casa | 2 433 | 1 206 | 381 | 15,66 | 91 298,55 | 37,53 |

**Leitura:** no volume pequeno, as views se distribuem quase igualmente (2 388 a 2 434 por categoria), mas `moda` converte melhor (17,87% contra 15,66% de `casa`) e rende 44,04 por view. É onde tráfego adicional traz mais receita. Na amostra, com 2 compras por categoria, as diferenças não têm significado estatístico. A receita por categoria das duas tabelas é igual à do estágio `sql` sobre os mesmos dados (conferido pelo script: `receita_igual_ao_calculo_independente: True`).

## Limitações

* Os dados não trazem pedido nem quantidade: cada `purchase` vale uma unidade.
* `dim_produto` é carregada com uma versão só (`valido_de = 2024-01-01`), porque o gerador não muda preços. O SCD tipo 2 está no esquema para quando houver histórico.
* `fato_review` não tem tempo nem usuário porque `reviews.jsonl` não tem esses campos.
* O DDL foi executado em SQLite, que aceita `DECIMAL` sem precisão fixa. Num DW real (Redshift, ou Athena com Iceberg), as chaves seriam `BIGINT` e `fato_evento` seria particionada por `sk_tempo / 100` (dia).
