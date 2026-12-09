# Fundamentos de Big Data na MercadoFacil

Todos os números abaixo foram medidos nos arquivos gerados por
`python gerar_dados.py --modo escala --seed 42` (5 milhões de eventos) e pela
amostra (`--modo amostra`).

## 1. Por que é um problema de Big Data

Escolhi avaliar o problema pelos **5 Vs**. Para cada um, uso a métrica que mais
afeta uma decisão de arquitetura (e não só a que impressiona).

### Volume — métrica: bytes por base e crescimento linear com os eventos

| Arquivo (escala) | Linhas | Tamanho |
|---|---|---|
| `events.jsonl` | 5.000.000 | 653.947.457 B (624 MiB) |
| `events.parquet` | 5.000.000 | 88.591.951 B (84 MiB) |
| `reviews.jsonl` | 1.250.000 | 150.439.717 B (143 MiB) |
| `products.json` | 250.000 | 35.255.819 B (34 MiB) |
| `products.parquet` | 250.000 | 2.448.535 B (2,3 MiB) |
| `titles.txt` | 250.000 | 5.231.908 B (5,0 MiB) |

Um evento ocupa **~131 bytes** em JSON. No gerador, produtos = eventos ÷ 20 e
reviews = eventos ÷ 4, então todas as bases crescem juntas com o tráfego. Um
marketplace médio com 50 milhões de eventos por dia geraria ~6,5 GB/dia de JSON,
**~2,4 TB/ano** só de eventos. A pergunta de arquitetura que o volume força é se o
processamento cabe numa máquina. A 5 milhões de eventos ainda cabe (o gerador
precisou de mais de 3 GB de RAM e não rodou no container de 2,9 GB). A 1 TB por
base, que é o cenário de custo em `aws-lab/nuvem.md`, não cabe: é preciso dividir
o trabalho (Spark/Glue) e o armazenamento (S3/HDFS).

### Velocidade — métrica: eventos por unidade de tempo

O gerador espaça os eventos em `TS_STEP = 60` s, então os 5 milhões cobrem
5.000.000 min ≈ **9,5 anos** a 1 evento/min. Esse ritmo é artificial. Num
marketplace real, a mesma massa chega em poucas horas de pico (5 milhões em 8 h ≈
**174 eventos/s**). Por isso o estágio `stream` consome os eventos como fluxo
(micro-lotes com estado acumulado) e não espera o arquivo fechar. A métrica que
importa é a **latência entre o evento e o indicador**: em lote diário ela é de até
24 h; com streaming, de segundos.

### Variedade — métrica: nº de formatos e de modelos de dados

São **4 formatos** com **3 modelos** diferentes no mesmo domínio:
- semiestruturado em linhas (JSON Lines: eventos e reviews);
- documento único (array JSON: catálogo);
- colunar binário (Parquet: eventos, produtos e features);
- texto livre (`titles.txt` e o campo `text` das reviews: 9 frases-modelo, 6 a 7 tokens).

Cada estágio escolheu a ferramenta pelo modelo do dado: documentos para o catálogo,
SQL colunar para Parquet, léxico para texto.

### Veracidade — métrica: registros inválidos e erro numérico

- Os dados do gerador são limpos. Por isso **injetei** um registro inválido por
  regra (JSON truncado, `event_id` nulo, `user_id = "abc"`, `event_type = "refund"`,
  preço negativo, produto inexistente, duplicata) e o job da silver isolou 10 de 10
  na quarentena, com motivo (`aws-lab/REGRAS_SILVER.md`).
- **Erro numérico também é veracidade:** no Athena, a mesma receita somada em
  `double` sobre o JSON deu `1250454.5999999985`, e em `DECIMAL(12,2)` sobre o
  Parquet deu `1250454.60` (50 mil eventos). Por isso todas as somas monetárias do
  projeto usam decimal.

### Valor — métrica: perguntas de negócio respondidas

O dado bruto vira 3 tabelas gold (receita por categoria, funil, receita mensal), um
modelo de conversão e a classificação de 1,25 milhão de reviews. Exemplo medido: o
funil mostra que só ~10% dos eventos são compras (pesos 6 : 3 : 1), e a receita das
5 categorias fica entre 18,9% e 21,2% do total (50 mil eventos). Não há categoria
dominante para priorizar, o que já é uma resposta de negócio.

## 2. Estratégia de escalabilidade

**Escolha: escalabilidade horizontal (scale-out) com armazenamento e processamento
separados**, ou seja, S3 (armazenamento) + Glue/Spark (processamento sob demanda)
+ Athena (consulta sob demanda).

Justificativa ligada aos dados:
1. **As operações são paralelizáveis por chave.** Todas as agregações do projeto
   (por categoria, usuário, tipo de evento) são associativas: cada partição soma o
   seu pedaço e o resultado parcial é pequeno (5 categorias, 50 usuários). O
   shuffle carrega dezenas de linhas, não milhões. É o caso ideal para scale-out:
   dobrar os workers praticamente divide o tempo de leitura e de parsing.
2. **A carga é intermitente.** O ETL roda uma vez por dia (ou por hora). Com
   computação separada do armazenamento, os workers existem só durante o job
   (o Glue cobra por segundo, com mínimo de 1 min) e o dado fica no S3 a
   US$ 0,023/GB-mês.
