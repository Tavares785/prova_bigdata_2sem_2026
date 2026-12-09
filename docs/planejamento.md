# Planejamento do projeto

## Problema de negócio

A MercadoFacil precisa transformar eventos de navegação e compra, catálogo de
produtos e avaliações em indicadores confiáveis para acompanhar conversão,
receita e percepção dos clientes. A solução deve funcionar tanto na amostra
local quanto em um volume de até cinco milhões de eventos, e permitir consulta
por uma API local.

## Objetivos mensuráveis

- Implementar os 11 estágios com os contratos de entrada, saída, ordenação e
  precisão definidos no enunciado.
- Validar que cada estágio localiza corretamente seus dados e produz um único
  arquivo de saída, exceto a API, que deve responder em até 30 segundos.
- Cobrir regras de transformação, round-trip do catálogo e endpoints HTTP com
  testes automatizados.
- Processar localmente uma amostra de escala reduzida e manter um job Glue que
  valide dados e produza ao menos duas tabelas gold.
- Documentar decisões, riscos, arquitetura, custos e limitações com premissas
  explícitas, sem apresentar medições ou evidências que não foram obtidas.

## Dados e fontes

Os dados são sintéticos e determinísticos, gerados por `gerar_dados.py` com
seed fixa. A amostra fornecida contém 60 eventos, 10 produtos, 15 avaliações e
60 linhas de features. Os arquivos incluem JSONL, JSON, texto e Parquet. O
volume padrão para a etapa de nuvem é de cinco milhões de eventos; os dados de
referência não serão alterados nem regenerados.

## Ferramentas de Big Data

- **PySpark RDD:** operações distribuídas de mapeamento e agregação para
  contagem de palavras e receita por usuário.
- **Spark Structured Streaming:** leitura incremental do arquivo de eventos e
  agregação acumulada por tipo de evento.
- **Spark SQL/DataFrames:** junção de eventos e produtos Parquet para receita
  por categoria.
- **Python e scikit-learn:** preparação determinística, árvore de decisão e
  cálculo de acurácia conforme a divisão prescrita.
- **Terraform, S3, Glue e Athena:** infraestrutura e processamento em camadas
  para a execução no AWS Academy Learner Lab.
- **HTTPServer da biblioteca padrão:** API concorrente e sem dependência de
  serviços externos.

## Arquitetura

O desenho em `docs/img/arquitetura.png` mostra o caminho local da geração e
análise até a API, e o caminho de escala da ingestão S3 até as tabelas gold e
Athena. A fonte editável é `docs/img/arquitetura.svg`.

No fluxo local, `run.sh` valida o estágio e encaminha a execução para os
módulos Python. Spark é iniciado em modo local para os estágios distribuídos;
os demais estágios usam transformações determinísticas sobre os arquivos da
amostra. A API consome artefatos previamente produzidos e não altera arquivos.

No fluxo de nuvem, os dados originais são enviados à camada `raw`; o Glue
valida e tipa os registros para `silver`, separa rejeitados em quarentena e
produz tabelas de negócio em `gold`. O Glue Catalog registra os metadados,
Crawler descobre a camada gold e Athena consulta as tabelas. A infraestrutura
é definida em Terraform e usa a `LabRole` existente, sem criar roles ou
políticas IAM.

## Riscos

- Identificadores de usuário e histórico comportamental podem ser dados
  pessoais quando associados a uma pessoa; limitar acesso e retenção.
- Dados sintéticos não representam necessariamente sazonalidade nem
  distribuição real de clientes.
- O léxico de sentimento é simples e não interpreta negação contextual,
  ironia ou variações linguísticas.
- Credenciais temporárias e arquivos Terraform podem expor acesso se forem
  versionados; manter credenciais fora do repositório e estados ignorados.
- SCPs e serviços bloqueados no Learner Lab podem impedir ações de nuvem;
  documentar os limites observados e não afirmar sucesso sem evidência.

## Cronograma

1. Levantar contratos e desenhar a arquitetura antes da implementação.
2. Implementar a interface de execução e os estágios locais.
3. Adicionar testes para regras, integrações e API.
4. Executar a suíte na imagem Docker e corrigir divergências.
5. Implementar e testar localmente o job de camadas e a infraestrutura
   Terraform.
6. Completar análise, custos e evidências somente após medições reais.
7. Revisar a documentação e registrar com precisão o uso de assistentes.

## Revisão do planejamento

A implementação local foi exercitada na amostra e a infraestrutura Terraform
foi aplicada no Learner Lab. O ETL Glue e o Crawler foram executados com 100 mil
eventos, e a comparação Athena foi concluída nas duas organizações físicas;
medições e limites estão em `aws-lab/nuvem.md` e `docs/analise.md`. A execução
local e o ETL Glue do dataset padrão de cinco milhões foram concluídos, assim
como o Crawler e a comparação Athena. O workspace `fresh-lab-20261209` está
ativo temporariamente para as capturas; depois, precisa ser destruído. O estado
Terraform da sessão AWS anterior permanece separado no workspace `default`, sem
acesso à conta antiga para verificar recursos daquela sessão.
