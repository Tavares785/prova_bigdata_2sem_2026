# Requisitos: Prova Final de Big Data (MercadoFacil)

Fonte de verdade: `README.md`. Cada requisito abaixo cita a seção do README de origem.
Prioridade em conflito: README > esta spec > decisão técnica.
Os IDs são usados em `design.md` e `tasks.md` para rastreabilidade.

## Restrições globais (RG)

| ID | Requisito | README |
|---|---|---|
| RG-01 | Não alterar `gerar_dados.py` nem `data/amostra/`. A amostra é regenerada apenas com `python gerar_dados.py --modo amostra --seed 42 --saida data/amostra` (dentro do container, pois o Python local não tem pandas). | §1, §6 Regras |
| RG-02 | Nunca versionar credenciais AWS, `terraform.tfvars`, estado Terraform, tokens. | §6 Regras |
| RG-03 | Sem commit, push, branch ou PR sem autorização explícita do usuário. `git init` já autorizado e feito. | Usuário |
| RG-04 | Sem `terraform apply`, `terraform destroy` ou qualquer operação AWS sem autorização explícita. `terraform plan` e demais validações com credenciais ficam para etapa posterior. | Usuário |
| RG-05 | Não inventar resultados, métricas, preços, tempos, prints ou histórico de IA. Todo número em documento vem de execução real ou de fonte citada com data. | Usuário |
| RG-06 | Não gerar o dataset em escala completo (5 M eventos) sem nova autorização. Testes iniciais usam volume menor. | Usuário |
| RG-07 | Uma tarefa por vez. `docs/PROGRESSO.md` só muda para "concluída" com evidência de validação real. | Usuário |
| RG-08 | Não implementar código de estágios antes de a Spec ser aprovada pelo usuário. | Usuário |
| RG-09 | Evidências reais, com pontos de parada para capturas do usuário e sem prints fictícios (ver seção RV). | Usuário |

## Interface de execução (RI) — README §3

| ID | Requisito |
|---|---|
| RI-01 | `run.sh` executável na raiz: `./run.sh <estagio> --input <caminho> --output <caminho>`. |
| RI-02 | Estágios válidos: `wordcount stream nosql rdd sql ml nlp dw viz pipeline api`. |
| RI-03 | Código de saída 0 em sucesso; diferente de 0 para estágio desconhecido, entrada inexistente, argumento ausente ou falha de execução. |
| RI-04 | Funciona a partir de qualquer diretório de trabalho (resolve o próprio diretório) e dentro do container, sem internet e sem credenciais AWS. |
| RI-05 | `api` não usa `--output`; aceita `--port` (padrão 8000). |
| RI-06 | Estágios encadeados recebem como `--input` a saída do estágio anterior gravada em diretório temporário. O `--input` pode ser o arquivo ou o diretório que o contém; a spec exige aceitar os dois (ver design D-03). |
| RI-07 | CSV: UTF-8, separador `,`, cabeçalho, `\n`, sem índice. Valores monetários e percentuais com exatamente 2 casas (`f"{x:.2f}"`). |
| RI-08 | JSON: UTF-8, chaves ordenadas. |
| RI-09 | `--output` é um único arquivo com o nome pedido, mesmo quando o Spark gera `part-*`. |
| RI-10 | Docker: `Dockerfile` na raiz, Python 3.10, JDK 17, bibliotecas nas versões exatas de `requirements.txt`. Build pelo `Dockerfile` sem alterações e execução offline. |

## Estágios (RE) — README §4 e §5

Cada estágio: 30% executa e grava arquivo/cabeçalho; 50% regra de negócio; 20% competência verificável no código e justificada em `DECISOES.md`.

