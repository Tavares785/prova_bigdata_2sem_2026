# Planejamento do projeto: plataforma de dados da MercadoFacil

Escrito em 2026-12-05, antes da implementação de qualquer estágio. A fonte dos requisitos é o `README.md`; a rastreabilidade está em `.kiro/specs/prova-bigdata/`. Números citados aqui vêm do README ou de medições feitas nesta máquina (indicadas). O que ainda não foi medido está marcado como **[a medir]**.

## 1. Problema de negócio

A MercadoFacil é um marketplace. Ela gera eventos de navegação e compra (`view`, `add_to_cart`, `purchase`), tem um catálogo de produtos e recebe avaliações em texto. A diretoria precisa responder, de forma repetível e auditável:

1. Quais categorias geram mais receita e qual a participação de cada uma no total?
2. Quais usuários compram e quanto gastam?
3. Qual a distribuição de eventos por tipo (funil de conversão)?
4. É possível prever se um evento vira compra? Qual o ganho sobre um palpite trivial?
5. O que os clientes dizem nas avaliações, e isso acompanha a nota (`rating`)?

Hoje não existe uma plataforma que responda isso de ponta a ponta, da ingestão do dado bruto ao consumo por dashboard e por API. O projeto constrói essa plataforma em dois ambientes: local (amostra, container Docker) e nuvem (dataset em escala, AWS Academy Learner Lab).

## 2. Objetivos (mensuráveis)

| # | Objetivo | Critério de sucesso | Como medir |
|---|---|---|---|
| O1 | 11 estágios executáveis por `./run.sh` | Código de saída 0 e saída igual ao cálculo independente nos 11 estágios, sobre a amostra | `pytest` no container |
| O2 | Saídas no contrato do README | Cabeçalho, ordenação, 2 casas decimais e tipos exatos; arquivo único | Testes de contrato por estágio |
| O3 | Ambiente reprodutível | `docker build` a partir do `Dockerfile` e execução sem rede, com Python 3.10, JDK 17 e as versões de `requirements.txt` | Build e execução com `--network none` |
| O4 | Pipeline integrado coerente | `pipeline_summary.json` igual aos estágios isolados encadeados | Teste de integração |
| O5 | API de consulta | Todos os endpoints e erros 404/405 conforme o README; `/health` em até 30 s; 20 clientes concorrentes sem falha | Testes contra processo real |
| O6 | Infra reproduzível por código | `terraform fmt -check` e `terraform validate` passam; `plan` sem erros quando houver credenciais | Comandos do Terraform |
| O7 | ETL em camadas | Silver rejeita cada tipo de registro inválido com motivo; gold com ≥ 2 tabelas; receita por categoria do job igual ao estágio `sql` sobre os mesmos dados | Testes do job com dados sintéticos e execução local |
| O8 | Documentação completa | 9 documentos do README, 2 gráficos reais, números rastreáveis a um comando | Auditoria final |
| O9 | Execução na nuvem (**depende de autorização**) | Evidências 1 a 6 com data e hora | Prints reais, quando autorizado |

## 3. Dados e fontes

Origem única: `gerar_dados.py` (determinístico, `--seed 42`), que gera os arquivos abaixo. Não é alterado, e `data/amostra/` não é alterado.

| Arquivo | Formato | Conteúdo | Amostra (medido) |
|---|---|---|---|
| `events.jsonl` / `events.parquet` | JSON Lines / Parquet | `event_id`, `user_id`, `product_id`, `event_type`, `price`, `ts` | 60 eventos, 7 790 bytes (jsonl) |
| `products.json` / `products.parquet` | array JSON / Parquet | `product_id`, `category`, `brand`, `price`, `title` | 1 488 bytes (json) |
| `reviews.jsonl` | JSON Lines | `review_id`, `product_id`, `rating`, `text` | 15 reviews, 1 787 bytes |
| `titles.txt` | texto | um título por linha | 10 linhas, 225 bytes |
| `features.parquet` | Parquet | `event_id`, `price`, `price_ratio`, `event_type_idx`, `user_bucket`, `converteu` | 6 009 bytes |

Em escala, o gerador produz 5 milhões de eventos por padrão (`--modo escala`). Pela regra de derivação do próprio gerador, são `max(10, volume // 20)` produtos e `max(10, volume // 4)` reviews. A estimativa de tamanho em disco é de 1,5 a 2 GB, extrapolada da amostra (**[a medir]** com um volume pequeno antes de qualquer geração grande). Há 46,7 GB livres em disco.

Qualidade dos dados: o gerador produz dados limpos (sem duplicatas, nulos ou tipos inválidos injetados). A quarentena do silver só pode ser exercitada com dados sintéticos de teste, mantidos separados da amostra oficial.

