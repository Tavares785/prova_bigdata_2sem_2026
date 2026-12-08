# Tarefas: Prova Final de Big Data

Regras: uma tarefa por vez; cada uma termina com evidência real (comando e saída) registrada em `docs/PROGRESSO.md`; nenhuma tarefa de código começa antes da aprovação da Spec (RG-08). Nenhum commit sem autorização (RG-03). Nenhuma operação AWS sem autorização explícita (RG-04).

**Evidências (RV):** a coluna "Evidência" cita o ID da matriz em `requirements.md` (seção RV). `PRINT` = captura de tela do usuário, com **ponto de parada (PP)**: o agente para, entrega a ficha de captura (seção "Fichas de captura" no fim deste arquivo), marca `aguardando minha captura` e só continua depois de o usuário responder "capturado" e de a imagem ser validada (design 8.4). Uma tarefa com PRINT só vira `concluída` com o arquivo no caminho exato, conferido e associado ao requisito. `LOG` = texto gerado por execução real, com cabeçalho e varredura de segredos (design 8.5).

**Exceção RV-10 (somente EV-IA-01 a EV-IA-06):** por autorização do professor informada pelo usuário, o histórico de conversas com IA em Markdown (`docs/ia/`) substitui as capturas de tela. **Nenhuma outra evidência tem exceção.** Prints AWS (Glue, Athena, `sts`, `apply`, `s3 ls`, `destroy`), execuções locais, Docker, testes, Terraform, gráficos e arquitetura mantêm os critérios originais. Nas tarefas com PP-IA, o ponto de parada pede a **conferência do usuário** contra o chat, não uma captura (design 8.8).

## Fase 2: Planejamento e documentação inicial (concluída e aprovada)

| # | Tarefa | Arquivos | Req. | Evidência | Validação |
|---|---|---|---|---|---|
| 2.1 | Criar `docs/PROGRESSO.md` | `docs/PROGRESSO.md` | RG-07 | — | Arquivo existe com todas as tarefas |
| 2.2 | `docs/planejamento.md` (7 seções) | `docs/planejamento.md` | RC-04 | — | Seções conferidas |
| 2.3 | `docs/img/arquitetura.png` e fonte | `docs/img/*` | RC-04 | EV-OUT-03 (SAÍDA) | PNG aberto e conferido; texto cortado corrigido |
| 2.4 | `docs/DECISOES.md` inicial | `docs/DECISOES.md` | RC-07 | — | Todas as seções do template |
| 2.5 | `.gitattributes` | `.gitattributes` | RI-04 | — | `git check-attr` |
| 2.6 | Estrutura de evidências: `docs/evidencias/` (índice e subpastas), padrão `_sem-mascara/` no `.gitignore`, controle consolidado no `PROGRESSO.md` | `docs/evidencias/**`, `.gitignore`, `docs/PROGRESSO.md` | RV-01..09 | — | Pastas e `README.md` existem; índice cobre todos os IDs da matriz; nenhuma evidência fictícia |

## Fase 3: Ambiente (formalmente concluída em 2026-12-05)