| ID | Estágio | Entrada → Saída | Regra | Competência obrigatória |
|---|---|---|---|---|
| RE-01 | wordcount | `titles.txt` → `wordcount.csv` (`word,count`) | token = `str.split()`, sem alterar caixa. Ordem: count desc, word asc | Etapas Hadoop/MapReduce explícitas no código (split, map, combine, partition, shuffle/sort, reduce) |
| RE-02 | stream | `events.jsonl` → `event_counts.csv` (`event_type,count`) | contagem total por tipo, ordem `event_type` asc | Consumo como fluxo (não lote), resultado acumulado ao fim |
| RE-03 | nosql | `products.json` → `catalog_query.json` | `{categoria: nº de produtos}`, chaves ordenadas | Modelo NoSQL escolhido + contagem como consulta/agregação nele. Parser/printer com `parse(print(parse(x))) == parse(x)`; `product_id` int, `price` float, ordem `product_id, category, brand, price, title`; teste próprio da propriedade |
| RE-04 | rdd | `events.jsonl` → `revenue_by_user.csv` (`user_id,revenue`) | soma de `price` dos `purchase` por usuário, 2 casas, só usuários com compra, `user_id` asc numérico | API RDD (SparkContext, transformações e ações explícitas). DataFrame/SQL não vale |
| RE-05 | sql | diretório com `events.parquet` e `products.parquet` → `revenue_by_category.csv` (`category,revenue`) | soma de `events.price` dos `purchase`, join por `product_id`, group by `products.category`, 2 casas, `category` asc | API estruturada do Spark com a agregação em SQL |
| RE-06 | ml | `features.parquet` → `ml_metrics.json` `{"accuracy": float}` | features `price, price_ratio, user_bucket` (nesta ordem); rótulo `converteu`; `train_test_split(X, y, test_size=0.3, random_state=42, shuffle=True)`; `DecisionTreeClassifier(random_state=42)`; `round(acc, 4)` | Scikit-learn com a configuração exata |
| RE-07 | nlp | `reviews.jsonl` → `sentiment.csv` (`review_id,tokens,sentiment`) | `tokens` = nº de tokens por `split()`; léxico positivo/negativo do README; mais pos → `pos`, mais neg → `neg`, empate (inclui 0×0) → `neu`; ordem `review_id` asc | Léxico fornecido |
| RE-08 | dw | `revenue_by_category.csv` → `top_categories.csv` (`category,revenue,rank`) | 5 maiores receitas (ou todas se <5); rank desde 1; empate: `category` asc; ordem `rank` asc; 2 casas | — |
| RE-09 | viz | `top_categories.csv` → `dashboard_dataset.csv` (`category,revenue,rank,pct_share`) | `pct_share = revenue / soma(revenue do arquivo) × 100`, 2 casas; ordem `rank` asc | — |
| RE-10 | pipeline | diretório bruto da amostra → `pipeline_summary.json` | exatamente as chaves: `event_counts`, `products_por_categoria`, `usuarios_com_receita`, `categorias_ranqueadas`, `top_category`, `ml_accuracy`, `sentiment_counts` (sempre com `neg`, `neu`, `pos`) | Executa internamente os estágios anteriores |
| RE-11 | api | `--input` diretório com `revenue_by_category.csv`, `top_categories.csv`, `dashboard_dataset.csv`, `pipeline_summary.json`; `--port` (8000) | Serviço HTTP em primeiro plano em `0.0.0.0`; lê arquivos na inicialização; só consulta; `/health` em até 30 s | Serviço HTTP real, em processo próprio, concorrente |

### Contrato HTTP (RE-11) — README §4 API

| Rota | Resposta |
|---|---|
| `GET /health` | `{"status": "ok"}` |
| `GET /receita-por-categoria` | lista de `{"category", "revenue": "0.00"}` ordenada por `category` |
| `GET /receita-por-categoria/{categoria}` | objeto `{"category","revenue"}`; inexistente → 404 `{"erro": "<msg>"}` |
| `GET /top-categorias` | conteúdo de `dashboard_dataset.csv`: `{"category","revenue","rank","pct_share"}` por `rank`; `rank` inteiro, `revenue` e `pct_share` texto com 2 casas |
| `GET /resumo` | conteúdo de `pipeline_summary.json` |
| caminho inexistente | 404 `{"erro": ...}` |
| método não permitido | 405 `{"erro": ...}` |

