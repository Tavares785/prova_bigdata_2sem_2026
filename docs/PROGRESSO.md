# Progresso

Atualizado em 2026-12-05. Status: pendente, em andamento, bloqueada, concluída. "Concluída" exige validação real.

| Nº | Descrição | Status | Arquivos | Validações realizadas | Pendências |
|---|---|---|---|---|---|
| 1.1 | Diagnóstico (README, repositório, ferramentas) | concluída | — | README lido; repositório inspecionado; Python 3.11.9, Docker 29.4.3, JDK 17, Terraform 1.15.8 conferidos | Aprovado pelo usuário |
| 1.2 | `git init` | concluída | `.git/` | `git status` mostra repositório sem commits | Commits só com autorização |
| 2.0a | Docker e rede | concluída | — | Daemon ativo (8 CPUs, 3,96 GB RAM); `pypi.org` HTTP 200 dentro do container; `python:3.10-slim` = Debian 13 sem candidato `openjdk-17`; `-bookworm` tem `17.0.21.1+2-1~deb12u1` | — |
| 2.0b | Disco e tamanho estimado em escala | concluída | — | 46,7 GB livres. Estimativa 1,5 a 2 GB (extrapolação) | Medição real na tarefa 6.1 |
| 2.0c | Investigação do bucket S3 | concluída (decisão provisória) | `design.md` D-20, `DECISOES.md` | Docs do provider 5.31.0: `aws_s3control_bucket` exige `outpost_id` (descartado); `aws_s3_directory_bucket` existe (S3 Express). Escolha: `terraform_data` + CLI | **[A VALIDAR]** no Learner Lab (exige autorização) |
| 2.0d | Investigação do streaming | concluída | `design.md` D-07, `DECISOES.md` | Spike no container: 6 micro-batches; `add_to_cart=14, purchase=6, view=40` iguais ao cálculo independente; Kafka indisponível (`Failed to find data source: kafka`) | — |
| 2.0e | Validação do `javac` | concluída | `DECISOES.md` (Docker) | PySpark rodou com JRE só; `which javac` vazio no JRE; `javac 17.0.21.1` presente no `openjdk-17-jdk-headless`. Decisão: JDK | Conferir no build (3.1) |
| 2.0f | Achado: fim de linha da amostra | concluída (registrada) | `.gitattributes`, `DECISOES.md` | CR/LF contados: `events.jsonl` 60/60, `reviews.jsonl` 15/15, `products.json` 72/72, `titles.txt` 10/10 (CRLF local); gerador grava `newline="\n"` | Tarefa 3.2 compara em diretório temporário. Nada em `data/amostra/` foi alterado |
| Spec | `requirements.md`, `design.md`, `tasks.md` | concluída (aprovada pelo usuário); **regularização documental em andamento** | `.kiro/specs/prova-bigdata/*` | Aprovada pelo usuário com o controle de evidências. Os três arquivos foram restaurados de snapshots do IDE em 2026-12-05 e reaplicados (P1 a P3): JDK 17 e destroy seguro no design, item 8 e 8.8, RV-10 com escopo EV-IA-01 a EV-IA-06, fichas e tarefas. Conferidos: UTF-8 estrito, RV-10 presente nos três, sem resíduo do critério antigo, IDs de evidência coerentes entre requirements e tasks | Revisão do usuário das versões reaplicadas |
| 2.1 | `docs/PROGRESSO.md` | concluída | `docs/PROGRESSO.md` | Arquivo existe com as tarefas e estados | Atualizar a cada tarefa |
| 2.2 | `docs/planejamento.md` | concluída | `docs/planejamento.md` | 7 seções exigidas presentes (conferido por listagem de títulos); números só da amostra e do README | Seção 8 (revisão final) na tarefa 5.8 |
| 2.3 | Arquitetura | concluída | `docs/img/arquitetura.png`, `docs/img/gerar_arquitetura.py`, `docs/img/requirements-docs.txt` | PNG gerado no container (matplotlib 3.8.4) e conferido visualmente: origem, ingestão, raw/silver/gold, Spark, DW lógico, viz, API, raias local e AWS. Texto cortado corrigido na 2ª versão | Sem `.excalidraw` (fonte editável é o script Python). Revisão final na 5.8 |
| 2.4 | `docs/DECISOES.md` | concluída (versão inicial) | `docs/DECISOES.md` | Template preservado; 11 estágios, 6 entradas de nuvem, Docker e fim de linha; UTF-8 sem BOM | Campos **[a medir]** e **[A VALIDAR]** serão fechados após a implementação |
| 2.5 | `.gitattributes` | concluída | `.gitattributes` | `git check-attr`: `run.sh` e `events.jsonl` com `eol=lf`; parquet e png binários | — |
| 2.6 | Estrutura de evidências (`docs/evidencias/`, índice, `.gitignore` de `_sem-mascara/`) e controle de evidências na Spec | concluída (índice **regenerado**; aguardando sua revisão) | `docs/evidencias/**`, `.gitignore`, `.kiro/specs/prova-bigdata/*` | Pastas (`local/`, `docker/`, `testes/`, `aws/`) e padrão `_sem-mascara/` existem; Spec com seção RV e fichas reaplicada. O índice original foi esvaziado em 2026-12-05 14:34:07 e foi **regenerado** a partir da matriz recuperada (P4): 46 IDs, 46 linhas com 7 colunas, IDs iguais aos de `requirements.md` e de `PROGRESSO.md`, estados sem divergência (1 concluída, 11 bloqueadas, 34 pendentes) | O índice regenerado não é o arquivo original; sua revisão |
| RECUP | Recuperação documental (2026-12-05) | **restauração concluída; regularização documental concluída (P1 a P5)** | `docs/ia/_recuperado/` (cópias de segurança), `design.md`, `requirements.md`, `tasks.md`, `docs/PROGRESSO.md`, `docs/ia/ia-01-fases-1-2.md` | Às 14:34:07, um script meu gravou `PROGRESSO.md` e o índice de evidências vazios (a leitura falhou e não abortei). `requirements.md`, `design.md`, `tasks.md` e `ia-01-fases-1-2.md` foram removidos em seguida por uma função auxiliar minha chamada `Rd`, que no PowerShell é alias de `Remove-Item` (causa identificada depois; a hipótese inicial de ação externa estava errada). Uma segunda exclusão pelo mesmo motivo (`requirements.md`, `PROGRESSO.md` e o índice) ocorreu na revisão de leitura e foi recuperada de snapshots (backup em `_recuperado/lote-2-2026-12-05/`). Restaurados de snapshots do IDE (SHA-256 conferidos contra o `.hash` do IDE e contra `_recuperado/`). `design.md`, `PROGRESSO.md` e o índice voltaram **defasados**; `design.md`, `requirements.md`, `tasks.md` e `PROGRESSO.md` foram reaplicados e o índice foi regenerado (P1 a P4) | Causa identificada (alias `Rd`); `ia-01` com os ajustes finais (P5) e validado; `docs/ia/_recuperado/` preservada com 8 backups, destino a decidir |
| PP-IA-01 | Registro do histórico de IA das Fases 1 e 2 (EV-IA-01), em Markdown, por exceção RV-10 | **concluída (2026-12-05)** | `docs/ia/ia-01-fases-1-2.md` (60 437 B, SHA-256 `EAC51BBC7B678FA64371A59C9B379BB5289499660B198CA61531557AEBCFD0DA`) | 1ª validação das 5 capturas **reprovada** (lacunas entre imagens e sem data/hora). Critério alterado (RV-10): o professor autorizou, segundo o usuário, o histórico em Markdown sem capturas, **somente para EV-IA-01 a EV-IA-06**. Antes da perda, o `.md` (versão final, 57 935 B, SHA `6DF2CFBE…`) passou na validação estrutural. A versão restaurada era a de 14:27. Em P5 foram ajustados só o critério (exceção restrita a EV-IA-01 a 06), o parágrafo das capturas (removidas, na Lixeira) e a seção "Limite da cobertura". A versão final (60 437 B) foi validada pelo agente (UTF-8 estrito, 24 delimitadores, 6 mensagens do usuário e 6 do Kiro em ordem, 12 blocos idênticos ao snapshot de 14:27, sem segredos) e **conferida pela usuária contra o histórico da conversa, que confirmou que as mensagens estão corretas** | Nenhuma para EV-IA-01. As mensagens 7 em diante deste arquivo não têm registro nele (ver "Limite da cobertura" no arquivo); o histórico da Fase 3 está em `docs/ia/ia-02-fase-3-registro.md` (EV-IA-02, concluída e validada em 2026-12-05). Fase 4 só com autorização explícita |
| 3.1 | `Dockerfile` e `.dockerignore` | concluída | `Dockerfile`, `.dockerignore` | Build aprovado (EV-DOC-01). Python 3.10.22; OpenJDK e `javac` 17.0.21.1; `pip check` sem problemas; 7 pinos de `requirements.txt` instalados (EV-DOC-02). `JAVA_HOME=/usr/local/java17`, link simbólico para o JDK | — |
| 3.2 | Regenerar a amostra em diretório temporário e comparar | concluída | `docs/evidencias/local/*` | 3 Parquet idênticos byte a byte; 4 textos iguais após normalizar CRLF/LF; 8 arquivos originais da amostra intactos; `gerar_dados.py` e `requirements.txt` intactos (EV-LOC-01, EV-LOC-02). `data/amostra/` não foi sobrescrita | A diferença dos textos é só o fim de linha do clone Windows |
| 3.3 | Esqueleto da CLI e `run.sh` | concluída | `run.sh`, `pytest.ini`, `src/mercadofacil/` (`cli.py`, `io_utils.py`, `spark_utils.py`, `stages/`) | CLI com os 11 estágios; códigos de saída 0, 1, 2 e 3; `run.sh` em LF, executável e independente do diretório de trabalho (EV-TST-00) | Os estágios ainda não têm implementação: respondem "não implementado" com código 1 (Fase 4) |
| 3.4 | Testes da CLI, de `io_utils` e do ambiente | concluída | `tests/` (`conftest.py`, `test_cli.py`, `test_io_utils.py`, `test_ambiente.py`) | 59 testes da CLI aprovados (EV-TST-00); suíte completa com 113 testes aprovados em 32,22 s (log complementar) | — |
| PP-IA-02 | Registro do histórico de IA da Fase 3 (EV-IA-02), em Markdown, por exceção RV-10 | **concluída (2026-12-05)** | `docs/ia/ia-02-fase-3-registro.md` (45 774 B, SHA-256 `2FFC29B5D154931AD0B932751F4F576682B22EABCD9315913396001297E5C708`). O antigo `docs/ia/ia-02-fase-3.md` (era vazio, de origem desconhecida) não existe mais; nunca foi aberto, alterado nem usado | Histórico preparado pelo agente a partir do arquivo de sessão `messages.jsonl` do Kiro IDE: 5 mensagens do usuário (15:12:09 a 16:09:12) e 18 mensagens visíveis do Kiro, com as 71 ações do Kiro listadas à parte. Os 23 blocos de texto são idênticos ao registro de sessão; 0 achados na varredura de segredos; UTF-8 sem BOM; cercas em pares. Comandos da usuária no terminal estão fora do histórico do Kiro e aparecem só pelos cabeçalhos dos logs de evidência | Histórico conferido e aprovado pela usuária em 2026-12-05. Lacuna declarada, mantida: as 20 mensagens do usuário entre 14:18:14 e 15:10:27 não estão em nenhum arquivo `docs/ia/` e não foram reconstruídas. **A Fase 3 está formalmente concluída**; Fase 4 só com autorização explícita |
| 4.1 a 4.11 | 11 estágios com testes de cálculo independente | concluída (conferida pela usuária em 2026-12-07) | `src/mercadofacil/stages/*.py`, `tests/test_<estagio>.py` | Cada estágio com teste próprio e execução via `run.sh` sem rede (EV-TST-01 a 11, EV-TST-13) | `tests/test_stages_extra.py`, `test_stream_cli.py` e `test_nosql_cli.py` vieram de fora deste registro; foram mantidos e passam |
| 4.12 | Rodada completa no container | concluída (conferida pela usuária em 2026-12-07) | `docs/evidencias/testes/rodada-completa.txt`, `docs/evidencias/local/saidas-amostra/saidas-final-20261207-183340/` | Imagem `mercadofacil:final` (build `--no-cache`): 239 testes aprovados e 11 pulados em 308 s; 10 estágios com saída `exit=0`; API pronta em 0,41 s; saídas byte a byte iguais à rodada anterior (EV-TST-12, EV-OUT-01) | PP-IA-03 pendente (histórico da Fase 4) |
| 5.1 a 5.8 | Documentação | concluída (conferida pela usuária em 2026-12-07) | `docs/fundamentos.md`, `modelo-dimensional.md`/`.sql`, `visualizacao.md` + 3 PNG, `analise.md`, `api.md`, `DECISOES.md`, `USO_DE_IA.md`, `planejamento.md` (seção 8) | Números de scripts versionados: EV-LOC-04, EV-LOC-05, consulta dimensional executada em SQLite (`modelo-dimensional-consulta.txt`), EV-OUT-02; nenhum `[a medir]` restante em `DECISOES.md` | PP-IA-04 pendente; `arquitetura.png` revisada, sem mudança |
| 6.1 a 6.8 | Preparação AWS local | concluída (conferida pela usuária em 2026-12-07) | `aws-lab/job/etl_job.py`, `aws-lab/infra/*.tf`, `terraform.tfvars.example`, `aws-lab/scripts/*`, `REGRAS_SILVER.md`, `nuvem.md`, `aws-lab/evidencias/README.md` | 5 testes do job (EV-TST-14); job local em 20 000 e 5 000 000 eventos com a gold igual ao `sql` (EV-LOC-03, EV-LOC-08); `fmt -check` e `validate` exit 0 (EV-TF-01); `bash -n` nos 8 scripts | PP-IA-05 pendente. `terraform.tfstate` local registra um `apply` anterior, de fora deste registro: confirmar no Lab e destruir se ainda existir |
| 6.9 a 6.18 | Execução na AWS | bloqueada (autorização e sessão do Lab) | — | — | Exige autorização explícita; nenhuma operação AWS foi feita por este registro |
| 7.1 a 7.4 | Auditoria local | concluída pelo agente (2026-12-07) | índice de evidências, `docker/execucao-sem-rede.txt`, `local/varredura-seguranca.txt` | Build limpo e execução sem rede (EV-DOC-03); 0 segredos; `tfplan` passou a ser ignorado pelo git (falha encontrada e corrigida); hashes da amostra, do gerador e do `requirements.txt` iguais à linha de base (EV-LOC-07) | 7.5 bloqueada: sem commits autorizados (EV-LOC-06); PP-IA-06 pendente |
| 5.x | Documentação | concluída | `docs/*.md`, `docs/img/*.png` | Fundamentação, modelo dimensional, visualização, API, análise e uso de IA escritos; dois PNGs gerados a partir do dashboard | Custo AWS exige evidência real do Learner Lab |
| 6.1–6.8 | AWS: preparação local | em andamento | `aws-lab/infra`, `aws-lab/job`, `aws-lab/REGRAS_SILVER.md`, `docs/evidencias/local/job-local.txt` | Terraform 5.31.0 formatado e validado; job PySpark criado e executado localmente sobre 10.000 eventos; 5 categorias e 50 usuários na gold | AWS real e evidências dependem do Learner Lab autorizado |
| 6.9 | AWS: operações reais | bloqueada | — | — | Autorização explícita |
| 7.x | Auditoria final | em andamento | `docs/evidencias/local/saidas-amostra/fase-final`, `docs/img` | Saídas da amostra e gráficos validados localmente | Revisar commits, evidências AWS e entrega |