| # | Tarefa | Req. | Evidência | Validação |
|---|---|---|---|---|
| **PP-IA-01** | **Ponto de parada antes de começar:** registro da conversa das Fases 1 e 2 e da atualização da Spec (ficha IA). **Critério (RV-10):** histórico em Markdown `docs/ia/ia-01-fases-1-2.md`, sem capturas, por autorização do professor informada pelo usuário | RC-08 | EV-IA-01 (histórico em Markdown) | Validação do design 8.8. **Concluído em 2026-12-05:** `ia-01-fases-1-2.md` (60 437 B, SHA-256 `EAC51BBC7B678FA64371A59C9B379BB5289499660B198CA61531557AEBCFD0DA`) validado pelo agente e conferido pela usuária contra o histórico da conversa, que confirmou que as mensagens estão corretas. Estado de EV-IA-01: `concluída e validada` |
| 3.1 | `Dockerfile` (D-16, com `openjdk-17-jdk-headless`) e `.dockerignore` | RI-10 | EV-DOC-01, EV-DOC-02 (LOG) | `docker build` conclui; `python --version` = 3.10.x; `java -version` = 17; `javac -version` = 17; `pip freeze` bate com `requirements.txt`. **Concluída em 2026-12-05:** build aprovado; Python 3.10.22, OpenJDK e `javac` 17.0.21.1; `pip check` sem problemas; `JAVA_HOME=/usr/local/java17` (link simbólico para o JDK) |
| 3.2 | Regenerar a amostra **em diretório temporário** no container com `--seed 42` e comparar com `data/amostra/`. Os arquivos de texto locais têm CRLF e o gerador grava LF: comparar texto após normalizar fim de linha e Parquet byte a byte. Só sobrescrever `data/amostra/` com autorização | RG-01 | EV-LOC-01, EV-LOC-02 (LOG) | SHA-256 antes e depois; diferenças limitadas a CR nos textos, ou autorização do usuário. **Concluída em 2026-12-05:** 3 Parquet idênticos byte a byte; 4 textos iguais após normalizar CRLF/LF; 8 arquivos originais da amostra, `gerar_dados.py` e `requirements.txt` intactos; `data/amostra/` não foi sobrescrita |
| 3.3 | Esqueleto `src/mercadofacil` (`cli.py`, `io_utils.py`, `spark_utils.py`) e `run.sh` | RI-01..05, RI-07..09 | — | `./run.sh foo` ≠ 0; entrada inexistente ≠ 0; chamada de outro cwd funciona. **Concluída em 2026-12-05:** CLI com os 11 estágios; códigos de saída 0, 1 (falha ou estágio ainda não implementado), 2 (uso incorreto) e 3 (entrada inexistente); `run.sh` em LF, executável e independente do diretório de trabalho. Os estágios ainda não têm implementação (Fase 4) |
| 3.4 | Testes do CLI e de `io_utils` (formatação 2 casas, escrita atômica, `resolver_entrada`) | RT-01, RT-03, RT-08 | EV-TST-00 (LOG) | `pytest` no container passa. **Concluída em 2026-12-05:** 113 testes aprovados em 32,22 s (suíte completa); 59 testes da CLI aprovados (EV-TST-00). Fecha com **PP-IA-02** (registro da Fase 3, EV-IA-02; histórico em Markdown, RV-10). **Concluído em 2026-12-05:** histórico em `docs/ia/ia-02-fase-3-registro.md` (45 774 B, SHA-256 `2FFC29B5D154931AD0B932751F4F576682B22EABCD9315913396001297E5C708`), conferido e aprovado pela usuária. **PP-IA-02 concluído; EV-IA-02 concluída e validada.** A Fase 3 está formalmente concluída |

## Fase 4: Estágios (um por tarefa, nesta ordem)

**Estado em 2026-12-07:** 4.1 a 4.12 executadas pelo agente; evidências EV-TST-01 a 13 e EV-OUT-01 concluídas e validadas (conferidas pela usuária em 2026-12-07). PP-IA-03 pendente.

Cada tarefa: teste primeiro (cálculo independente sobre a amostra), implementação, execução via `./run.sh` no container, conferência de cabeçalho, ordenação, casas e tipos, e registro das decisões em `DECISOES.md`. Cada uma gera o log `docs/evidencias/testes/estagio-<nome>.txt` (LOG). Nenhuma exige print de tela.