Todas as respostas: JSON UTF-8, chaves ordenadas.

## Parte B: Nuvem (RB) — README §4 AWS e §5 Parte B

| ID | Requisito | Peso em B |
|---|---|---|
| RB-01 | Funciona no AWS Academy Learner Lab, `us-east-1`, `LabRole` por ARN. Não criar roles/policies IAM. | obrigatório |
| RB-02 | Terraform em `aws-lab/infra/`: provider `aws` fixado em `5.31.0`; variáveis (ARN da LabRole, nome do bucket); pelo menos 3 `output`; sem segredos. | 20% (junto de RB-04) |
| RB-03 | Bucket S3 privado, removido no `destroy` (esvaziado só se o usuário habilitar `esvaziar_bucket_no_destroy`; padrão: não apagar dados sem confirmação), usando alternativa ao `aws_s3_bucket` (bloqueado por SCP), justificada em `nuvem.md`. Compatibilidade com o Lab: [A VALIDAR]. | 20% |
| RB-04 | Glue database, job `glueetl` Glue 4.0 e crawler apontando para a camada gold, com a LabRole. `terraform fmt -check` e `validate` passando; `plan` sem erros (depende de credenciais, adiado). | 20% |
| RB-05 | Camadas `raw/` (dados originais sem alteração), `silver/` (Parquet tipado e validado: tipos, nulos, duplicatas por `event_id`, `event_type` fora do domínio, preços inválidos), `quarentena/` com o motivo da rejeição. Regras em `aws-lab/REGRAS_SILVER.md`. | 30% |
| RB-06 | `gold/` com ao menos 2 tabelas de negócio, uma é receita por categoria (mesma regra do RE-05). | 30% |
| RB-07 | Job roda localmente (no container) sobre volume pequeno, entrada e saída em disco, resultado coerente. | 20% |
| RB-08 | `aws-lab/nuvem.md` com: reprodução; dimensionamento (workers/DPU); custo ponta a ponta para 1 TB por base (eventos, produtos, reviews, features) com preço unitário, fonte, data; premissas; componentes dominantes e redução; organização física (2 layouts da mesma tabela comparados no Athena); IAM de menor privilégio; restrições do Lab e contornos. | 10% |
| RB-09 | `aws-lab/scripts/` com scripts de execução/consulta. | — |
| RB-10 | `aws-lab/evidencias/` com 6 evidências reais, com data/hora, dados sensíveis mascarados: (1) `sts get-caller-identity`, (2) apply, (3) `s3 ls --summarize`, (4) Glue `SUCCEEDED`, (5) Athena na gold, (6) destroy. Rastreadas como EV-AWS-01..06 (seção RV). **Depende do usuário (capturas) e de autorização.** | 20% |
| RB-11 | Bônus (opcional, só com evidência e serviço ativo no Lab). Não faz parte do escopo base. | +1,0 |

## Parte C: Documentação (RC) — README §4 e §5 Parte C