3. **O volume cresce linearmente com o tráfego.** Scale-up (uma máquina maior)
   tem teto físico e custo crescente por unidade; scale-out cresce adicionando nós
   iguais.

Trade-offs aceitos:
- **Overhead fixo:** no Glue, o job de 50 mil eventos levou 99 s com 4 workers,
  quase tudo inicialização. Para volumes pequenos, uma máquina só (pandas) seria
  mais rápida e barata. Por isso a parte local da prova roda em uma máquina.
- **Rede:** joins grandes exigem shuffle pela rede. Mitigado com broadcast join
  (catálogo pequeno) e particionamento por `event_type`.
- **Complexidade operacional:** mais peças (Terraform, IAM, catálogo), em troca de
  elasticidade.
- **Consistência:** o S3 é fortemente consistente para leitura após escrita, mas
  não é transacional entre arquivos. Uma reescrita da gold pode ser lida pela
  metade; em produção usaria Iceberg/Delta.

## 3. Riscos éticos e de privacidade

**Norma de referência:** Lei Geral de Proteção de Dados (Lei nº 13.709/2018, LGPD),
porque a MercadoFacil trata dados de pessoas naturais no Brasil.

| Dado | Por que exige cuidado | Base na LGPD |
|---|---|---|
| `user_id` + sequência de eventos com `ts` | Mesmo pseudônimo, o histórico de navegação e compra permite perfilar e reidentificar a pessoa (horário, produtos, recorrência) | Art. 5º, I (dado pessoal: pessoa *identificável*); art. 12, §2º (dado usado para perfil comportamental é tratado como pessoal) |
| `reviews.text` | Texto livre pode conter nome, telefone, endereço ou dado sensível (saúde, religião) escrito pelo cliente | Art. 5º, II e art. 11 (dado pessoal sensível) |
| Modelo de conversão (`ml`) | Decisão automatizada que pode afetar a pessoa (preço, oferta) | Art. 20 (direito de revisão de decisões automatizadas) |
| Receita por usuário (`rdd`) | Revela o poder de compra individual | Art. 6º, III (necessidade) |

Medidas que eu adotaria:
1. **Minimização (art. 6º, III):** a gold só tem agregados por categoria e mês, sem
   `user_id`. A receita por usuário fica restrita à silver, com acesso controlado.
2. **Pseudonimização com chave separada (art. 13, §4º):** substituir `user_id` por
   um HMAC com segredo guardado em cofre (AWS Secrets Manager), fora do lake.
3. **Controle de acesso por camada:** raw e silver acessíveis só ao job (a política
   mínima está em `aws-lab/nuvem.md`); analistas leem apenas a gold pelo Athena.
4. **Criptografia:** SSE-S3 em repouso (já configurado no bucket) e TLS em trânsito;
   bloqueio de acesso público ligado.
5. **Retenção e eliminação (art. 15 e 16):** regra de ciclo de vida no S3 para
   apagar a raw após o prazo definido. Pedidos de exclusão do titular (art. 18, VI)
   exigem um formato de tabela que permita `DELETE` (Iceberg) na silver.
6. **Texto livre:** mascarar padrões de e-mail, telefone e CPF nas reviews antes da
   silver.
7. **Transparência e revisão humana do modelo (art. 20):** documentar as features
   usadas e não tomar decisões de preço individual só com base no modelo.

## 4. HDFS: quanto o `events.jsonl` em escala ocuparia

Parâmetros: bloco de **128 MB** (128 MiB = 134.217.728 bytes, o padrão do HDFS) e
**fator de replicação 3**.

```
tamanho do arquivo     = 653.947.457 bytes            (≈ 623,65 MiB)
nº de blocos           = ⌈653.947.457 / 134.217.728⌉
                       = ⌈4,8723⌉ = 5 blocos
                         (4 blocos cheios de 128 MiB + 1 bloco de ≈ 111,65 MiB)
réplicas armazenadas   = 5 blocos × 3 = 15 réplicas de bloco
espaço bruto ocupado   = 653.947.457 × 3 = 1.961.842.371 bytes (≈ 1,83 GiB)
```

O último bloco **não** ocupa 128 MiB inteiros: o HDFS grava só os bytes do arquivo,
então o espaço bruto é o tamanho × 3, e não 5 × 128 MiB × 3 (= 1.920 MiB).

O que cada parâmetro garante:
- **Tamanho do bloco (128 MB):** é a unidade de distribuição e de paralelismo. Cada
  bloco vira um *input split*, que vira uma map task. Este arquivo seria lido por 5
  mappers em paralelo. Blocos grandes mantêm pequeno o metadado no NameNode (que
  guarda em memória cada bloco e cada arquivo) e favorecem leitura sequencial.
  Blocos pequenos demais sobrecarregam o NameNode; grandes demais reduzem o
  paralelismo.
- **Fator de replicação (3):** tolerância a falhas e localidade. Cada bloco existe
  em 3 DataNodes (pela política padrão, 1 no rack local e 2 em outro rack), então o
  arquivo sobrevive à perda de até 2 nós ou de um rack inteiro. O escalonador
  também ganha 3 opções de nó para rodar a tarefa onde o dado já está. O custo é
  triplicar o espaço em disco.