| # | Estágio | Req. | Evidência | Validação específica |
|---|---|---|---|---|
| 4.1 | `wordcount` | RE-01 | EV-TST-01 | Fases MapReduce visíveis no código; saída igual a `Counter` independente; ordem count desc, word asc |
| 4.2 | `stream` | RE-02 | EV-TST-02 | `isStreaming` verdadeiro, ≥2 micro-batches, contagem igual à independente |
| 4.3 | `nosql` + parser/printer | RE-03 | EV-TST-03 | Round-trip (exemplos + `hypothesis`); chaves ordenadas; ordem de campos; documentação diz que é implementação didática, sem MongoDB |
| 4.4 | `rdd` | RE-04 | EV-TST-04 | Sem import de `pyspark.sql` no módulo; ordem numérica de `user_id`; 2 casas |
| 4.5 | `sql` | RE-05 | EV-TST-05 | Consulta SQL no código; soma igual à independente com `Decimal` |
| 4.6 | `ml` | RE-06 | EV-TST-06 | Config exata conferida; `accuracy` com ≤ 4 casas; reproduzível em duas execuções |
| 4.7 | `nlp` | RE-07 | EV-TST-07 | Léxico idêntico ao README; testes de **ocorrências** (token repetido conta cada vez) contra tokens distintos; empate e 0×0 → `neu`; ordem por `review_id` |
| 4.8 | `dw` | RE-08 | EV-TST-08 | Top 5, desempate, menos de 5 categorias, `rank` desde 1 |
| 4.9 | `viz` | RE-09 | EV-TST-09 | Soma de `pct_share` ≈ 100 (±0,05); ordem por `rank` |
| 4.10 | `pipeline` | RE-10 | EV-TST-10 | 7 chaves exatas; `sentiment_counts` com 3 chaves; igual aos estágios encadeados (RT-05) |
| 4.11 | `api` | RE-11, RT-06 | EV-TST-11 | Processo real; todos os endpoints; 404 e 405 com `{"erro"}`; 20 clientes concorrentes; `/health` < 30 s |
| 4.12 | Rodada completa: `pytest` inteiro e os 11 estágios via `run.sh` no container, a partir da amostra | RT-01..08 | EV-TST-12 (LOG), EV-OUT-01 (SAÍDA) | Saída do pytest; 10 arquivos de saída copiados para `docs/evidencias/local/saidas-amostra/`. Fecha com **PP-IA-03** (EV-IA-03; histórico em Markdown, RV-10) |

## Fase 5: Documentação (depende dos resultados reais da Fase 4)

**Estado em 2026-12-07:** 5.1 a 5.8 executadas pelo agente (EV-LOC-04, EV-LOC-05, EV-OUT-02); conferidas pela usuária em 2026-12-07. PP-IA-04 pendente.

| # | Tarefa | Req. | Evidência | Validação |
|---|---|---|---|---|
| 5.1 | Medir métricas de Big Data na amostra e, com volume pequeno autorizado, em escala reduzida; `docs/fundamentos.md` com conta HDFS | RC-01 | EV-LOC-04 (LOG) | Todo número com comando de origem; conta de blocos conferida por script |
| 5.2 | `docs/modelo-dimensional.md` e `.sql` | RC-02 | — | DDL com sintaxe revisada e consulta executada sobre dados de exemplo (a definir o motor) |
| 5.3 | Gráficos PNG e `docs/visualizacao.md` | RC-03 | EV-OUT-02 (SAÍDA) | Pelo menos 2 PNG gerados por script a partir de `dashboard_dataset.csv` e de outro resultado real; imagens abertas e conferidas. **Não são prints de tela** |
| 5.4 | `docs/analise.md` (inclui `event_type_idx`, linha de base, sentimento × rating) | RC-05 | EV-LOC-05 (LOG) | Números reproduzíveis por script versionado |
| 5.5 | `docs/api.md` | RC-06 | EV-TST-13 (LOG) | Exemplos executados contra a API real |
| 5.6 | `docs/DECISOES.md` completo | RC-07 | — | Todos os campos **[a medir]** fechados com números reais |
| 5.7 | `docs/USO_DE_IA.md` e `docs/ia/` com registros reais (históricos em Markdown, por exceção RV-10 que vale só para EV-IA; citar a autorização do professor informada pelo usuário) | RC-08 | EV-IA-01..04 existentes | Cada entrada com data, ferramenta, modelo, pergunta literal; cada arquivo de `docs/ia/` citado no relatório; sem histórico inventado |
| 5.8 | Revisar `planejamento.md` e a arquitetura final ("o que mudou") | RC-04 | EV-OUT-03 atualizada se mudar | Seção 8 preenchida. Fecha com **PP-IA-04** (EV-IA-04; histórico em Markdown, RV-10) |