| ID | Documento | Conteúdo exigido | Peso em C |
|---|---|---|---|
| RC-01 | `docs/fundamentos.md` | Características de Big Data com números reais dos dados; estratégia de escalabilidade e trade-offs; riscos éticos e de privacidade com norma; seção "HDFS": nº de blocos e espaço bruto de `events.jsonl` em escala com blocos de 128 MB e replicação 3, com a conta e o que cada parâmetro garante | 15% |
| RC-02 | `docs/modelo-dimensional.md` + `.sql` | Grão, tabelas, chaves, medidas, justificativa; DDL; consulta analítica para pergunta de negócio formulada | 15% |
| RC-03 | `docs/visualizacao.md` + `docs/img/*.png` | Pelo menos 2 gráficos gerados dos resultados; para cada um: pergunta, frase de leitura, justificativa do tipo | 15% |
| RC-04 | `docs/planejamento.md` + `docs/img/arquitetura.png` (+ fonte editável) | Seções: Problema de negócio, Objetivos mensuráveis, Dados e fontes, Ferramentas de Big Data, Arquitetura, Riscos, Cronograma. Desenho com camadas, fluxo, local/nuvem, API. Texto das decisões de desenho. Revisão final "o que mudou". Escrito antes da implementação, com evolução visível em commits (commits só com autorização) | 15% |
| RC-05 | `docs/analise.md` | Resultados na amostra e em escala; avaliação crítica do modelo com linha de base justificada; relação sentimento × `rating`; limitações do sentimento e melhorias; por que `event_type_idx` não pode ser feature | 15% |
| RC-06 | `docs/api.md` | Endpoints, formatos, erros, como subir e chamar, exemplos | 5% |
| RC-07 | `docs/DECISOES.md` | Para cada estágio e parte de nuvem: problema, escolha, alternativa, motivo ligado aos dados, limitações, o que mudaria. Inclui ambiente Docker e a justificativa da API. Entradas de nuvem: bucket, camadas, regras silver, tabelas gold, workers, organização física | 10% |
| RC-08 | `docs/USO_DE_IA.md`, `docs/ia/`, seção IAM em `nuvem.md` | Por uso relevante: data, ferramenta e modelo, etapa, pergunta literal, resumo da resposta, aproveitado/descartado, validação; reflexão final | 10% |

## Testes próprios (RT)

| ID | Requisito |
|---|---|
| RT-01 | Suíte pytest em `tests/` executada no container. |
| RT-02 | Um teste por estágio sobre `data/amostra/`, conferindo cabeçalho, ordenação, casas decimais, tipos e valores contra um cálculo independente (sem usar o código do estágio). |
| RT-03 | Casos de erro: entrada inexistente, estágio desconhecido, argumentos ausentes, código de saída diferente de 0. |
| RT-04 | Round-trip NoSQL por exemplos e por propriedade (`hypothesis`). |
| RT-05 | Integração: `pipeline` reproduz as saídas dos estágios individuais encadeados. |
| RT-06 | API: processo real, todos os endpoints, 404, 405, concorrência, tempo de `/health`. |
| RT-07 | Job AWS: testes de silver (cada regra de rejeição) e gold com dados sintéticos de teste e execução local sobre volume pequeno. |
| RT-08 | `run.sh` chamado de outro diretório de trabalho. |

## Controle de evidências (RV)

Origem: pedido do usuário após a Fase 2, somado às evidências que o README exige. O README prevalece em caminhos e nomes (as evidências AWS ficam em `aws-lab/evidencias/`; os registros de IA em `docs/ia/`). Demais evidências ficam em `docs/evidencias/`.

### Regras

