# Fundamentos de Big Data na MercadoFacil

Todos os números abaixo vêm de `scripts/metricas_fundamentos.py`, executado no container da prova sobre `data/amostra/` (seed 42) e sobre `aws-lab/data/escala/` (gerado com `python gerar_dados.py --modo escala --seed 42`, volume padrão de 5 milhões de eventos). A saída completa está em `docs/evidencias/local/metricas-fundamentos.txt` (EV-LOC-04).

| Métrica | Amostra | Escala (padrão do gerador) | Fator |
|---|---:|---:|---:|
| Eventos | 60 | 5 000 000 | 83 333× |
| Produtos no catálogo | 10 | 250 000 | 25 000× |
| Reviews | 15 | 1 250 000 | 83 333× |
| Títulos | 10 | 250 000 | 25 000× |
| Bytes de todos os arquivos | 27 165 B | 984 256 527 B (938,66 MiB) | 36 233× |
| `events.jsonl` | 7 790 B | 653 947 457 B (623,65 MiB) | 83 947× |
| Bytes por evento em JSONL | 129,83 | 130,79 | — |
| `events.parquet` / `events.jsonl` | 0,744 | 0,136 | — |
| Formatos distintos | 5 (JSONL, JSON, Parquet, texto, CSV de saída) | idem | — |
| Mistura de eventos (`view`/`add_to_cart`/`purchase`) | 66,7% / 23,3% / 10,0% | 60,0% / 30,0% / 10,0% | — |
| Usuários distintos | 39 | 50 | — |
| Produtos distintos que aparecem nos eventos | 10 | 250 000 | — |
| Taxa de eventos no relógio dos dados (`ts`) | 1 evento a cada 60 s | 1 evento a cada 60 s | — |

## 1. Por que é um problema de Big Data

Escolhi três características, cada uma ligada a uma decisão de arquitetura. Valor e veracidade não estão na lista porque o gerador não produz dados de custo nem erros, e eu não teria número para sustentá-los.

**Volume.** O cenário padrão já tem 938,66 MiB brutos e cresce linearmente com `--volume`. A métrica que importa é o tamanho por evento: ~130 B em JSONL, estável entre a amostra e a escala (129,83 e 130,79 B). Com ela projeto o cenário de custo da nuvem: 1 TB de eventos equivale a cerca de 8,4 bilhões de eventos (10¹² / 130,79). Esse volume não cabe na memória de uma máquina: a VM Docker usada aqui tem 3,96 GB de RAM, e só o `events.jsonl` de 1 TB tem 250 vezes isso. Por isso o processamento é particionado (Spark local, Glue na nuvem).

**Variedade.** São 5 formatos (JSONL, JSON em array, Parquet, texto livre, CSV), com três tipos de dado: transações (eventos), catálogo semiestruturado (produtos) e texto não estruturado (reviews e títulos). Cada formato pede um leitor diferente, e a escolha de formato pesa no custo. O Parquet dos eventos ocupa **13,6%** do JSONL na escala (88,9 MB contra 653,9 MB). Na amostra essa razão é 74,4%, porque o cabeçalho do Parquet domina arquivos pequenos. É por essa medida que a silver e a gold são em Parquet.

**Velocidade.** O `ts` avança 60 s por evento, então o gerador simula 1 evento por minuto, o que é baixo. A velocidade é tratada como requisito de arquitetura, não como característica medida: o estágio `stream` consome o arquivo em micro-batches (6 na amostra), e a contagem acumulada tem de ser igual à de lote. Se a taxa real fosse de milhares de eventos por segundo, a mesma consulta rodaria sobre um broker (Kafka) sem mudar a lógica.

A **cardinalidade** também pesa no desenho: 250 000 produtos distintos nos eventos contra só 5 categorias e 50 usuários. Agregar por categoria reduz 5 milhões de linhas a 5, então o shuffle da receita por categoria é pequeno. Por outro lado, o join com 250 000 produtos não cabe num *broadcast* trivial em todos os cenários, e a deduplicação por `event_id` (5 milhões de chaves) é o shuffle mais caro do job.

## 2. Estratégia de escalabilidade

**Escolha: escala horizontal com processamento particionado em Spark (Glue na nuvem), armazenamento em objetos (S3) e dados colunares particionados por data.**

* A silver é particionada por mês (`mes`, derivado do `ts` em UTC), e cada linha guarda também a data `dt`. Consultas por período leem só as partições do período.
* A gold é pré-agregada (receita por categoria, receita diária, funil). Ela tem poucas linhas e o Athena a consulta com custo quase nulo.
* Os workers do Glue são aumentados conforme o volume. O dimensionamento está em `aws-lab/nuvem.md`, com base no tempo medido localmente.

