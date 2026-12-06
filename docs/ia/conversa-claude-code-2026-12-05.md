1. Entendimento do enunciado e planejamento
👤 Aluno — 05/12/2026, 14:35 UTC
Quero organizar a execução da prova de Big Data da MercadoFacil. Antes de iniciar, analise o enunciado e os arquivos disponíveis e apresente um plano detalhado, com as etapas necessárias, os critérios de validação e os pontos que exigem atenção.
🤖 Claude — 05/12/2026, 14:36 UTC
Analisei o enunciado, o gerador de dados, as dependências, o modelo de decisões técnicas e a estrutura de entrega. A proposta foi dividir o trabalho em etapas: preparação do ambiente, implementação dos onze estágios, testes locais, infraestrutura e processamento na AWS, documentação e organização das evidências. Também destaquei os requisitos de execução offline, os formatos de saída, a necessidade de respeitar as regras de cada estágio e as restrições do AWS Academy Learner Lab.
2. Organização do trabalho e ambiente
👤 Aluno — 05/12/2026, 14:44 UTC
Confirmei que o ambiente Docker estava disponível e autorizei a instalação das ferramentas necessárias. Também defini que os commits permaneceriam sob minha responsabilidade: a IA deveria indicar os pontos adequados e sugerir mensagens, mas eu faria a revisão e os commits.
🤖 Claude — 05/12/2026, 14:44 UTC
A orientação foi aceita. O fluxo de trabalho ficou definido para que os pontos de commit fossem sinalizados, sem realizar commits automaticamente. Foram preparadas as ferramentas de desenvolvimento e as configurações locais. As credenciais temporárias da AWS foram tratadas fora do repositório e foram removidas do registro exportado por segurança.
🤖 Claude — 05/12/2026, 14:51–15:00 UTC
A estrutura inicial do projeto foi organizada, incluindo o ambiente Docker, o ponto de entrada run.sh
3. Implementação dos estágios e validação local
🤖 Claude — 05/12/2026, 14:52–15:22 UTC
Foram estruturados os onze estágios exigidos: wordcount, stream, nosql, rdd, sql, ml, nlp, dw, viz, pipeline e api

Durante a validação, foram identificados e corrigidos problemas de construção do container, escape de caracteres e execução dos testes. A amostra de dados foi regenerada no ambiente compatível e comparada com a amostra fornecida, confirmando a correspondência dos arquivos. Em seguida, o processamento local do ETL foi testado com dados de validação, incluindo registros inválidos para exercitar a quarentena.
🤖 Claude — 05/12/2026, 15:21–15:23 UTC
Os testes dos estágios e da API foram executados e os problemas encontrados foram ajustados. Os testes específicos do ETL também foram executados após as correções. A validação foi conduzida para verificar tanto os casos normais quanto situações de dados inconsistentes.
4. Infraestrutura e processamento na AWS
🤖 Claude — 05/12/2026, 15:26–15:36 UTC
A infraestrutura foi provisionada no ambiente Learner Lab, utilizando uma alternativa compatível com a restrição aplicada ao recurso de bucket S3. Foram preparados os componentes de catálogo, job do Glue e crawler, além dos scripts de envio de dados e consulta ao Athena. O processamento foi organizado nas camadas raw, silver e gold, com regras de validação e direcionamento de registros rejeitados para quarentena.

Após a configuração, os dados foram enviados ao S3 e o job foi executado. Também foram preparadas consultas para validar as tabelas e os resultados de negócio na camada gold.
🤖 Claude — 05/12/2026, 15:44–15:53 UTC
Enquanto o conjunto de dados em escala era preparado, foram desenvolvidos os gráficos e avançada a documentação técnica. O conjunto de dados de escala foi gerado e enviado ao S3. O job do Glue foi iniciado para processar os dados e produzir as tabelas analíticas. Também foram consultadas fontes oficiais de preços da AWS para fundamentar a estimativa teórica de custos solicitada no enunciado.
5. Evidências da execução
👤 Aluno — 05/12/2026, 15:55 UTC
Preciso organizar as seis evidências solicitadas pela prova. Ajude a identificar o que deve aparecer em cada captura e como obter os registros necessários.
🤖 Claude — 05/12/2026, 15:56–16:08 UTC
Foi verificado o estado da infraestrutura e acompanhado o processamento em escala. O job do Glue concluiu com estado SUCCEEDED
👤 Aluno — 05/12/2026, 16:19 UTC
Solicitei que os comandos necessários para as capturas fossem separados e destacados, para facilitar a execução e a organização das evidências.
🤖 Claude — 05/12/2026, 16:22 UTC
Os comandos foram organizados individualmente, com indicação do terminal e da pasta de trabalho. Também foi explicado que as capturas deveriam mostrar data e hora, além de ocultar informações sensíveis. As evidências de execução foram separadas por assunto para facilitar a conferência.
👤 Aluno — 05/12/2026, 16:23 UTC
Solicitei a execução dos comandos de verificação e o retorno das saídas correspondentes, deixando de fora o comando de destruição da infraestrutura.
🤖 Claude — 05/12/2026, 16:23–16:58 UTC
Foram executadas verificações relacionadas à identidade da sessão, ao estado do Terraform, aos objetos armazenados no S3, ao resultado do Glue e às consultas do Athena. As saídas retornadas foram organizadas para apoiar a conferência das evidências. O comando de destruição não foi executado nessa etapa, conforme solicitado.
6. Gráficos, análise e documentação
🤖 Claude — 05/12/2026, 18:02–18:07 UTC
Com as medições em escala disponíveis, foram gerados os gráficos de análise. Durante a revisão visual, foram encontrados problemas de espaçamento e sobreposição entre títulos, subtítulos e rótulos. O layout foi ajustado e os gráficos foram gerados novamente para melhorar a legibilidade.
🤖 Claude — 05/12/2026, 18:16–18:26 UTC
Foram consolidados os resultados da análise de dados e elaboradas as seções de documentação relacionadas à análise, visualização, custos e organização física dos dados. A estimativa de custo considerou os componentes do pipeline e os preços consultados. Também foram registradas as medições de consulta para comparar formatos e estratégias de organização dos dados.
🤖 Claude — 05/12/2026, 18:26–18:28 UTC
Foi revisado o planejamento para registrar diferenças entre a arquitetura inicialmente prevista e a solução implementada. Ao final dessa etapa, a documentação principal do projeto estava organizada, restando conferir os itens de entrega e as evidências pendentes.
7. Exportação e proteção do histórico
👤 Aluno — 05/12/2026, 18:31 UTC
Solicitei a exportação do histórico para a pasta docs/ia/
🤖 Claude — 05/12/2026, 18:31–18:33 UTC
O registro foi localizado e revisado para remover credenciais e demais informações sensíveis. Foi realizada uma verificação adicional para procurar possíveis ocorrências residuais. O histórico exportado foi conferido para garantir que esses dados não fossem incluídos.