## Evidências: visão consolidada (46)

Matriz de origem: `.kiro/specs/prova-bigdata/requirements.md`, seção RV. Detalhe e fichas de captura: `docs/evidencias/README.md` e o fim de `tasks.md`.

Estados: `pendente` · `aguardando minha captura` · `bloqueada (autorização)` · `concluída e validada`. Estado transitório, só para EV-IA (RV-10): `validada pelo agente; aguardando conferência do usuário`.

**Exceção RV-10 (somente EV-IA-01 a EV-IA-06):** por autorização do professor informada pelo usuário em 2026-12-05, o histórico em Markdown dispensa capturas de tela da conversa. **Não vale para nenhuma outra evidência**; prints AWS (Glue, Athena e demais), execuções locais, Docker, testes, Terraform, gráficos e arquitetura mantêm os critérios originais.

Resumo em 2026-12-07: **31 concluídas e validadas** com conferência da usuária (EV-OUT-03, EV-IA-01, EV-IA-02, EV-DOC-01, EV-DOC-02, EV-TST-00, EV-LOC-01, EV-LOC-02; e, conferidas em 2026-12-07, EV-TST-01 a 14, EV-TF-01, EV-LOC-03, 04, 05, 07, 08, EV-DOC-03, EV-OUT-01, EV-OUT-02); **11 bloqueadas** (EV-AWS-01 a 10 e EV-LOC-06); **4 pendentes** (EV-IA-03 a 06). Total: 46.