Dados pessoais: `user_id` é um identificador numérico pseudonimizado no dataset. Os riscos de privacidade serão tratados em `docs/fundamentos.md`.

## 4. Ferramentas de Big Data (e por que cada uma)

Justificativas completas, com alternativas e limitações, estarão em `docs/DECISOES.md`.

| Necessidade | Ferramenta | Por que |
|---|---|---|
| Contagem de palavras no paradigma Hadoop | MapReduce em Python, com fases explícitas (split, map, combine, partition, shuffle/sort, reduce) | O README pede o paradigma, não o Hadoop. Hadoop não está em `requirements.txt` nem no ambiente de correção. **Não usa Hadoop**: é uma implementação didática das fases |
| Fluxo de eventos | Spark Structured Streaming com fonte de arquivos | Testado no container: 6 micro-batches e contagens iguais ao cálculo independente. Kafka foi descartado: sem conector nem broker offline (comprovado) |
| Catálogo (NoSQL) | Modelo de documentos com motor próprio de agregação | Produto é uma unidade autocontida. É uma **implementação didática** de operações sobre documentos, **sem usar MongoDB nem outro banco NoSQL real** |
| Receita por usuário | Spark RDD | O README exige a API de baixo nível |
| Receita por categoria | Spark SQL | O README exige API estruturada e SQL |
| Modelo preditivo | scikit-learn (`DecisionTreeClassifier`) | Configuração fixada pelo README |
| Sentimento | Léxico em Python | Léxico fornecido pelo README; sem dependências de modelos pré-treinados (offline) |
| Data Warehouse e consumo | Estágios `dw` e `viz` sobre CSV; modelo dimensional documentado | Não há SGBD de DW no ambiente. O modelo e o DDL são entregues como documentação |
| API | `http.server.ThreadingHTTPServer` (biblioteca padrão) | Requisito de serviço real e concorrente, sem pacotes extras (a correção roda sem rede) |
| Nuvem | S3, Glue 4.0 (PySpark), Glue Data Catalog, Crawler, Athena, Terraform | Exigidos pelo README e disponíveis no Learner Lab |
| Ambiente | Docker (`python:3.10-slim-bookworm` + OpenJDK 17 JDK) | Debian 13 (base padrão do `python:3.10-slim` hoje) não tem `openjdk-17` (verificado) |

## 5. Arquitetura

![Arquitetura da plataforma](img/arquitetura.png)

Fonte editável: `docs/img/gerar_arquitetura.py` (matplotlib; dependência em `docs/img/requirements-docs.txt`, fora do ambiente de correção). Para alterar o desenho, edite as listas `CAIXAS` e `SETAS` e execute o script. Não há arquivo `.excalidraw`: o desenho é gerado por código para ser reproduzível.

**Decisões de desenho**

- **Duas raias.** A raia local (container) roda tudo que a correção executa. A raia AWS roda o ETL em escala. Isso separa o que é avaliado automaticamente do que depende do Learner Lab.
- **Camadas Raw, Silver e Gold** em ambas as raias. Raw guarda o dado original sem alteração, o que permite reprocessar. Silver aplica tipos e validações e isola os rejeitados em `quarentena/` com o motivo. Gold guarda as tabelas de negócio. Localmente, a gold são os CSVs e o JSON dos estágios.
- **Processamento distribuído:** Spark (local no container, Glue na nuvem) para streaming, RDD e SQL. MapReduce em Python para o wordcount, para mostrar as fases do paradigma.
- **Data Warehouse:** o estágio `dw` produz o ranking das categorias. O modelo dimensional (fatos, dimensões, DDL) é documentado em `docs/modelo-dimensional.md`. Na nuvem, o Athena consulta a gold. A figura marca o DW como "lógico" porque não há SGBD de DW.
- **Visualização e API:** `viz` gera o dataset do dashboard e os gráficos. A API local expõe os resultados em modo somente leitura.
- **Bucket S3:** o `aws_s3_bucket` nativo é bloqueado por SCP no Learner Lab. A escolha provisória é `terraform_data` com `local-exec` chamando a AWS CLI. **O bucket não é um recurso S3 nativo do Terraform. A compatibilidade com o Learner Lab permanece [A VALIDAR].** O `destroy` esvaziará e removerá o bucket apenas por ação explícita e confirmada (ver `DECISOES.md`).
- **Segurança:** sem criar IAM, usando a `LabRole` por ARN; credenciais, `tfvars` e estado fora do git.

## 6. Riscos

