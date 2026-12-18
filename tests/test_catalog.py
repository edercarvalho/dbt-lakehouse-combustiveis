import pytest

from anp_ingest.catalog import CatalogError, filter_catalog, missing_periods, parse_catalog

BASE = "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/shpc/dsan"

# Nomes reais publicados pela ANP (inclusive o erro de digitação "cados").
REAL_NAMES = [
    "2025/precos-gasolina-etanol-12.csv",
    "2025/precos-diesel-gnv-12.csv",
    "2026/01-dados-abertos-precos-gasolina-etanol.csv",
    "2026/02-cados-abertos-preco-gasolina-etanol.csv",
    "2026/03-dados-abertos-precos-gasolina-etanol.csv",
    "2026/06-dados-abertos-precos-2026-06-gasolina-etanol.csv",
    "2026/10-gasolina-etanol.csv",
    "2026/10-glp.csv",
]


def html(names):
    links = "".join(f'<a href="{BASE}/{n}">x</a>' for n in names)
    return f"<html><body>{links}<a href='/outra-coisa.pdf'>pdf</a></body></html>"


def test_parses_all_real_name_variants():
    got = {(f.dataset, f.period) for f in parse_catalog(html(REAL_NAMES))}
    assert got == {
        ("gasolina-etanol", "2025-12"),
        ("diesel-gnv", "2025-12"),
        ("gasolina-etanol", "2026-01"),
        ("gasolina-etanol", "2026-02"),
        ("gasolina-etanol", "2026-03"),
        ("gasolina-etanol", "2026-06"),
        ("gasolina-etanol", "2026-10"),
        ("glp", "2026-10"),
    }


def test_duplicate_period_fails_loudly():
    names = ["2026/01-gasolina-etanol.csv", "2026/01-dados-abertos-precos-gasolina-etanol.csv"]
    with pytest.raises(CatalogError, match="duplicado"):
        parse_catalog(html(names))


def test_year_in_name_must_match_folder():
    with pytest.raises(CatalogError, match="diverge"):
        parse_catalog(html(["2026/06-dados-abertos-precos-2025-06-gasolina-etanol.csv"]))


def test_unrecognized_names_are_skipped():
    assert parse_catalog(html(["2026/relatorio-anual.csv"])) == []


def test_filter_and_gaps():
    files = parse_catalog(html(REAL_NAMES))
    ge = filter_catalog(files, {"gasolina-etanol"}, since="2026-01")
    assert [f.period for f in ge] == ["2026-01", "2026-02", "2026-03", "2026-06", "2026-10"]
    assert missing_periods(ge, "gasolina-etanol") == ["2026-04", "2026-05", "2026-07", "2026-08", "2026-09"]