| ID | Regra |
|---|---|
| RV-01 | Toda evidência é real, de execução que de fato ocorreu. Proibido criar print fictício, simular tela ou usar imagem ilustrativa como comprovação. |
| RV-02 | Só o usuário captura telas do seu computador, do console AWS e do Kiro. O agente nunca gera imagem de tela. Gráficos de dados (`docs/img/*.png`) e `arquitetura.png` são *arquivos de saída*, não prints, e saem de scripts versionados. **Exceção exclusiva: EV-IA-01 a EV-IA-06, históricos de conversa com IA (ver RV-10). Nenhuma outra evidência tem exceção.** |
| RV-03 | Sempre que uma tarefa depender de print, o agente **para** no ponto de parada (PP) correspondente, informa a ficha de captura (momento, tela, comando, o que deve estar visível, nome e caminho, requisito comprovado, validação) e **aguarda a confirmação do usuário**. Nenhuma etapa dependente continua antes disso. |
| RV-04 | Comando executado não equivale a evidência concluída. Uma evidência só é "concluída e validada" quando: (a) a execução real foi validada; (b) o arquivo existe no caminho exato; (c) o conteúdo foi conferido pelo agente (imagem aberta e lida, ou texto lido); (d) está associada ao requisito no índice `docs/evidencias/README.md`. |
| RV-05 | Dados sensíveis (credenciais, tokens, chaves, senhas, número da conta AWS) nunca aparecem. A máscara é uma tarja preta sólida sobre os dígitos ou o segredo apenas; região, papel, horário, status e resultado ficam visíveis. Sem desfoque (é reversível em alguns casos). Versões sem máscara não entram no repositório. |
| RV-06 | Todo print com horário: data e hora visíveis na imagem (relógio do sistema na captura de tela inteira, ou saída de `Get-Date` no terminal, ou coluna de horário do console). |
| RV-07 | Logs de texto gerados pelo agente começam com cabeçalho: comando, data/hora ISO com fuso, diretório, e passam por varredura de segredos antes de serem aceitos. |
| RV-08 | Operações AWS continuam bloqueadas (RG-04). Os pontos de parada AWS só valem depois de autorização explícita para a operação correspondente. |
| RV-09 | `PROGRESSO.md` tem a visão consolidada de cada evidência com um destes estados: `pendente`, `aguardando minha captura`, `bloqueada (autorização)`, `concluída e validada`. Estado transitório, usado só nas EV-IA (RV-10): `validada pelo agente; aguardando conferência do usuário`. |
| RV-10 | **Exceção autorizada, restrita ao histórico das conversas com IA (EV-IA-01 a EV-IA-06).** O usuário informou (2026-12-05) que o professor autorizou expressamente a entrega somente com o documento do histórico da conversa do Kiro, sem capturas de tela. Por isso, **somente para EV-IA-01 a EV-IA-06**, o histórico em Markdown em `docs/ia/` é suficiente e as capturas de tela da conversa são dispensadas. **A exceção não se estende a nenhuma outra evidência.** Mantêm integralmente os critérios originais do README e da Spec: execuções locais, Docker, testes, Terraform, AWS (EV-AWS-01 a EV-AWS-10, Glue, Athena), gráficos e arquitetura (EV-OUT-01 a EV-OUT-03), logs e demais comprovações. Os prints AWS continuam sendo capturas de tela reais do usuário, com data e hora, no caminho do README. O comprovante da autorização do professor não foi apresentado ao agente; o usuário deve guardá-lo. Mesmo com a exceção, valem: o histórico é real e não reconstruído, as lacunas conhecidas são declaradas no próprio arquivo, e cada arquivo passa pela validação do design 8.8 e pela conferência do usuário. |

### Matriz de evidências obrigatórias

Tipos: **PRINT** (captura de tela do usuário), **LOG** (texto gerado por execução real), **SAÍDA** (arquivo gerado pelo código), **AWS** (evidência obtida na AWS), **VALID** (evidência de execução ou validação), **EXIGIDA** (citada literalmente no README).
Origem: `README §` ou `Spec` (necessária para sustentar um requisito da Spec; não exigida literalmente pelo README).

#### A. Evidências AWS exigidas pelo README (§4, "Evidências")

