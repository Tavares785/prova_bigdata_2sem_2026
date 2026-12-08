"""Utilitarios de entrada e saida compartilhados pelos estagios.

Regras do README (secao 3) implementadas aqui:
  * CSV em UTF-8, separador ``,``, cabecalho, quebra de linha ``\\n``, sem indice.
  * Valores monetarios e percentuais com exatamente 2 casas decimais.
  * JSON em UTF-8 com chaves ordenadas.
  * ``--output`` e um unico arquivo, gravado de forma atomica.
"""
from __future__ import annotations

import csv
import io
import json
import math
import os
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Iterable, Sequence, Union


class ErroMercadoFacil(Exception):
    """Base dos erros esperados (a CLI os converte em codigo de saida)."""


class ErroUso(ErroMercadoFacil):
    """Uso incorreto da interface (codigo de saida 2)."""


class EntradaInexistente(ErroMercadoFacil):
    """Entrada ausente (codigo de saida 3)."""


class EstagioNaoImplementado(ErroMercadoFacil):
    """O estagio pedido ainda nao tem implementacao (codigo de saida 1)."""


Numero = Union[int, float, str, Decimal]


def resolver_entrada(caminho: Union[str, os.PathLike], nome: str | None = None) -> Path:
    """Resolve ``--input`` aceitando o arquivo ou o diretorio que o contem.

    * Arquivo existente: devolve o proprio arquivo.
    * Diretorio e ``nome`` informado: devolve ``diretorio/nome`` se existir.
    * Diretorio sem ``nome``: devolve o diretorio.
    * Qualquer outro caso: ``EntradaInexistente``.
    """
    base = Path(caminho).expanduser()
    if base.is_file():
        return base.resolve()
    if base.is_dir():
        if nome is None:
            return base.resolve()
        candidato = base / nome
        if candidato.is_file():
            return candidato.resolve()
        raise EntradaInexistente(f"arquivo '{nome}' nao encontrado em '{base}'")
    raise EntradaInexistente(f"entrada inexistente: '{base}'")


def ler_linhas(caminho: Union[str, os.PathLike]) -> list[str]:
    """Le um texto UTF-8 e devolve as linhas sem terminador.

    Aceita ``\\n`` e ``\\r\\n``: os arquivos de texto da amostra podem estar com
    CRLF em um clone feito no Windows e com LF no gabarito.
    """
    texto = Path(caminho).read_bytes().decode("utf-8")
    return texto.splitlines()


def dois_decimais(valor: Numero) -> str:
    """Formata com exatamente 2 casas decimais, como ``f"{x:.2f}"``.

    * ``float``: usa o proprio ``f"{valor:.2f}"`` (formula literal do README).
    * ``Decimal``, ``int`` e ``str``: usam ``Decimal`` com o arredondamento padrao
      do contexto (meio para par). Somas de precos com 2 casas nao precisam arredondar.
    * ``NaN`` e infinitos levantam ``ValueError``; ``bool`` levanta ``TypeError``.
    """
    if isinstance(valor, bool):
        raise TypeError("bool nao e um valor numerico valido")
    if isinstance(valor, float):
        if not math.isfinite(valor):
            raise ValueError(f"valor nao finito: {valor!r}")
        return f"{valor:.2f}"
    if isinstance(valor, (int, str)):
        try:
            decimal = Decimal(valor)
        except InvalidOperation as exc:
            raise ValueError(f"valor numerico invalido: {valor!r}") from exc
    elif isinstance(valor, Decimal):
        decimal = valor
    else:
        raise TypeError(f"tipo nao suportado: {type(valor).__name__}")
    if not decimal.is_finite():
        raise ValueError(f"valor nao finito: {valor!r}")
    return format(decimal, ".2f")


def _gravar_atomico(caminho: Path, conteudo: bytes) -> Path:
    """Grava ``conteudo`` em ``caminho`` por arquivo temporario e ``os.replace``."""
    destino = Path(caminho)
    if destino.is_dir():
        raise ErroUso(f"a saida deve ser um arquivo, mas '{destino}' e um diretorio")
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino.with_name(f"{destino.name}.tmp-{os.getpid()}")
    try:
        with open(temporario, "wb") as fh:
            fh.write(conteudo)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temporario, destino)
    except BaseException:
        # remove apenas o temporario criado por esta chamada
        try:
            temporario.unlink()
        except FileNotFoundError:
            pass
        raise
    return destino


def escrever_csv(
    caminho: Union[str, os.PathLike],
    cabecalho: Sequence[str],
    linhas: Iterable[Sequence[Any]],
) -> Path:
    """Grava um CSV UTF-8 (sem BOM), separador ``,``, ``\\n``, sem coluna de indice."""
    buffer = io.StringIO(newline="")
    escritor = csv.writer(buffer, delimiter=",", lineterminator="\n")
    escritor.writerow(list(cabecalho))
    for linha in linhas:
        escritor.writerow(["" if v is None else v for v in linha])
    return _gravar_atomico(Path(caminho), buffer.getvalue().encode("utf-8"))


def escrever_json(caminho: Union[str, os.PathLike], objeto: Any) -> Path:
    """Grava JSON UTF-8 com chaves ordenadas (recursivamente) e ``\\n`` final."""
    texto = json.dumps(objeto, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
    return _gravar_atomico(Path(caminho), texto.encode("utf-8"))