| Risco | Prob. | Impacto | Mitigação |
|---|---|---|---|
| VM do Docker com 3,96 GB de RAM | Alta | Médio | Spark local com memória limitada; escala completa só no Glue |
| Gabarito divergente por arredondamento ou ordenação | Média | Alto (50% do peso de cada estágio) | Soma em centavos exatos; testes contra cálculo independente; ordenar por code point no Python |
| Build falha por mudança da imagem base | Média | Alto (estágios não pontuam) | Fixar `bookworm` (verificado: o `slim` padrão já mudou para trixie sem `openjdk-17`) |
| `run.sh` com CRLF ou sem bit de execução (desenvolvimento no Windows) | Média | Alto | `.gitattributes` com `eol=lf`; `chmod +x` no Dockerfile; teste no container |
| SCP do Learner Lab bloqueia outras ações além do bucket | Média | Médio | Registrar em `nuvem.md` e adaptar; só se descobre na AWS |
| Bucket por `local-exec` depende da AWS CLI e das credenciais no host | Média | Médio | Documentar pré-requisitos; **[A VALIDAR]** |
| Sessão do Learner Lab (~4 h) e credenciais que expiram | Alta | Médio | Validar tudo localmente antes; rodar volume pequeno primeiro; `destroy` ao fim de cada sessão (com autorização) |
| Custos e preços AWS mudam | Média | Baixo | Registrar fonte e data de consulta |
| Dados limpos não exercitam a quarentena | Certa | Médio | Dados sintéticos de teste, separados da amostra |
| Vazamento de credenciais | Baixa | Alto | `.gitignore` já cobre `tfvars`, estado, `.env`, `.aws/`; varredura na auditoria |
| Documentação com números inventados | Baixa | Alto | Todo número vem de um comando registrado ou de fonte com data |

## 7. Cronograma

Não há prazo informado no material. As fases abaixo seguem a ordem da Spec; a duração é estimativa de esforço relativo e será revisada ao fim de cada fase.

| Fase | Entregas | Esforço relativo | Estado |
|---|---|---|---|
| 1. Diagnóstico | Leitura do README, inspeção, riscos | pequeno | concluída em 2026-12-05 |
| 2. Planejamento | Spec, `planejamento.md`, arquitetura, `DECISOES.md` inicial, `.gitattributes` | pequeno | concluída em 2026-12-05 |
| 3. Ambiente | `Dockerfile`, `run.sh`, esqueleto da CLI | pequeno | concluída formalmente em 2026-12-05 (tecnicamente e com o histórico de IA da fase, PP-IA-02, aprovado) |
| 4. Código | 11 estágios, testes, integração, API | grande | pendente |
| 5. Documentação | Fundamentos, modelo dimensional, visualização, análise, API, IA | médio | pendente |
| 6. AWS (preparação) | Terraform, job, execução local, `nuvem.md`, estrutura de evidências | grande | pendente |
| 6b. AWS (execução real) | `plan`, `apply`, job, Athena, `destroy`, evidências | médio (sessão de ~4 h por tentativa) | **bloqueada até autorização** |
| 7. Auditoria | Rastreabilidade, testes finais, segurança, relatório | médio | pendente |

## 8. O que mudou em relação ao planejado

Registro feito ao fim de cada fase. A revisão final (tarefa 5.8) está no fim desta seção.

### Fase 3: Ambiente (2026-12-05; formalmente concluída)

| Planejado | O que aconteceu | Por quê |
|---|---|---|
| Imagem com JDK 17 (seção 4) | Mantido: `python:3.10-slim-bookworm` com `openjdk-17-jdk-headless`. O build foi aprovado com Python 3.10.22 e OpenJDK e `javac` 17.0.21.1 | Já decidido na Fase 2: o `python:3.10-slim` sem sufixo é Debian 13, sem `openjdk-17`; o JDK traz o `javac` que o README pede |
| `JAVA_HOME` apontando para o JDK | `JAVA_HOME=/usr/local/java17`, um link simbólico para o diretório real do JDK, criado no build | O diretório do Debian tem a arquitetura no nome (`java-17-openjdk-amd64`); o link mantém o caminho estável |
| Regenerar a amostra antes de validar (README §1) | A amostra foi regenerada num diretório temporário e comparada; `data/amostra/` não foi sobrescrita | Restrição do usuário. A comparação mostrou que os 3 Parquet são idênticos byte a byte e que os 4 textos só diferem pelo fim de linha do clone Windows (CRLF); os 8 arquivos originais continuam intactos |
| `run.sh` e esqueleto da CLI | Feitos como planejado: os 11 estágios aparecem na CLI, com códigos de saída 0, 1, 2 e 3 | — |
| Testes do CLI e de `io_utils` (tarefa 3.4) | Além desses, entrou um teste do ambiente (versões, Java, Spark local). A suíte tem 113 testes aprovados em 32,22 s no container sem rede | Comprovar o ambiente pedido pelo README dentro da própria imagem |
| Registro do histórico de IA ao fim da fase (PP-IA-02) | Feito em 2026-12-05 em `docs/ia/ia-02-fase-3-registro.md` (45 774 B, SHA-256 `2FFC29B5D154931AD0B932751F4F576682B22EABCD9315913396001297E5C708`), extraído do arquivo de sessão do Kiro IDE e conferido pela usuária. PP-IA-02 concluído | O caminho previsto na Spec, `docs/ia/ia-02-fase-3.md`, tinha ficado como arquivo vazio de origem desconhecida e depois deixou de existir; o registro usa o caminho `...-registro.md` e o arquivo antigo nunca foi usado |