| ID | Tipo | Origem | Arquivo | O que comprova | Tarefa |
|---|---|---|---|---|---|
| EV-AWS-01 | PRINT, AWS, EXIGIDA | README §4 item 1 | `aws-lab/evidencias/01-sts-get-caller-identity.png` | Identidade da sessão `LabRole`/`voclabs` no Learner Lab (RB-01, RB-10) | 6.10 |
| EV-AWS-02 | PRINT, AWS, EXIGIDA | README §4 item 2 | `aws-lab/evidencias/02-terraform-apply.png` | `terraform apply` concluído (RB-02..04, RB-10) | 6.11 |
| EV-AWS-03 | PRINT, AWS, EXIGIDA | README §4 item 3 | `aws-lab/evidencias/03-s3-ls-summarize.png` | Dataset em escala no S3, com volume total (RB-05, RB-10) | 6.12 |
| EV-AWS-04 | PRINT, AWS, EXIGIDA | README §4 item 4 | `aws-lab/evidencias/04-glue-job-succeeded.png` | Glue Job em `SUCCEEDED`, console em `us-east-1` (RB-04, RB-05, RB-06) | 6.13 |
| EV-AWS-05 | PRINT, AWS, EXIGIDA | README §4 item 5 | `aws-lab/evidencias/05-athena-gold.png` | Consulta Athena sobre a gold com resultado (RB-06, RB-10) | 6.14 |
| EV-AWS-06 | PRINT, AWS, EXIGIDA | README §4 item 6 | `aws-lab/evidencias/06-terraform-destroy.png` | `terraform destroy` concluído (RB-03, RB-10) | 6.17 |

#### B. Evidências AWS exigidas pelo conteúdo de `nuvem.md`

| ID | Tipo | Origem | Arquivo | O que comprova | Tarefa |
|---|---|---|---|---|---|
| EV-AWS-07 | PRINT, AWS | README §4 `nuvem.md` seção 3 ("o volume escaneado e o tempo de consulta que o Athena mostra") | `aws-lab/evidencias/07-athena-layout-a.png` | Volume escaneado e tempo da consulta no layout A (RB-08) | 6.15 |
| EV-AWS-08 | PRINT, AWS | idem | `aws-lab/evidencias/08-athena-layout-b.png` | Idem, layout B, mesma consulta (RB-08) | 6.15 |
| EV-AWS-09 | PRINT, AWS | README §4 "Bônus" (**condicional**: só se o usuário escolher um bônus) | `aws-lab/evidencias/09-bonus-<servico>.png` | Evidência do serviço bônus (RB-11) | 6.18 |
| EV-AWS-10 | LOG, AWS | README §4 Terraform item 5 (`plan` sem erros) | `docs/evidencias/aws/terraform-plan.txt` | `terraform plan` sem erros (RB-04). Texto gerado pelo agente; depende de credenciais e autorização | 6.10 |

#### C. Registro de uso de IA exigido pelo README (§IA)

O README pede "exportação ou prints" das conversas em `docs/ia/`. **Por autorização do professor informada pelo usuário (RV-10), o histórico em Markdown substitui as capturas, e só nesta categoria (EV-IA-01 a EV-IA-06).** Um registro por fase, para o relatório ser coerente com o histórico. O histórico é transcrito pelo agente a partir do contexto disponível (não é exportação do IDE), declara suas lacunas e é conferido pelo usuário contra o chat.

| ID | Tipo | Arquivo | Cobre | Tarefa |
|---|---|---|---|---|
| EV-IA-01 | **Histórico em Markdown (exceção RV-10)**; sem capturas de tela. Original EXIGIDA como "exportação ou prints" | `docs/ia/ia-01-fases-1-2.md` | Fases 1 e 2, atualização da Spec, aprovações e PP-IA-01 | PP-IA-01, antes de 3.1 |
| EV-IA-02 | **Histórico em Markdown (exceção RV-10)**; sem capturas de tela | `docs/ia/ia-02-fase-3-registro.md` | Fase 3 | fim da 3.4 |
| EV-IA-03 | **Histórico em Markdown (exceção RV-10)**; sem capturas de tela | `docs/ia/ia-03-fase-4.md` | Fase 4 | fim da 4.12 |
| EV-IA-04 | **Histórico em Markdown (exceção RV-10)**; sem capturas de tela | `docs/ia/ia-04-fase-5.md` | Fase 5 | fim da 5.8 |
| EV-IA-05 | **Histórico em Markdown (exceção RV-10)**; sem capturas de tela | `docs/ia/ia-05-fase-6.md` | Fase 6 (preparação AWS) | fim da 6.8 |
| EV-IA-06 | **Histórico em Markdown (exceção RV-10)**; sem capturas de tela | `docs/ia/ia-06-fase-7-e-aws.md` | Fase 7 e sessões AWS | fim da 7.5 |