## Fase 6: AWS

### 6A. Preparação local (sem AWS)

**Estado em 2026-12-07:** 6.1 a 6.8 executadas pelo agente (EV-LOC-08, EV-TST-14, EV-LOC-03, EV-TF-01); conferidas pela usuária em 2026-12-07. PP-IA-05 pendente. 6B continua bloqueada.

| # | Tarefa | Req. | Evidência | Validação |
|---|---|---|---|---|
| 6.1 | Gerar dataset de volume pequeno (valor a combinar) em `aws-lab/data/` e medir tamanho real; estimar a escala a partir dele | RG-06 | EV-LOC-08 (LOG) | `du` e contagens reais |
| 6.2 | `aws-lab/job/etl_job.py` com testes de silver (cada regra) e gold, usando **dados sintéticos separados da amostra** | RB-05, RB-06 | EV-TST-14 (LOG) | `pytest` do job passa |
| 6.3 | Execução local do job sobre o volume pequeno; conferir gold com o estágio `sql` | RB-07 | EV-LOC-03 (LOG) | Receita por categoria igual à do estágio `sql` sobre os mesmos dados |
| 6.4 | `aws-lab/REGRAS_SILVER.md` | RB-05 | — | Cada regra do código tem entrada e vice-versa |
| 6.5 | Terraform em `aws-lab/infra/` (provider 5.31.0, bucket por `terraform_data`+CLI sem apagar dados no destroy por padrão, Glue db/job/crawler, variáveis, ≥ 3 outputs, `terraform.tfvars.example`) | RB-01..04 | EV-TF-01 (LOG) | `terraform fmt -check` e `terraform validate` (`init` baixa o provider: exige rede; não usa credenciais AWS) |
| 6.6 | Scripts: geração/upload (`aws s3 sync`), execução do job, consulta Athena, esvaziamento com confirmação digitada, teardown | RB-09 | — | `bash -n`/`Test-Path`; não executados na AWS |
| 6.7 | `aws-lab/nuvem.md`: reprodução, dimensionamento, custo com preços oficiais e datas, organização física, IAM mínimo, restrições | RB-08 | — | Cada preço com URL e data; seções que dependem da AWS marcadas "pendente" |
| 6.8 | `aws-lab/evidencias/README.md` com checklist e comandos prontos (conforme as fichas) | RB-10 | — | Nenhum arquivo de evidência criado antes da execução real. Fecha com **PP-IA-05** (EV-IA-05; histórico em Markdown, RV-10) |

### 6B. Execução na AWS (**bloqueada**; cada passo exige autorização explícita do usuário antes de começar)

