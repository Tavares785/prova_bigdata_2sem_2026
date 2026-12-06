# Modelo dimensional da MercadoFacil

DDL completo e consulta analítica: [`modelo-dimensional.sql`](modelo-dimensional.sql).

## Processo de negócio modelado

O processo central é a **jornada de compra**: o cliente vê um produto, coloca no
carrinho e compra. Escolhi modelar o evento de interação, e não só a venda, porque
as perguntas da MercadoFacil são sobre o funil (onde o cliente desiste), e não
apenas sobre faturamento. Um modelo só de vendas perderia 90% dos eventos
(pesos 6 : 3 : 1 no gerador) e não responderia nenhuma pergunta de conversão.

## Grão

**`fato_evento`: uma linha por evento de interação** (`event_id`), no nível mais
atômico disponível.

Por que o grão atômico:
- é o único que responde todas as perguntas: receita (soma das compras), funil
  (contagem por tipo) e comportamento por hora. Qualquer agregado pode ser derivado
  dele, mas o contrário não vale;
- o `event_id` vira **dimensão degenerada**, ligando cada linha à silver e à raw
  (auditoria e reprocessamento);
- o volume é administrável: 5 milhões de linhas × ~60 bytes por linha de fato com
  chaves inteiras ≈ 300 MB, contra 624 MB do JSON bruto.

Reviews têm outro grão (uma linha por avaliação, sem usuário nem horário), então
viram uma **fato separada** (`fato_review`) que compartilha `dim_produto`
(dimensão conformada). Misturar as duas obrigaria a repetir o review em cada evento
ou criar linhas de fato com medidas nulas.

## Tabelas

| Tabela | Tipo | Conteúdo | Cardinalidade (escala) |
|---|---|---|---|
| `fato_evento` | fato transacional | 1 linha por evento | 5.000.000 |
| `fato_review` | fato transacional | 1 linha por review | 1.250.000 |
| `fato_funil_diario` | fato periódica (agregado) | views, carrinhos, compras e receita por dia × produto | ≤ dias × produtos |
| `dim_data` | dimensão | calendário (ano, trimestre, mês, dia da semana, fim de semana) | ~3.470 dias |
| `dim_hora` | dimensão | hora do dia e período | 24 |
| `dim_produto` | dimensão (SCD tipo 2) | título, categoria, marca, preço de catálogo, faixa de preço | 250.000 (+ versões) |
| `dim_usuario` | dimensão (SCD tipo 1) | hash do usuário, bucket, data da 1ª compra | 50 |
| `dim_tipo_evento` | dimensão | tipo e etapa do funil | 3 |

Decisões:
- **Data e hora em dimensões separadas:** uma dimensão de minuto teria
  1.440 × 3.470 ≈ 5 milhões de linhas, do tamanho da própria fato. Separadas, ficam
  com 3.470 + 24 linhas.
- **`dim_produto` como SCD tipo 2:** o preço de catálogo e até a categoria mudam. A
  receita de 2024 tem de ser analisada com a categoria que o produto tinha em 2024.
  Para isso, versões com `valido_de`/`valido_ate`, e a fato aponta para a versão
  vigente na data do evento.
- **`dim_usuario` pseudonimizada:** guarda o HMAC do `user_id`, não o id original
  (LGPD, ver `fundamentos.md`). Com só 50 usuários a dimensão é minúscula, mas o
  modelo é o mesmo para milhões.
- **`dim_tipo_evento` com `etapa_funil`:** permite ordenar e filtrar o funil sem
  codificar `'view' < 'add_to_cart'` nas consultas.
- **`fato_funil_diario`:** agregado pré-calculado para os dashboards. É a versão
  "DW" das tabelas gold do data lake.

## Chaves

- **Chaves substitutas (`*_sk`, inteiros)** em todas as dimensões: isolam o DW de
  mudanças nas chaves de origem, permitem SCD tipo 2 (o mesmo `product_id` tem
  várias versões) e deixam a fato estreita (inteiros de 2 a 4 bytes, em vez de texto).
- **Chave natural mantida** na dimensão (`product_id`), com índice, para o ETL
  achar a versão certa.
- **`data_sk` inteligente (AAAAMMDD):** exceção deliberada. É legível e permite
  particionar a fato por intervalo de data sem join.
- **Chave da fato:** `event_id` (dimensão degenerada) em `fato_evento`;
  `(data_sk, produto_sk)` no agregado diário.

## Medidas

| Medida | Tabela | Aditividade | Observação |
|---|---|---|---|
| `qtd_evento` | fato_evento | aditiva | sempre 1. Soma = nº de eventos (contagens do funil por qualquer dimensão) |
| `qtd_compra` | fato_evento | aditiva | 1 se purchase |
| `valor_receita` | fato_evento | aditiva | preço se purchase, senão 0. É a mesma regra dos estágios sql/dw, já pronta para `SUM` |
| `preco_evento` | fato_evento | não aditiva entre tipos | somar preços de views não tem significado de negócio. Útil para média e preço praticado |
| `razao_preco` | fato_evento | não aditiva | só média/mediana (desconto ou ágio em relação ao catálogo) |
| `rating`, `qtd_tokens` | fato_review | não aditivas | média por produto/categoria |
| `qtd_review` | fato_review | aditiva | contagem de reviews |

`valor_receita` existe separada de `preco_evento` para que `SUM(valor_receita)` seja
sempre receita, sem depender de o analista lembrar o filtro `event_type = 'purchase'`.

## Consulta analítica

**Pergunta de negócio:** *"Em cada categoria, que fração dos itens colocados no
carrinho vira compra, por trimestre, e quanto de receita deixamos de capturar com
os carrinhos não convertidos?"* A resposta define em qual categoria investir
primeiro numa campanha de recuperação de carrinho abandonado.

A consulta (no fim de `modelo-dimensional.sql`) agrega a fato por
trimestre × categoria e calcula:
- a taxa de conversão carrinho → compra;
- o ticket médio;
- a receita potencial não capturada, igual a (carrinhos − compras) × ticket médio;
- o ranking de prioridade por trimestre.

Nos dados em escala, o funil por categoria (gráfico em `visualizacao.md`) mostra
cerca de 3 carrinhos para cada compra (≈ 33% de conversão), o que torna essa
receita potencial cerca de **2× a receita realizada**. A consulta transforma isso
numa lista de prioridades acionável.

## Relação com o data lake

| DW | Data lake (aws-lab) |
|---|---|
| `fato_evento` | `silver/events` (mesmo grão, já tipada e deduplicada) |
| `dim_produto` | `silver/products` |
| `fato_funil_diario` / consultas de receita | `gold/funil_por_categoria`, `gold/receita_por_categoria`, `gold/receita_mensal` |

A silver já está no grão da fato. Carregar este modelo num Redshift seria um passo
a mais no job (lookup de chaves substitutas), sem reprocessar regras de qualidade.