#### D. Arquivos de saída gerados e exigidos pelo README

| ID | Tipo | Origem | Arquivo | O que comprova | Tarefa |
|---|---|---|---|---|---|
| EV-OUT-01 | SAÍDA | README §3, §4 (11 estágios) | `docs/evidencias/local/saidas-amostra/` com os 10 arquivos de saída (`wordcount.csv`, `event_counts.csv`, `catalog_query.json`, `revenue_by_user.csv`, `revenue_by_category.csv`, `ml_metrics.json`, `sentiment.csv`, `top_categories.csv`, `dashboard_dataset.csv`, `pipeline_summary.json`). A `api` não grava saída | Saídas reais da amostra, copiadas de uma execução real via `./run.sh` (RE-01..10) | 4.12 |
| EV-OUT-02 | SAÍDA | README §4 Visualização (≥ 2 PNG em `docs/img/`) | `docs/img/<nome>.png` (mínimo 2, nomes definidos em 5.3) | Gráficos gerados dos resultados reais (RC-03). **Não são prints de tela** | 5.3 |
| EV-OUT-03 | SAÍDA | README §4 Planejamento | `docs/img/arquitetura.png` e `gerar_arquitetura.py` | Desenho de arquitetura (RC-04). **Concluída e validada** na Fase 2 (imagem aberta e conferida) | 2.3 |

#### E. Evidências de execução e validação (necessárias para sustentar requisitos; texto, sem print)