| # | Tarefa | Req. | Evidência | Ponto de parada |
|---|---|---|---|---|
| 6.9 | Portão: o usuário autoriza a sessão AWS, informa o ARN da `LabRole` e o nome do bucket (nunca credenciais no chat) | RG-04 | — | — |
| 6.10 | Identidade e `terraform plan` | RB-01, RB-04 | EV-AWS-01 (PRINT), EV-AWS-10 (LOG) | **PP-A1** |
| 6.11 | `terraform apply` (inclui a validação de `CreateBucket` via CLI no Lab) | RB-02..04 | EV-AWS-02 (PRINT) | **PP-A2** |
| 6.12 | Gerar dataset em escala (autorização própria, RG-06), upload `aws s3 sync` e totalização | RB-05 | EV-AWS-03 (PRINT) | **PP-A3** |
| 6.13 | Job Glue: primeiro com volume pequeno, depois completo, até `SUCCEEDED` | RB-04..06 | EV-AWS-04 (PRINT) | **PP-A4** |
| 6.14 | Crawler e consulta Athena na gold; comparar com o estágio `sql` sobre os mesmos dados | RB-06 | EV-AWS-05 (PRINT) | **PP-A5** |
| 6.15 | Duas organizações físicas da mesma tabela e a mesma consulta no Athena | RB-08 | EV-AWS-07, EV-AWS-08 (PRINT) | **PP-A7**, **PP-A8** |
| 6.16 | Completar `nuvem.md` com números lidos das imagens e dos logs (tempo do job, volume escaneado) e recalcular o custo | RB-08 | — | — |
| 6.17 | Esvaziamento explícito do bucket (confirmação digitada) e `terraform destroy` | RB-03 | EV-AWS-06 (PRINT) | **PP-A6** |
| 6.18 | Bônus (**opcional**, só se o usuário escolher e o serviço estiver ativo no Lab) | RB-11 | EV-AWS-09 (PRINT) | **PP-A9** |

## Fase 7: Auditoria final

**Estado em 2026-12-07:** 7.1 a 7.4 executadas pelo agente (índice atualizado, EV-DOC-03, EV-LOC-07); 7.5 bloqueada sem commits autorizados.

| # | Tarefa | Evidência | Validação |
|---|---|---|---|
| 7.1 | Matriz de rastreabilidade: cada ID de `requirements.md`, inclusive RV, para arquivo, teste ou saída | `docs/evidencias/README.md` completo | Tabela completa; nenhuma evidência marcada como concluída sem arquivo conferido |
| 7.2 | `docker build` limpo e `pytest` completo no container, com `--network none` na execução | EV-DOC-03 (LOG) | Saída real |
| 7.3 | Auditoria de segurança: credenciais, `tfvars`, estado, tokens; conferência do `.gitignore`; varredura das imagens e logs de evidência | EV-LOC-07 (LOG) | Varredura sem achados |
| 7.4 | Conferir que `gerar_dados.py` e `data/amostra/` estão intactos | EV-LOC-01 atualizado | Hashes iguais aos da 3.2 |
| 7.5 | `git log` (**só se o usuário autorizou commits**) e relatório final com % real de conclusão. Fecha com **PP-IA-06** (EV-IA-06; histórico em Markdown, RV-10) | EV-LOC-06 (LOG, bloqueada sem autorização) | Percentual calculado sobre IDs validados |

---

## Fichas de captura (PRINT)

Todas seguem a validação da seção 8.4 do `design.md` (PNG válido, largura ≥ 800 px, tamanho > 10 KB, imagem aberta e conferida pelo agente, nenhuma credencial ou conta visível, hash registrado no índice). As fichas AWS só valem depois da autorização da tarefa correspondente. Sempre captura de tela inteira ou janela com o **relógio do sistema visível**, a menos que o horário apareça no próprio comando ou console.
`<bucket>` e `<job>` são os nomes que você definirá na tarefa 6.9. Terminal: PowerShell, na raiz do repositório, com as credenciais do Learner Lab em variáveis de ambiente (AWS Details → Show; **nunca cole as credenciais no chat nem as versione**).