**Trade-offs.**
* Escalar horizontalmente tem custo fixo. Com a amostra, o Spark gasta mais tempo iniciando a JVM do que processando (o estágio `stream` leva ~16 s para 60 eventos). Em volume pequeno, Python puro seria mais rápido; por isso `dw` e `viz`, que leem ≤ 5 linhas, não usam Spark.
* Particionar por data acelera filtros por período, mas cria muitos arquivos pequenos se o volume diário for baixo. Na escala padrão, os 5 milhões de eventos cobrem 83 333 horas (~3 472 dias), com cerca de 1 440 eventos e ~25 KB de Parquet por dia. Partições diárias ficariam pequenas demais, e por isso a silver é mensal (~114 partições de ~0,8 MB). Com 1 TB de eventos (~8,4 bilhões, cerca de 2,4 milhões por dia no mesmo intervalo), a partição diária voltaria a ser a melhor escolha.
* A escala vertical (uma máquina maior) seria mais simples até dezenas de GB, mas não chega a 1 TB por base.

## 3. Riscos éticos e de privacidade

**Dados que exigem cuidado.**
* `user_id` com o histórico de navegação e compra é **dado pessoal** pela LGPD (Lei 13.709/2018, art. 5º, I), porque identifica uma pessoa quando ligado ao cadastro. Com ele dá para inferir hábitos, renda e interesses.
* O texto das reviews pode conter nome, telefone, endereço ou informação de saúde escrita pelo próprio cliente. Dados de saúde são **dados sensíveis** (art. 5º, II), com base legal mais restrita (art. 11).
* O modelo de conversão (estágio `ml`) usa `user_bucket`, um perfil comportamental. Decisões automatizadas baseadas nele dão ao titular o direito de pedir revisão (art. 20).

**Princípios aplicáveis (LGPD, art. 6º):** finalidade, necessidade (minimização), segurança, prevenção e transparência.

**Medidas que eu adotaria.**
1. **Pseudonimização na silver:** trocar `user_id` por um hash com chave secreta (HMAC), guardada fora do lago. As camadas analíticas não precisam do identificador real.
2. **Minimização na gold:** só agregados (por categoria, dia ou tipo). Nenhuma tabela gold desta solução tem `user_id`.
3. **Menor privilégio:** a role do job lê `raw/` e escreve `silver/` e `gold/`; analistas leem só `gold/` (ver "IAM de menor privilégio" em `aws-lab/nuvem.md`).
4. **Criptografia:** SSE-S3 em repouso e TLS em trânsito (padrão da AWS CLI e do Glue); bucket com bloqueio de acesso público (o Terraform aplica os quatro bloqueios).
5. **Retenção:** `raw/` com ciclo de vida de 30 dias; dados pessoais eliminados ao fim da finalidade (art. 16).
6. **Reviews:** remover padrões de e-mail, telefone e CPF antes de qualquer uso fora do atendimento.
7. **Viés:** auditar o modelo de conversão por `user_bucket` antes de usá-lo para ofertas ou preços diferenciados.

## HDFS: blocos e espaço do `events.jsonl` em escala

Parâmetros: bloco de 128 MiB (134 217 728 B) e fator de replicação 3. Arquivo: `events.jsonl` da escala padrão, com **653 947 457 B** (medido).

```
blocos lógicos = ceil(653 947 457 / 134 217 728) = ceil(4,872) = 5
  4 blocos cheios  = 4 × 134 217 728 = 536 870 912 B
  último bloco     = 653 947 457 − 536 870 912 = 117 076 545 B (111,65 MiB)
réplicas de bloco = 5 × 3 = 15
espaço bruto      = 653 947 457 × 3 = 1 961 842 371 B ≈ 1 870,96 MiB ≈ 1,83 GiB
```

O último bloco ocupa só os 111,65 MiB que tem; o HDFS não preenche o bloco até 128 MiB. Por isso o espaço bruto é o tamanho do arquivo vezes 3, e não 5 × 128 MiB × 3 (1 920 MiB). A conta foi feita pelo script (EV-LOC-04).

**O que cada parâmetro garante.**
* **Tamanho do bloco (128 MiB):** é a unidade de distribuição e de paralelismo. Cada bloco vira, em geral, uma tarefa de map, então este arquivo seria lido por 5 tarefas em paralelo. Blocos grandes reduzem os metadados no NameNode (5 entradas, não milhares) e favorecem leitura sequencial. Blocos pequenos dariam mais paralelismo, mas sobrecarregariam o NameNode.
* **Replicação (3):** cada bloco fica em 3 DataNodes, normalmente 2 racks diferentes. Assim o arquivo sobrevive à perda de até 2 nós com o mesmo bloco, e o escalonador pode rodar a tarefa num nó que já tem o bloco (localidade de dados). O custo é triplicar o armazenamento: 623,65 MiB viram 1,83 GiB.