| ID | Tipo | Origem | Arquivo | O que comprova | Tarefa |
|---|---|---|---|---|---|
| EV-LOC-01 | LOG, VALID | README §6 (não alterar amostra e gerador) | `docs/evidencias/local/hashes-baseline.txt` | SHA-256 da amostra, `gerar_dados.py` e `requirements.txt` antes e depois (RG-01) | 3.2 |
| EV-LOC-02 | LOG, VALID | README §1 (regenerar a amostra) | `docs/evidencias/local/regeneracao-amostra.txt` | Regeneração em diretório temporário, com `--seed 42`, comparada com a amostra (diferença apenas de CR nos textos, Parquet comparado) (RG-01) | 3.2 |
| EV-DOC-01 | LOG, VALID | README §3 (build a partir do `Dockerfile`) | `docs/evidencias/docker/docker-build.txt` | Build da imagem concluído (RI-10) | 3.1 |
| EV-DOC-02 | LOG, VALID | README §3 (Python 3.10, JDK 17, versões) | `docs/evidencias/docker/versoes.txt` | `python --version`, `java -version`, `javac -version`, `pip freeze` conferido contra `requirements.txt` (RI-10) | 3.1 |
| EV-DOC-03 | LOG, VALID | README §3 (sem internet) | `docs/evidencias/docker/execucao-sem-rede.txt` | Estágios executados com `--network none` (RI-04) | 7.2 |
| EV-TST-00 | LOG, VALID | Spec RT-03, RT-08 | `docs/evidencias/testes/cli.txt` | Testes do CLI: estágio desconhecido, entrada inexistente, outro diretório (RI-03, RI-04) | 3.4 |
| EV-TST-01..11 | LOG, VALID | README §3 e §4, Spec RT-01..06 | `docs/evidencias/testes/estagio-<nome>.txt` (`wordcount`, `stream`, `nosql`, `rdd`, `sql`, `ml`, `nlp`, `dw`, `viz`, `pipeline`, `api`) | `pytest` do estágio sobre a amostra, com a saída da execução (RE-01..11) | 4.1 a 4.11 |
| EV-TST-12 | LOG, VALID | Spec RT-01..08 | `docs/evidencias/testes/rodada-completa.txt` | `pytest` completo e 11 estágios via `run.sh` | 4.12 |
| EV-TST-13 | LOG, VALID | README §4 API (`api.md` com exemplos) | `docs/evidencias/testes/api-exemplos.txt` | Requisições e respostas reais contra a API em execução (RE-11, RC-06) | 5.5 |
| EV-TST-14 | LOG, VALID | README §4 (job testado antes da escala) | `docs/evidencias/testes/job-silver-gold.txt` | Testes de cada regra da silver e da gold com dados sintéticos (RB-05, RB-06) | 6.2 |
| EV-LOC-03 | LOG, VALID | README §5 B ("job executado localmente") | `docs/evidencias/local/job-local.txt` | Execução local do job sobre volume pequeno e comparação da gold com o estágio `sql` (RB-07) | 6.3 |
| EV-LOC-04 | LOG | README §4 Fundamentos (números reais) e HDFS | `docs/evidencias/local/metricas-fundamentos.txt` | Saída do script que extrai os números e a conta de blocos HDFS usados em `fundamentos.md` (RC-01) | 5.1 |
| EV-LOC-05 | LOG | README §4 Análise | `docs/evidencias/local/metricas-analise.txt` | Saída do script com acurácia, linha de base e sentimento × rating usados em `analise.md` (RC-05) | 5.4 |
| EV-LOC-06 | LOG | README §4 Planejamento ("commits que mostram a evolução") | `docs/evidencias/local/git-log.txt` | `git log` real. **Bloqueada**: só depois de o usuário autorizar commits (RG-03) | 7.5 |
| EV-LOC-07 | LOG, VALID | README §6 (nunca versionar segredos) | `docs/evidencias/local/varredura-seguranca.txt` | Varredura de credenciais, `tfvars` e estado (RG-02) | 7.3 |
| EV-LOC-08 | LOG | Spec RG-06 (medição de volume pequeno) | `docs/evidencias/local/dataset-pequeno.txt` | Contagens e tamanhos reais do dataset de volume pequeno, base da extrapolação (RB-08) | 6.1 |
| EV-TF-01 | LOG, VALID | README §4 Terraform item 5 | `docs/evidencias/testes/terraform-fmt-validate.txt` | `terraform fmt -check` e `validate` passando (RB-02..04) | 6.5 |

#### Evidências que **não** serão criadas (não exigidas)

- Prints de `docker build`, `pytest` e execuções locais: o log de texto reproduzível cobre o requisito, e o README não pede imagem.
- Print do crawler, da página AWS Details, de preços da AWS: preços e fontes vão em `nuvem.md` como texto, com URL e data.
- Print da Pull Request e do fork público: o README manda **conferir**, não anexar. É ação do usuário na entrega, fora do escopo da Spec.

## Critérios de aceitação globais

1. `docker build` conclui a partir do `Dockerfile` sem alterações e sem rede em tempo de execução.
2. Os 11 estágios passam em seus testes dentro do container.
3. `terraform fmt -check` e `terraform validate` passam. `plan` fica pendente de autorização.
4. Todos os documentos RC existem e citam apenas números reproduzíveis.
5. Auditoria final cruza cada ID acima com uma evidência (arquivo, teste ou saída) e informa o percentual real atendido, separando "arquivo criado" de "requisito validado".
6. Toda evidência da matriz RV está em um destes estados no PROGRESSO.md: pendente, aguardando minha captura, bloqueada (autorização) ou concluída e validada (mais o estado transitório das EV-IA, RV-09). Nenhuma tarefa que dependa de print é marcada como concluída sem que o arquivo exista, tenha sido conferido e esteja associado ao requisito.
