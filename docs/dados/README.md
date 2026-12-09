# Números da documentação (Parte C)

Esta pasta guarda as saídas reais usadas como fonte dos números de
`docs/*.md`. Nada aqui é editado à mão: tudo é gerado pelos scripts de
`docs/scripts/`.

| Arquivo | Gerado por | Conteúdo |
|---|---|---|
| `amostra/*.csv`, `amostra/*.json` | `rodar_estagios.sh` | saídas dos 10 estágios com arquivo de saída (`./run.sh`) sobre `data/amostra/` |
| `escala/*.csv`, `escala/*.json` | `rodar_estagios.sh` | saídas de `wordcount`, `nosql`, `sql`, `rdd`, `ml`, `dw` e `viz` sobre a escala (5 milhões de eventos). O `sentiment.csv` da escala (1,25 milhão de linhas) fica em `aws-lab/data/saidas_escala/`, fora do versionamento; seus números estão em `numeros.json` |
| `*/tempos.csv` | `rodar_estagios.sh` | tempo de parede de cada `./run.sh` (inclui a partida da JVM) |
| `escala/tempos_escala.csv` | `gerar_tudo.sh` | tempo de geração da escala e do job ETL local |
| `numeros.json` | `calcular_numeros.py` | tamanhos, linhas, perfil dos eventos, conta do HDFS, métricas do modelo e da linha de base, sentimento × rating, casos do léxico, gold do job ETL local |
| `*/modelo_dimensional_*` | `testar_modelo_dimensional.py` | resultado e validação da consulta de `docs/modelo-dimensional.sql` |
| `api_exemplos.txt` | `exemplos_api.sh` | requisições e respostas reais da API |

## Como reproduzir

```bash
pip install -r requirements.txt matplotlib==3.8.4 duckdb   # + graphviz (dot) para o diagrama
bash docs/scripts/gerar_tudo.sh                  # amostra + escala de 5 milhões
ESCALA=200000 bash docs/scripts/gerar_tudo.sh    # escala menor, se faltar memória
```

## Ambiente em que os números atuais foram gerados

Linux x86_64, 2 vCPU, 7 GB de RAM, Python 3.10, OpenJDK 17, `pyspark==3.5.1`
e as demais versões de `requirements.txt`, mais `matplotlib==3.8.4`, `duckdb`
e Graphviz 2.43. Os testes `tests/` (57) e `aws-lab/tests/` (20) passam nesse
ambiente. A amostra gerada nele com `--seed 42` é idêntica, byte a byte, a
`data/amostra/`.

Os **tempos** dependem da máquina; os **valores** (contagens, receitas,
métricas) são determinísticos e se repetem em qualquer máquina.

O estágio `stream` não foi rodado na escala: ele fatia a entrada em
micro-arquivos de 20 linhas e consome um por gatilho (`maxFilesPerTrigger=1`),
o que daria 250.000 micro-lotes para 5 milhões de eventos. A contagem por
`event_type` na escala vem do Parquet (`calcular_numeros.py`) e do funil da
gold (soma das 5 categorias), e as duas fontes batem: 3.002.011 `view`,
1.497.651 `add_to_cart` e 500.338 `purchase`. O `pipeline` também ficou de fora,
porque roda o `stream` internamente.