### EV-AWS-01 · PP-A1 (tarefa 6.10)
| Campo | Conteúdo |
|---|---|
| Momento | Logo depois de configurar as credenciais da sessão do Lab, antes de qualquer outro comando AWS |
| Tela/ferramenta | Terminal PowerShell |
| Comando antes da captura | `Get-Date -Format "yyyy-MM-dd HH:mm:ss zzz"; "Regiao: $env:AWS_DEFAULT_REGION"; aws sts get-caller-identity` |
| Deve estar visível | Data e hora; `Regiao: us-east-1`; JSON com `Arn` contendo `assumed-role/LabRole/...` ou `voclabs`; o comando |
| Ocultar (tarja preta) | O número da conta (12 dígitos) em `Account` e dentro do `Arn`; o trecho depois dos dois pontos em `UserId` |
| Nome / caminho | `01-sts-get-caller-identity.png` em `aws-lab/evidencias/` |
| Requisito que comprova | RB-01, RB-10: execução no Learner Lab com a sessão da `LabRole`/`voclabs` |
| Validação | Seção 8.4; o agente confirma que `LabRole` ou `voclabs` e `us-east-1` estão legíveis e que a conta está coberta |

### EV-AWS-02 · PP-A2 (tarefa 6.11)
| Campo | Conteúdo |
|---|---|
| Momento | Imediatamente depois de o `apply` terminar, antes de fechar o terminal |
| Tela/ferramenta | Terminal PowerShell em `aws-lab\infra` |
| Comando antes da captura | `Get-Date -Format o; terraform apply; Get-Date -Format o` (digite `yes` quando pedido) |
| Deve estar visível | Horário inicial e final; `Apply complete! Resources: N added`; bloco `Outputs:` com ao menos 3 saídas; o comando |
| Ocultar | Número da conta no ARN da `LabRole` e em qualquer saída; nada mais |
| Nome / caminho | `02-terraform-apply.png` em `aws-lab/evidencias/` |
| Requisito que comprova | RB-02..04, RB-10: infraestrutura criada com provider fixado e `LabRole` |
| Validação | Seção 8.4; a linha `Apply complete!` precisa estar legível. Se a saída for longa, capture em duas imagens e junte, ou aumente a janela. Se `apply` falhar, **não é evidência**: registre a falha e o motivo |

### EV-AWS-03 · PP-A3 (tarefa 6.12)
| Campo | Conteúdo |
|---|---|
| Momento | Depois do upload do dataset **completo** (não o de volume pequeno) |
| Tela/ferramenta | Terminal PowerShell |
| Comando antes da captura | `Get-Date -Format o; aws s3 ls s3://<bucket>/raw/ --recursive --human-readable --summarize` |
| Deve estar visível | Horário; lista de arquivos de `raw/`; `Total Objects` e `Total Size` |
| Ocultar | Número da conta, se o nome do bucket o contiver (cobrir só os dígitos) |
| Nome / caminho | `03-s3-ls-summarize.png` em `aws-lab/evidencias/` |
| Requisito que comprova | RB-05, RB-10: dataset em escala na camada `raw/` |
| Validação | Seção 8.4; o agente compara `Total Size` e a contagem com o tamanho local medido na geração (EV-LOC-08 e a geração completa) |

### EV-AWS-04 · PP-A4 (tarefa 6.13)
| Campo | Conteúdo |
|---|---|
| Momento | Depois de a execução **completa** do job terminar com sucesso |
| Tela/ferramenta | Console AWS, Glue → ETL jobs → `<job>` → aba **Runs** |
| Comando/ação antes | Abra a linha da execução para exibir os detalhes. Não há comando |
| Deve estar visível | Nome do job; **Run status: Succeeded**; horário de início, fim e duração; seletor de região mostrando **us-east-1**; versão do Glue e tipo e número de workers se o painel exibir; relógio do sistema |
| Ocultar | Número da conta no canto superior direito do console e em ARNs |
| Nome / caminho | `04-glue-job-succeeded.png` em `aws-lab/evidencias/` |
| Requisito que comprova | RB-04..06, RB-10: job Glue 4.0 executado até `SUCCEEDED` |
| Validação | Seção 8.4; o agente confere status, região, duração e anota a duração para a extrapolação de custo em `nuvem.md` |

