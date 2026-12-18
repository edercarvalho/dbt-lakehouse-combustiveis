"""Gera a amostra de bronze usada no CI (tests/fixtures/lake) a partir da bronze completa.

A amostra é pequena (~200 KB), mas cobre os casos que os modelos tratam:
- jul/2023: troca de rótulo VIBRA ENERGIA -> VIBRA;
- mai/2024: troca de rótulo ALESAT -> ALE;
- jun/2024: conflito de preço do posto de Taubaté;
- out-nov/2026: meses mais recentes (exercita a janela do incremental).

    uv run python scripts/make_fixture.py
"""

from __future__ import annotations

import shutil
from pathlib import Path

import duckdb

SOURCE = Path("data/lake/bronze/anp/precos_revenda")
TARGET = Path("tests/fixtures/lake/bronze/anp/precos_revenda")
MONTHS = [(2023, 7), (2024, 5), (2024, 6), (2026, 10), (2026, 11)]
UFS = ("AC", "AP", "RR", "DF")
EXTRA_MUNICIPIOS = ("TAUBATE",)


def main() -> None:
    if TARGET.exists():
        shutil.rmtree(TARGET)
    con = duckdb.connect()
    for part in sorted(SOURCE.glob("dataset=*/ano=*/mes=*/part-0.parquet")):
        year = int(part.parent.parent.name.split("=")[1])
        month = int(part.parent.name.split("=")[1])
        if (year, month) not in MONTHS:
            continue
        out = TARGET / part.relative_to(SOURCE)
        out.parent.mkdir(parents=True, exist_ok=True)
        con.execute(f"""
            COPY (
                SELECT * FROM read_parquet('{part.as_posix()}', hive_partitioning = false)
                WHERE estado_sigla IN {UFS}
                   OR municipio IN {EXTRA_MUNICIPIOS}
                   OR cnpj_da_revenda IS NULL   -- mantém linhas vazias da origem, se houver
            ) TO '{out.as_posix()}' (FORMAT parquet, COMPRESSION zstd)
        """)
        rows = con.execute(
            f"SELECT count(*) FROM read_parquet('{out.as_posix()}', hive_partitioning = false)"
        ).fetchone()[0]
        print(f"{out}: {rows} linhas")


if __name__ == "__main__":
    main()
