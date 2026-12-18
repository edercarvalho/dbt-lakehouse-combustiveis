"""Landing (CSV) -> bronze (Parquet particionado no padrão Hive).

Regras da camada bronze:
- valores preservados como texto (sem conversão de tipo): a interpretação fica no dbt;
- nomes de coluna normalizados para snake_case;
- colunas técnicas de linhagem (_source_url, _source_file, _ingested_at);
- schema validado contra o contrato esperado: mudança na origem quebra aqui, não lá na frente.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import duckdb

from .catalog import SourceFile

EXPECTED_COLUMNS = [
    "regiao_sigla",
    "estado_sigla",
    "municipio",
    "revenda",
    "cnpj_da_revenda",
    "nome_da_rua",
    "numero_rua",
    "complemento",
    "bairro",
    "cep",
    "produto",
    "data_da_coleta",
    "valor_de_venda",
    "valor_de_compra",
    "unidade_de_medida",
    "bandeira",
]

TABLE = "precos_revenda"


class SchemaDriftError(ValueError):
    pass


def snake_case(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", ascii_name.strip().lower()).strip("_")


def _detect_encoding(path: Path) -> str:
    try:
        path.read_bytes()[:200_000].decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "latin-1"


def _sql_str(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def bronze_path(lake_root: Path, sf: SourceFile) -> Path:
    return (
        lake_root
        / "bronze"
        / "anp"
        / TABLE
        / f"dataset={sf.dataset}"
        / f"ano={sf.year}"
        / f"mes={sf.month:02d}"
        / "part-0.parquet"
    )


def read_header(csv_path: Path, encoding: str) -> list[str]:
    with csv_path.open(encoding=encoding, newline="") as fh:
        first = fh.readline()
    return [c.strip() for c in first.lstrip("﻿").rstrip("\r\n").split(";")]


def to_bronze(csv_path: Path, sf: SourceFile, lake_root: Path) -> int:
    """Converte um CSV da landing em Parquet. Reprocessar sobrescreve só a partição do arquivo."""
    encoding = _detect_encoding(csv_path)
    normalized = [snake_case(c) for c in read_header(csv_path, encoding)]
    if normalized != EXPECTED_COLUMNS:
        raise SchemaDriftError(
            f"{csv_path.name}: colunas {normalized} diferem do contrato {EXPECTED_COLUMNS}"
        )

    # Dialeto declarado, sem auto-detecção: o formato da origem é contrato, não palpite.
    columns = "{" + ", ".join(f"{_sql_str(c)}: 'VARCHAR'" for c in EXPECTED_COLUMNS) + "}"
    reader = (
        f"read_csv({_sql_str(csv_path.as_posix())}, auto_detect=false, delim=';', quote='\"', "
        f"escape='\"', header=false, skip=1, columns={columns}, encoding={_sql_str(encoding)})"
    )
    con = duckdb.connect()
    select_cols = ", ".join(EXPECTED_COLUMNS)
    target = bronze_path(lake_root, sf)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    con.execute(f"""
        COPY (
            SELECT {select_cols},
                   {_sql_str(sf.url)} AS _source_url,
                   {_sql_str(csv_path.name)} AS _source_file,
                   now()::TIMESTAMPTZ AS _ingested_at
            FROM {reader}
        ) TO {_sql_str(tmp.as_posix())} (FORMAT parquet, COMPRESSION zstd)
    """)
    tmp.replace(target)
    return con.execute(f"SELECT count(*) FROM read_parquet({_sql_str(target.as_posix())})").fetchone()[0]