### EV-AWS-05 · PP-A5 (tarefa 6.14)
| Campo | Conteúdo |
|---|---|
| Momento | Depois de rodar o crawler com sucesso |
| Tela/ferramenta | Console AWS, Athena → Query editor, banco do catálogo selecionado |
| Comando/ação antes | Executar `SELECT category, revenue FROM <tabela_receita_por_categoria> ORDER BY category;` e aguardar o resultado |
| Deve estar visível | A consulta; o banco; a tabela de resultados; **Run time** e **Data scanned**; **us-east-1**; relógio do sistema |
| Ocultar | Número da conta e o nome do bucket de resultados se contiver a conta |
| Nome / caminho | `05-athena-gold.png` em `aws-lab/evidencias/` |
| Requisito que comprova | RB-06, RB-10: gold consultável com receita por categoria |
| Validação | Seção 8.4; o agente compara os valores com o estágio `sql` sobre os mesmos dados |

### EV-AWS-07 · PP-A7 e EV-AWS-08 · PP-A8 (tarefa 6.15)
| Campo | Conteúdo |
|---|---|
| Momento | Depois de existirem as duas organizações da mesma tabela (layout A e layout B) no catálogo |
| Tela/ferramenta | Console AWS, Athena → Query editor |
| Comando/ação antes | Rodar **a mesma consulta** primeiro no layout A e depois no layout B (`<tabela_layout_a>` e `<tabela_layout_b>`), uma vez cada, sem cache de resultados |
| Deve estar visível | A consulta e a tabela usada; o resultado; **Run time** e **Data scanned**; **us-east-1**; relógio |
| Ocultar | Número da conta |
| Nome / caminho | `07-athena-layout-a.png` e `08-athena-layout-b.png` em `aws-lab/evidencias/` |
| Requisito que comprova | RB-08: comparação de volume escaneado e tempo (seção 3 de `nuvem.md`) |
| Validação | Seção 8.4; o agente copia os números para `nuvem.md` e confere que as duas consultas são idênticas |

### EV-AWS-06 · PP-A6 (tarefa 6.17)
| Campo | Conteúdo |
|---|---|
| Momento | Depois do esvaziamento do bucket (feito com sua confirmação) e do `destroy` concluído |
| Tela/ferramenta | Terminal PowerShell em `aws-lab\infra` |
| Comando antes da captura | `Get-Date -Format o; terraform destroy; Get-Date -Format o` (digite `yes` quando pedido) |
| Deve estar visível | Horários; `Destroy complete! Resources: N destroyed`; o comando |
| Ocultar | Número da conta |
| Nome / caminho | `06-terraform-destroy.png` em `aws-lab/evidencias/` |
| Requisito que comprova | RB-03, RB-10: recursos removidos, bucket removido |
| Validação | Seção 8.4. Se o bucket não estiver vazio e o `destroy` falhar, isso **não é** a evidência: registre o erro, esvazie com confirmação e refaça |

### EV-AWS-09 · PP-A9 (tarefa 6.18, **condicional**)
Só existe se você escolher um bônus. A ficha será escrita quando o serviço e a evidência forem definidos, no mesmo formato acima.

### EV-IA-01..06 · PP-IA-01..06 (histórico de conversas com IA, README §IA; **exceção RV-10**)
**Critério anterior:** exportação ou capturas de tela do usuário, com data e hora visíveis.
**Critério atual, exclusivo das EV-IA-01 a EV-IA-06:** histórico em Markdown, sem capturas de tela, por autorização do professor informada pelo usuário. **Não vale para nenhuma outra evidência**; as fichas EV-AWS acima continuam exigindo capturas reais do usuário.

