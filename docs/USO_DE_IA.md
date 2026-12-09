# Uso da IA como copiloto no desenvolvimento

Durante o desenvolvimento do projeto, utilizei a **Claude como ferramenta de apoio e copiloto de programação**. A ferramenta auxiliou na interpretação do enunciado, análise da estrutura do repositório, planejamento das etapas, sugestões de implementação, revisão de código, criação de testes e elaboração da documentação.

O desenvolvimento foi conduzido de forma colaborativa: utilizei as sugestões da IA como apoio, revisei as implementações, acompanhei os resultados dos testes e tomei as decisões necessárias ao longo do projeto.

| Etapa | Apoio da Claude | Minha participação |
|---|---|---|
| Planejamento | Auxiliou na leitura do enunciado, análise dos arquivos e organização do desenvolvimento em 6 fases. | Analisei o planejamento, solicitei explicações e defini como cada etapa seria conduzida. |
| Configuração do ambiente | Ajudou na criação do Dockerfile, `run.sh` e CLI. | Autorizei as instalações necessárias, acompanhei a configuração e validei o ambiente. |
| Implementação dos estágios (11) | Sugeriu e auxiliou na implementação das funcionalidades e dos testes com pytest e hypothesis. | Revisei o código, acompanhei os testes e verifiquei os resultados. |
| Integração com AWS | Auxiliou na elaboração do Terraform, job PySpark e scripts de execução, além da análise dos resultados. | Configurei o acesso ao AWS Learner Lab, acompanhei as execuções e realizei a validação final com as evidências. |
| Documentação | Auxiliou na elaboração dos documentos e na organização dos resultados obtidos durante os testes. | Revisei as informações, conferi os resultados e ajustei o conteúdo. |
| Git e versionamento | Sugeriu os momentos adequados para realizar commits e possíveis mensagens. | Realizei pessoalmente todos os commits e acompanhei o versionamento do projeto. |

## Problemas identificados durante o desenvolvimento

Durante o processo, algumas sugestões e implementações precisaram de ajustes. A revisão e os testes foram importantes para identificar e corrigir esses problemas.

1. **Deduplicação de produtos:** durante a revisão, identifiquei que o critério inicial de desempate poderia selecionar um registro incorreto. A lógica foi ajustada para respeitar a ordem de chegada, com um teste específico para validar o comportamento.

2. **Problemas na edição de arquivos:** ocorreram dois casos em que caracteres de quebra de linha foram interpretados incorretamente em arquivos Python e Dockerfile. Os problemas foram identificados durante o build e os testes e posteriormente corrigidos.

3. **Desempenho do Spark:** foram observados atrasos e mensagens de erro relacionadas à resolução de hostname no container sem acesso à rede. A análise dos logs ajudou a identificar a causa e aplicar uma correção específica.

4. **Falha na primeira execução do Glue:** a execução na AWS apresentou um erro relacionado à inferência de schema do Parquet quando a pasta de quarentena estava vazia. A situação não havia sido contemplada nos primeiros testes locais. Foi corrigida e recebeu um teste de regressão.

5. **Processamento de grandes volumes:** durante a análise de escalabilidade, percebi que a estratégia inicial de processamento poderia gerar uma quantidade excessiva de arquivos e consumir muita memória. A implementação foi ajustada para trabalhar com leitura em fluxo e limitar a quantidade de microlotes.

## Validação dos resultados

Para evitar depender exclusivamente das respostas geradas pela IA, foram realizadas verificações independentes durante o desenvolvimento:

- Os testes próprios utilizaram implementações independentes em Python para recalcular as regras e comparar os resultados com a saída do `run.sh`.
- As validações foram realizadas dentro do container construído pelo Dockerfile, utilizando `--network none`, reproduzindo o ambiente previsto para a correção.
- A amostra gerada pelo comando `gerar_dados.py --seed 42` foi comparada byte a byte com os dados fornecidos, apresentando o mesmo conteúdo.
- Na AWS, foi realizado inicialmente um teste com 50 mil eventos para verificar os resultados antes da execução em maior escala.
- A receita calculada na camada Gold foi conferida com os resultados do estágio SQL.

## Limitações e cuidados no uso da IA

A Claude foi utilizada como ferramenta de apoio, mas suas sugestões não foram consideradas automaticamente corretas.

As decisões técnicas documentadas em `DECISOES.md` foram elaboradas com auxílio da ferramenta, utilizando medições obtidas durante os testes. Por isso, considero importante compreender os motivos de cada escolha e conseguir explicar as decisões tomadas.

Os preços dos serviços AWS foram consultados nas páginas oficiais, conforme a data registrada em `aws-lab/nuvem.md`. Não foram considerados valores reais de cobrança do Learner Lab, pois não havia acesso aos custos efetivos da conta.

## Reflexão pessoal

O uso da Claude como copiloto ajudou principalmente na organização do desenvolvimento, na identificação de erros e na compreensão de ferramentas que exigem conhecimentos de programação, processamento de dados e infraestrutura em nuvem.

Durante o trabalho, percebi que utilizar IA não significa que todas as respostas estejam corretas. Algumas implementações apresentaram problemas que só foram identificados por meio da leitura dos códigos, análise dos logs e execução dos testes.

Um dos pontos que exigiu mais atenção foi a validação dos resultados, principalmente na integração com AWS e no processamento de dados em escala.

Como aprendizado, considero que preciso continuar desenvolvendo minha capacidade de interpretar códigos, investigar erros e compreender as decisões técnicas, sem depender exclusivamente das sugestões de uma ferramenta de IA.

Em um próximo projeto, procuraria planejar melhor os testes desde o início, principalmente para situações de dados vazios, grandes volumes e falhas de infraestrutura.

# uso da IA para escrever os readme 

usei tambem a ia para deixar meus textos mais formal e mais explicativo pois estava com dificuldade para poder deixar mais formatado 