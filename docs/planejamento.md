# Planejamento do projeto — MercadoFacil

> **Registro de planejamento — 9 de dezembro de 2026.** Este planejamento está sendo formalizado após o início da implementação local. O enunciado pede sua elaboração antes da implementação; não vou backdatear o documento. Os commits já existentes registram parte da evolução, e os próximos commits registrarão a integração, visualização e trabalho AWS.

## Problema de negócio

A MercadoFacil precisa transformar eventos de navegação e compra, catálogo de produtos, avaliações e atributos de conversão em indicadores confiáveis para entender receita, comportamento e sentimento dos clientes. O desafio é processar tanto uma amostra local quanto bases em escala, validar dados, preservar rastreabilidade e disponibilizar resultados para análise.

## Objetivos (mensuráveis)

1. Implementar os 11 estágios definidos no enunciado (`wordcount`, `stream`, `nosql`, `rdd`, `sql`, `ml`, `nlp`, `dw`, `viz`, `pipeline` e `api`) com as interfaces, formatos, cabeçalhos e regras especificados.
2. Executar cada estágio localmente com código de saída 0 em sucesso e erro não zero em falha; integrar a execução por `run.sh` e validar no Docker, sem depender de internet ou credenciais AWS na execução local.
3. Produzir os artefatos de negócio exigidos: contagens, receita por usuário e categoria, métricas de ML, sentimento, categorias ranqueadas e conjunto de dados para dashboard.
4. Criar pelo menos dois gráficos PNG com perguntas, leitura e justificativa documentadas; incluir o desenho de arquitetura em PNG.
5. Processar os dados em escala no Learner Lab, com camadas raw/silver/gold, quarentena documentada, no mínimo duas tabelas gold e consulta da gold no Athena, quando os serviços e limites da sessão permitirem.
6. Entregar documentação reprodutível, testes e evidências com segredos mascarados.

## Dados e fontes

- **Dados fornecidos/gerados para a prova:** `titles.txt`, `events.jsonl`, `products.json`, `reviews.jsonl` e `features.parquet`, incluindo os Parquet derivados disponíveis na amostra.
- **Geração:** `gerar_dados.py` produz dados sintéticos em volume configurável. Não alterar o gerador nem os arquivos da amostra; usar volumes pequenos para desenvolvimento e aumentar somente na execução planejada.
- **Origem local:** diretório `data/`, preservando os formatos originais necessários a cada estágio.
- **Origem em nuvem:** cópias sem alteração dos arquivos em escala em `s3://<bucket>/raw/`.

## Ferramentas de Big Data (e por que cada uma)

- **Python:** cola dos estágios, leitura/escrita de JSONL e CSV e validações.
- **PySpark RDD:** estágio `rdd`, para demonstrar transformações e ações explícitas de baixo nível.
- **Spark SQL/DataFrames:** estágio `sql`, para junção e agregação estruturada sobre Parquet.
- **scikit-learn:** divisão de treino/teste e árvore de decisão reproduzíveis no estágio `ml`.
- **Docker:** ambiente local reproduzível e validação independente de AWS.
- **Terraform:** infraestrutura AWS declarativa, versionada e recriável, sem criar roles ou políticas IAM no Learner Lab.
- **Amazon S3:** armazenamento das camadas raw, silver, gold e quarentena.
- **AWS Glue ETL, Crawler e Data Catalog:** transformação em escala, descoberta do esquema gold e catálogo das tabelas.
- **Amazon Athena:** consulta SQL às tabelas catalogadas e coleta de evidências de leitura/tempo.

## Arquitetura

![Desenho da arquitetura](img/arquitetura.png)

O desenho editável acompanha a imagem como `img/arquitetura.mmd`.

No fluxo local, o gerador e os dados da amostra alimentam os estágios Python/Spark; `run.sh` e Docker padronizam a execução, e os resultados em CSV/JSON são usados para testes, análise e gráficos. A lógica de silver/gold também deve poder rodar localmente sobre um volume pequeno, com arquivos de entrada e saída em disco.

No fluxo AWS, Terraform provisiona os recursos permitidos no Learner Lab em `us-east-1`. Os dados em escala são enviados sem alteração à camada `raw/`; Glue valida e tipa os registros, grava os válidos em Parquet na `silver/` e os rejeitados com motivo em `quarentena/`. A partir da silver, o job produz ao menos duas tabelas de negócio na `gold/`, incluindo receita por categoria. O Crawler registra o esquema no Glue Data Catalog e Athena consulta as tabelas gold.

As credenciais temporárias são fornecidas pela sessão do Learner Lab e não são armazenadas no repositório. Não criar roles nem policies IAM. O bucket deve ser privado e removido junto com seus objetos no `terraform destroy`, usando alternativa compatível com as restrições do laboratório e documentando a escolha.

## Riscos

- **Sessão e permissões do Learner Lab:** credenciais expiram, serviços podem estar indisponíveis e SCPs podem bloquear ações; confirmar *AWS Details*, região e limites antes de aplicar Terraform.
- **Tempo do Glue e crawler:** execuções e iterações podem consumir a sessão; testar primeiro com volume pequeno e destruir a infraestrutura ao fim de cada sessão.
- **Compatibilidade de ambiente:** dependências pinadas foram definidas para Python 3.10; executar e validar no Docker indicado, não confiar apenas no ambiente local Python 3.12.
- **Qualidade e volume:** nulos, duplicatas, tipos inválidos, tipos de evento fora do domínio e preços inválidos precisam ser rejeitados com motivo; regras devem estar em `aws-lab/REGRAS_SILVER.md`.
- **Parquet, partições e Athena:** esquemas e organização física afetam leitura, custo e desempenho; registrar volumes escaneados e tempos medidos para duas organizações comparáveis da mesma tabela.
- **Segredos e evidências:** nunca versionar chaves, tokens ou credenciais; mascarar número da conta e dados sensíveis nos prints e mostrar data/hora e região.
- **Escopo e prazo:** priorizar funcionamento local, contrato das interfaces e testes antes da AWS; registrar limitações reais sem declarar tarefas incompletas como concluídas.

## Cronograma

1. **Implementação dos estágios locais:** concluir `viz`, `pipeline` e `api`; validar regras e formatos dos onze estágios com as amostras.
2. **Integração:** completar `run.sh`, testar entradas/saídas isoladas e encadeadas e validar o Docker com as versões fixadas.
3. **Análise e visualização:** gerar os dois PNGs, explicar as perguntas e leituras em `docs/visualizacao.md` e completar `docs/analise.md`.
4. **Planejamento e decisões:** manter este documento, o modelo dimensional e `docs/DECISOES.md` coerentes com o que foi implementado; registrar as diferenças em relação ao plano inicial.
5. **AWS em sessão controlada:** confirmar Learner Lab e `us-east-1`; testar infraestrutura e job com volume pequeno; validar silver, quarentena e duas golds; executar job, crawler e Athena; recolher evidências; executar `terraform destroy` antes de encerrar a sessão.
6. **Fechamento:** revisar custos, documentação e evidências; executar testes finais; conferir `git status` e registrar um commit final.

## Revisão ao fim do projeto

**Pendente:** após a implementação e os testes finais, comparar o desenho e o cronograma com o resultado real. Registrar aqui o que mudou e por quê, incluindo limitações do Learner Lab, se houver.