| Campo | Conteúdo |
|---|---|
| Momento | PP-IA-01: antes da tarefa 3.1. PP-IA-02: fim da 3.4. PP-IA-03: fim da 4.12. PP-IA-04: fim da 5.8. PP-IA-05: fim da 6.8. PP-IA-06: fim da 7.5, incluindo as sessões AWS |
| Ferramenta | Nenhuma captura. O agente transcreve o histórico da fase em Markdown, no formato do `ia-01-fases-1-2.md`; o usuário confere o arquivo contra o chat |
| Ação antes | Nenhum comando. No PP, o agente grava o `.md`, valida (design 8.8), marca `validada pelo agente; aguardando conferência do usuário` e para |
| Deve conter | Ferramenta e modelo (se informados); as mensagens literais da fase, rotuladas `Usuário` e `Kiro`, em ordem; data da sessão; omissões e lacunas declaradas; anotações do transcritor marcadas como tal |
| Não pode conter | Credenciais, tokens, números de conta; mensagens reconstruídas ou inventadas |
| Nome / caminho | `docs/ia/ia-01-fases-1-2.md`, `ia-02-fase-3-registro.md` (caminho de EV-IA-02; o antigo `ia-02-fase-3.md`, que era vazio e de origem desconhecida, não existe mais e nunca foi usado), `ia-03-fase-4.md`, `ia-04-fase-5.md`, `ia-05-fase-6.md`, `ia-06-fase-7-e-aws.md` |
| Requisito que comprova | RC-08: registros de conversa citados em `USO_DE_IA.md` (README §IA) |
| Validação | Design 8.8: UTF-8, estrutura, ordem, leitura integral, sem segredos, lacunas declaradas, SHA-256 no índice; o agente **não** reconstrói mensagens ausentes; conferência do usuário. Cada arquivo é citado em `USO_DE_IA.md` |

Observação honesta: o histórico é transcrito pelo agente a partir do contexto disponível, não é exportação do IDE, e a fidelidade não é verificável por programa. Por isso o arquivo declara suas lacunas e o usuário o confere contra o chat. O `USO_DE_IA.md` só registra o que estiver nesses arquivos.

---

## Rastreabilidade README → Spec

| Trecho do README | Requisitos | Evidências |
|---|---|---|
| §IA (relatório, `docs/ia/`) | RC-08, RV (RV-10: histórico em Markdown, só para EV-IA) | EV-IA-01..06 |
| §1 Dados (regenerar a amostra) | RG-01 | EV-LOC-01, EV-LOC-02 |
| §2 Estrutura mínima | design seção 2 | — |
| §3 Interface e ambiente | RI-01..10 | EV-DOC-01..03, EV-TST-00 |
| §4 Fundamentos / HDFS | RC-01 | EV-LOC-04 |
| §4 wordcount, stream, nosql, rdd, sql, ml, nlp, dw, viz | RE-01..09, RC-02, RC-03, RC-05 | EV-TST-01..09, EV-OUT-01, EV-OUT-02, EV-LOC-05 |
| §4 Planejamento (desenho, commits) | RC-04 | EV-OUT-03, EV-LOC-06 |
| §4 AWS Terraform (`fmt`, `validate`, `plan`) | RB-01..04 | EV-TF-01, EV-AWS-10 |
| §4 AWS ETL local e volume pequeno | RB-05..07 | EV-TST-14, EV-LOC-03, EV-LOC-08 |
| §4 Evidências 1 a 6 | RB-10 | EV-AWS-01..06 |
| §4 `nuvem.md` seção 3 (Athena) | RB-08 | EV-AWS-07, EV-AWS-08 |
| §4 Bônus | RB-11 | EV-AWS-09 (condicional) |
| §4 Análise e pipeline | RE-10, RC-05 | EV-TST-10, EV-LOC-05 |
| §4 API | RE-11, RC-06 | EV-TST-11, EV-TST-13 |
| §4 DECISOES | RC-07 | — |
| §5 Avaliação | critérios de aceitação em `requirements.md` | EV-* completos |
| §6 Entrega e regras (segredos, amostra intacta) | RG-01..03 | EV-LOC-01, EV-LOC-07 |
| §6 Entrega (`entrega/<RA>.md`, fork público) | ação do usuário, fora do escopo | — |