Os estágios continuam sem implementação: a CLI responde "não implementado" com código 1 até a Fase 4.

### Revisão final (Fases 4 a 6A, 2026-12-07)

**Desenho de arquitetura.** `docs/img/arquitetura.png` foi revisado e continua correto. Ele já mostra as camadas raw/silver/gold, a quarentena, o fluxo da origem até a API e o Athena, e onde cada componente roda (container local ou Learner Lab). Nenhum componente novo foi criado nem removido, então a imagem não mudou (EV-OUT-03 permanece válida). As diferenças são de detalhe, listadas abaixo.

| Planejado | O que aconteceu | Por quê |
|---|---|---|
| 11 estágios, um por tarefa, com teste antes (seção 4) | Os 11 estão implementados nas tecnologias planejadas: MapReduce em Python, Structured Streaming, documentos, RDD, Spark SQL, scikit-learn, léxico, Python puro em `dw`/`viz`, pipeline no mesmo processo e `ThreadingHTTPServer`. A suíte completa passa no container, e os 10 estágios com saída rodaram via `run.sh` sem rede (EV-TST-12) | — |
| Testes do `stream` com 6 micro-batches | Confirmado: 6 lotes de 10 eventos, `isStreaming=True` e contagem igual à independente | — |
| Silver particionada por data (`dt`) | **Mudou para partição mensal (`mes`)**, mantendo `dt` como coluna | Medido na escala padrão: 5 milhões de eventos cobrem ~3 472 dias, com ~25 KB de Parquet por dia. A partição diária criaria milhares de arquivos pequenos; a mensal dá 115 partições de ~0,9 MB |
| Job com um motivo genérico de rejeição | **Mudou:** 8 motivos (`json_invalido` … `duplicata_event_id`), um por registro, na ordem fixa de `REGRAS_SILVER.md`, mais a linha original | Contagens da quarentena somáveis e auditáveis (D-silver em `DECISOES.md`) |
| Gold: receita por categoria e mais uma | 3 tabelas: `receita_por_categoria`, `receita_diaria`, `funil_por_tipo` | Respondem às perguntas 1 e 3 da seção 2 |
| Job local só sobre volume pequeno | Rodou também sobre a escala completa (5 M eventos) em 1 119 s, com a gold igual ao estágio `sql` | Dar uma medida real para o dimensionamento e o custo (`nuvem.md`), em vez de chute |
| Job com heap padrão | A primeira tentativa em escala falhou com `OutOfMemoryError` (1 GB de heap, `cache()` de 5 M linhas). Tirei o `cache()` e o heap local passou a 2 GB | A VM Docker tem 3,96 GB |
| Glue com 2 workers G.1X | **Mudou para 3** | Com 2, um é o driver e só um executa. Pela medição, 3 workers terminam em ~20 min por ~US$ 0,43, contra ~38 min e US$ 0,56 com 2 |
| `destroy` sem apagar dados por padrão | Mantido (`esvaziar_bucket_no_destroy = false`), com `esvaziar_bucket.sh` exigindo o nome digitado | Restrição da autora; o README é atendido com a variável em `true` |
| Execução na AWS (Fase 6B) | **Não executada** por este registro. As evidências 1 a 6, o `plan` com credenciais e a comparação Athena estão pendentes. O estado local do Terraform mostra um `apply` anterior, fora deste registro | Exige uma sessão do Learner Lab e autorização explícita |
| Gráficos (2) | 3 gráficos: receita por categoria, sentimento × rating e conversão por categoria | O terceiro responde à pergunta de marketing da consulta dimensional |
| Commits mostrando a evolução | Ainda não há commits (repositório sem histórico) | Commits dependem de autorização da autora |
