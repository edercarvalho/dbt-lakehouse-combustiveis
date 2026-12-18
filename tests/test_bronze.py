import duckdb
import pytest

from anp_ingest.bronze import EXPECTED_COLUMNS, SchemaDriftError, bronze_path, snake_case, to_bronze
from anp_ingest.catalog import SourceFile

HEADER = (
    "Regiao - Sigla;Estado - Sigla;Municipio;Revenda;CNPJ da Revenda;Nome da Rua;Numero Rua;"
    "Complemento;Bairro;Cep;Produto;Data da Coleta;Valor de Venda;Valor de Compra;"
    "Unidade de Medida;Bandeira"
)
ROW = "SE;SP;SAO PAULO;POSTO EXEMPLO LTDA; 00.000.000/0001-91;RUA A;10;;CENTRO;01000-000;GASOLINA;02/06/2025;6,02;;R$ / litro;BRANCA"
SF = SourceFile("gasolina-etanol", 2025, 6, "https://example.org/06.csv")


def write_csv(path, header, rows, encoding="utf-8-sig"):
    # bytes exatos (write_text no Windows trocaria \n por \r\n e geraria \r\r\n)
    path.write_bytes(("\r\n".join([header, *rows]) + "\r\n").encode(encoding))
    return path


def test_snake_case_handles_accents_and_symbols():
    assert snake_case("Região - Sigla") == "regiao_sigla"
    assert snake_case("CNPJ da Revenda") == "cnpj_da_revenda"


@pytest.mark.parametrize("encoding", ["utf-8-sig", "latin-1"])
def test_to_bronze_writes_partition_with_lineage(tmp_path, encoding):
    csv = write_csv(tmp_path / "2025-06.csv", HEADER, [ROW, ROW.replace("6,02", "6,10")], encoding)
    rows = to_bronze(csv, SF, tmp_path / "lake")
    assert rows == 2

    out = bronze_path(tmp_path / "lake", SF)
    assert out.as_posix().endswith("dataset=gasolina-etanol/ano=2025/mes=06/part-0.parquet")
    con = duckdb.connect()
    cols = [r[0] for r in con.sql(f"DESCRIBE SELECT * FROM read_parquet('{out.as_posix()}', hive_partitioning=false)").fetchall()]
    assert cols == EXPECTED_COLUMNS + ["_source_url", "_source_file", "_ingested_at"]
    # bronze não converte tipos: valores chegam como texto, iguais à origem
    assert con.execute(f"SELECT valor_de_venda, cnpj_da_revenda FROM read_parquet('{out.as_posix()}', hive_partitioning=false) LIMIT 1").fetchone() == (
        "6,02",
        " 00.000.000/0001-91",
    )


def test_reprocessing_overwrites_only_its_partition(tmp_path):
    csv = write_csv(tmp_path / "a.csv", HEADER, [ROW])
    to_bronze(csv, SF, tmp_path / "lake")
    assert to_bronze(csv, SF, tmp_path / "lake") == 1


def test_schema_drift_is_rejected(tmp_path):
    csv = write_csv(tmp_path / "x.csv", HEADER.replace("Bandeira", "Distribuidora"), [ROW])
    with pytest.raises(SchemaDriftError):
        to_bronze(csv, SF, tmp_path / "lake")