| ID | Tipo | Arquivo | Requisito | Tarefa / ponto de parada | Estado |
|---|---|---|---|---|---|
| EV-AWS-01 | PRINT | aws-lab/evidencias/01-sts-get-caller-identity.png | RB-01, RB-10 | 6.10 / PP-A1 | bloqueada (autorização) |
| EV-AWS-02 | PRINT | aws-lab/evidencias/02-terraform-apply.png | RB-02..04, RB-10 | 6.11 / PP-A2 | bloqueada (autorização) |
| EV-AWS-03 | PRINT | aws-lab/evidencias/03-s3-ls-summarize.png | RB-05, RB-10 | 6.12 / PP-A3 | bloqueada (autorização) |
| EV-AWS-04 | PRINT | aws-lab/evidencias/04-glue-job-succeeded.png | RB-04..06, RB-10 | 6.13 / PP-A4 | bloqueada (autorização) |
| EV-AWS-05 | PRINT | aws-lab/evidencias/05-athena-gold.png | RB-06, RB-10 | 6.14 / PP-A5 | bloqueada (autorização) |
| EV-AWS-06 | PRINT | aws-lab/evidencias/06-terraform-destroy.png | RB-03, RB-10 | 6.17 / PP-A6 | bloqueada (autorização) |
| EV-AWS-07 | PRINT | aws-lab/evidencias/07-athena-layout-a.png | RB-08 | 6.15 / PP-A7 | bloqueada (autorização) |
| EV-AWS-08 | PRINT | aws-lab/evidencias/08-athena-layout-b.png | RB-08 | 6.15 / PP-A8 | bloqueada (autorização) |
| EV-AWS-09 | PRINT (condicional) | aws-lab/evidencias/09-bonus-<servico>.png | RB-11 | 6.18 / PP-A9 | bloqueada (autorização); só se houver bônus |
| EV-AWS-10 | LOG | docs/evidencias/aws/terraform-plan.txt | RB-04 | 6.10 | bloqueada (autorização) |
| EV-IA-01 | Histórico em Markdown (exceção RV-10) | docs/ia/ia-01-fases-1-2.md | RC-08 | PP-IA-01 (antes da 3.1) | concluída e validada (2026-12-05): conferida pela usuária contra o histórico da conversa; 60 437 B, SHA-256 `EAC51BBC7B678FA64371A59C9B379BB5289499660B198CA61531557AEBCFD0DA` |
| EV-IA-02 | Histórico em Markdown (exceção RV-10) | docs/ia/ia-02-fase-3-registro.md | RC-08 | PP-IA-02 (fim da 3.4) | concluída e validada (2026-12-05): histórico conferido e aprovado pela usuária; 45 774 B, SHA-256 `2FFC29B5D154931AD0B932751F4F576682B22EABCD9315913396001297E5C708` |
| EV-IA-03 | Histórico em Markdown (exceção RV-10) | docs/ia/ia-03-fase-4.md | RC-08 | PP-IA-03 (fim da 4.12) | pendente |
| EV-IA-04 | Histórico em Markdown (exceção RV-10) | docs/ia/ia-04-fase-5.md | RC-08 | PP-IA-04 (fim da 5.8) | pendente |
| EV-IA-05 | Histórico em Markdown (exceção RV-10) | docs/ia/ia-05-fase-6.md | RC-08 | PP-IA-05 (fim da 6.8) | pendente |
| EV-IA-06 | Histórico em Markdown (exceção RV-10) | docs/ia/ia-06-fase-7-e-aws.md | RC-08 | PP-IA-06 (fim da 7.5) | pendente |
| EV-OUT-01 | SAÍDA | docs/evidencias/local/saidas-amostra/ (10 arquivos) | RE-01..10 | 4.12 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-OUT-02 | SAÍDA | docs/img/<nome>.png (mínimo 2) | RC-03 | 5.3 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-OUT-03 | SAÍDA | docs/img/arquitetura.png (+ gerar_arquitetura.py) | RC-04 | 2.3 | concluída e validada (imagem aberta e conferida na Fase 2; SHA-256 399015373A28F5AA…, 195 558 B, conferido em 2026-12-05) |
| EV-LOC-01 | LOG | docs/evidencias/local/hashes-baseline.txt | RG-01 | 3.2 | concluída e validada (2026-12-05): 8 arquivos da amostra, `gerar_dados.py` e `requirements.txt` intactos; 1 992 B, SHA-256 `2B16B1B91F1C06C47D072BAA4A742A328C79887F4912318A40E1C25C4B7E9FC8` |
| EV-LOC-02 | LOG | docs/evidencias/local/regeneracao-amostra.txt | RG-01 | 3.2 | concluída e validada (2026-12-05): 3 Parquet idênticos byte a byte; 4 textos iguais após normalizar CRLF/LF; 2 666 B, SHA-256 `AA4AC44B416731025CDD46429C7E845C6A8FAE8FB99475E3824E025B4BAB4F4D` |
| EV-LOC-03 | LOG | docs/evidencias/local/job-local.txt | RB-07 | 6.3 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-LOC-04 | LOG | docs/evidencias/local/metricas-fundamentos.txt | RC-01 | 5.1 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-LOC-05 | LOG | docs/evidencias/local/metricas-analise.txt | RC-05 | 5.4 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-LOC-06 | LOG | docs/evidencias/local/git-log.txt | RC-04 | 7.5 | bloqueada (autorização): commits não autorizados |
| EV-LOC-07 | LOG | docs/evidencias/local/varredura-seguranca.txt | RG-02 | 7.3 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-LOC-08 | LOG | docs/evidencias/local/dataset-pequeno.txt | RB-08 | 6.1 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-DOC-01 | LOG | docs/evidencias/docker/docker-build.txt | RI-10 | 3.1 | concluída e validada (2026-12-05): build aprovado; 5 352 B, SHA-256 `253CAAB58817EE1F9B54A79A0D68C892687A6858D480D3EAD8E8D7C2169053B0` |
| EV-DOC-02 | LOG | docs/evidencias/docker/versoes.txt | RI-10 | 3.1 | concluída e validada (2026-12-05): Python 3.10.22, OpenJDK e `javac` 17.0.21.1, `pip check` sem problemas; 1 433 B, SHA-256 `E82AF0FD25E1E0281A68764980406B4018E3BF9ACADCE5EDAACB7EC914FD141A` |
| EV-DOC-03 | LOG | docs/evidencias/docker/execucao-sem-rede.txt | RI-04 | 7.2 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TF-01 | LOG | docs/evidencias/testes/terraform-fmt-validate.txt | RB-02..04 | 6.5 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-00 | LOG | docs/evidencias/testes/cli.txt | RI-03, RI-04 | 3.4 | concluída e validada (2026-12-05): 59 testes da CLI aprovados; 5 445 B, SHA-256 `7CC0DBFA5F9253B7D5744D6B61D127C053CF4FA1E53ED646C95DE1F3003EC993`. Complementar: `docs/evidencias/testes/fase3-suite-completa.txt`, 113 testes aprovados em 32,22 s; 10 081 B, SHA-256 `E4BD3019370EE4764DFE56526AED2CBE048C216D6B715EDD62DDF64C28F0B9AC` |
| EV-TST-01 | LOG | docs/evidencias/testes/estagio-wordcount.txt | RE-01 | 4.1 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-02 | LOG | docs/evidencias/testes/estagio-stream.txt | RE-02 | 4.2 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-03 | LOG | docs/evidencias/testes/estagio-nosql.txt | RE-03 | 4.3 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-04 | LOG | docs/evidencias/testes/estagio-rdd.txt | RE-04 | 4.4 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-05 | LOG | docs/evidencias/testes/estagio-sql.txt | RE-05 | 4.5 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-06 | LOG | docs/evidencias/testes/estagio-ml.txt | RE-06 | 4.6 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-07 | LOG | docs/evidencias/testes/estagio-nlp.txt | RE-07 | 4.7 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-08 | LOG | docs/evidencias/testes/estagio-dw.txt | RE-08 | 4.8 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-09 | LOG | docs/evidencias/testes/estagio-viz.txt | RE-09 | 4.9 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-10 | LOG | docs/evidencias/testes/estagio-pipeline.txt | RE-10 | 4.10 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-11 | LOG | docs/evidencias/testes/estagio-api.txt | RE-11 | 4.11 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-12 | LOG | docs/evidencias/testes/rodada-completa.txt | RT-01..08 | 4.12 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-13 | LOG | docs/evidencias/testes/api-exemplos.txt | RE-11, RC-06 | 5.5 | concluída e validada (conferida pela usuária em 2026-12-07) |
| EV-TST-14 | LOG | docs/evidencias/testes/job-silver-gold.txt | RB-05, RB-06 | 6.2 | concluída e validada (conferida pela usuária em 2026-12-07) |

## Linha de base de integridade (SHA-256, primeiros 16 caracteres, 2026-12-05)

Calculado antes de qualquer alteração e conferido no fim da Fase 2 (nenhum desses arquivos foi escrito).

| Arquivo | SHA-256 (início) |
|---|---|
| `data/amostra/events.jsonl` | F1A4B762BD794C2F |
| `data/amostra/events.parquet` | F68384D0D426F17F |
| `data/amostra/features.parquet` | 92450A1BE534DFE1 |
| `data/amostra/products.json` | B8A97A04AAE45116 |
| `data/amostra/products.parquet` | A7603C76C67A627D |
| `data/amostra/reviews.jsonl` | B9F86DD5C2DCDA50 |
| `data/amostra/titles.txt` | 3996B1DDD1415144 |
| `gerar_dados.py` | F2C025DE6E65A328 |
| `requirements.txt` | F1D15E4909EDE9CC |
