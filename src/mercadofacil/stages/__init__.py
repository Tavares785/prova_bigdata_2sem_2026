"""Estagios executaveis via ``./run.sh <estagio>``.

Contrato de cada estagio (um modulo ``mercadofacil.stages.<nome>``)::

    def executar(entrada: pathlib.Path, saida: pathlib.Path | None, opcoes: dict) -> None

* ``entrada``: arquivo ou diretorio ja validado como existente pela CLI.
* ``saida``: caminho do ARQUIVO de saida (``None`` no estagio ``api``).
* ``opcoes``: opcoes especificas (``{"porta": int}`` no estagio ``api``).

A CLI localiza o modulo pelo nome. Estagio sem modulo falha com
``EstagioNaoImplementado``: nao existe implementacao de mentira.
"""
