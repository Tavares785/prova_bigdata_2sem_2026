# Relatório de uso de assistentes de IA

Este relatório registra o uso efetivo de IA no desenvolvimento, sem atribuir
ao aluno alterações que foram geradas pelo assistente. O aluno deve revisar,
compreender, validar e assumir responsabilidade pelo conteúdo antes de
qualquer entrega acadêmica.

## Assistência utilizada

- **Ferramenta:** GitHub Copilot CLI.
- **Uso:** interpretação do enunciado, estruturação do projeto, geração e
  revisão de módulos Python, testes automatizados, configuração de Docker e
  Terraform, documentos técnicos e scripts de execução.
- **Validação realizada:** nove testes passaram na imagem Docker; a imagem foi
  reconstruída; `terraform fmt -check`, `validate` e `plan` passaram; o Glue
  processou cinco milhões de eventos no Learner Lab, o Crawler concluiu e as
  duas consultas Athena retornaram resultados equivalentes. O `terraform
  destroy` foi executado após a primeira rodada; o workspace foi recriado e está
  temporariamente ativo para as capturas. A destruição final ainda está
  pendente, e o estado da conta AWS anterior não pôde ser verificado.
- **Credenciais:** credenciais temporárias foram enviadas na conversa e o
  usuário informou que as invalidou. Os valores não foram copiados para os
  arquivos do projeto nem incluídos neste registro.

## Exemplos do tipo de interação

1. Solicitação para analisar o enunciado e implementar os componentes da
   prova, incluindo estágios locais, AWS e documentação.
2. Esclarecimento sobre a política de uso de IA e localização das instruções
   nos arquivos do repositório.
3. Orientação de segurança para não reutilizar as credenciais temporárias
   expostas e configuração de um perfil local sem incluir segredos no repo.
4. Pedido para construir e validar o projeto completo; o assistente criou
   arquivos de código, testes e documentação e executou verificações.

Um resumo das interações, sem segredos, fica em `docs/ia/registro.md`. Os
resultados da AWS estão em `aws-lab/nuvem.md`; ainda é necessário registrar
prints com timestamp e valores sensíveis mascarados.
