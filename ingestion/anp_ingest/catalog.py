"""Descobre os arquivos mensais publicados pela ANP lendo a página da série histórica.

A ANP não mantém um padrão de nomes estável. Exemplos reais da mesma série:

    2025/precos-gasolina-etanol-06.csv
    2026/01-dados-abertos-precos-gasolina-etanol.csv
    2026/02-cados-abertos-preco-gasolina-etanol.csv      (erro de digitação na origem)
    2026/06-dados-abertos-precos-2026-06-gasolina-etanol.csv
    2026/10-gasolina-etanol.csv

Por isso o catálogo é montado a partir dos links da página, e não de uma URL fixa.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from urllib.parse import urljoin

log = logging.getLogger(__name__)

PAGE_URL = (
    "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/"
    "serie-historica-de-precos-de-combustiveis"
)

DATASETS = ("gasolina-etanol", "diesel-gnv", "glp")

_LINK_RE = re.compile(r'href="(?P<url>[^"]*/shpc/dsan/(?P<year>\d{4})/(?P<file>[^"/]+\.csv))"', re.I)
_MONTH_PREFIX_RE = re.compile(r"^(?P<month>\d{2})-")
_MONTH_SUFFIX_RE = re.compile(r"-(?P<month>\d{2})\.csv$", re.I)
_EMBEDDED_YEAR_RE = re.compile(r"-(?P<year>20\d{2})-")


@dataclass(frozen=True, order=True)
class SourceFile:
    dataset: str
    year: int
    month: int
    url: str

    @property
    def period(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"


class CatalogError(ValueError):
    pass


def _parse_month(file_name: str) -> int | None:
    m = _MONTH_PREFIX_RE.search(file_name) or _MONTH_SUFFIX_RE.search(file_name)
    if not m:
        return None
    month = int(m.group("month"))
    return month if 1 <= month <= 12 else None


def _parse_dataset(file_name: str) -> str | None:
    found = [d for d in DATASETS if d in file_name.lower()]
    return found[0] if len(found) == 1 else None


def parse_catalog(html: str, base_url: str = PAGE_URL) -> list[SourceFile]:
    """Extrai os arquivos mensais (dsan) da página. Falha se houver período duplicado."""
    files: dict[tuple[str, int, int], SourceFile] = {}
    for m in _LINK_RE.finditer(html):
        file_name = m.group("file")
        year = int(m.group("year"))
        dataset = _parse_dataset(file_name)
        month = _parse_month(file_name)
        if dataset is None or month is None:
            log.warning("link ignorado (nome fora do padrão): %s", m.group("url"))
            continue
        embedded = _EMBEDDED_YEAR_RE.search(file_name)
        if embedded and int(embedded.group("year")) != year:
            raise CatalogError(f"ano da pasta ({year}) diverge do nome do arquivo: {file_name}")

        sf = SourceFile(dataset, year, month, urljoin(base_url, m.group("url")))
        key = (dataset, year, month)
        if key in files and files[key].url != sf.url:
            raise CatalogError(f"período duplicado {dataset} {sf.period}: {files[key].url} e {sf.url}")
        files[key] = sf
    return sorted(files.values())


def filter_catalog(
    files: list[SourceFile], datasets: set[str], since: str, until: str | None = None
) -> list[SourceFile]:
    return [
        f
        for f in files
        if f.dataset in datasets and f.period >= since and (until is None or f.period <= until)
    ]


def missing_periods(files: list[SourceFile], dataset: str) -> list[str]:
    """Meses ausentes entre o primeiro e o último arquivo de um dataset."""
    periods = sorted(f.period for f in files if f.dataset == dataset)
    if not periods:
        return []
    y, m = map(int, periods[0].split("-"))
    end = periods[-1]
    present, gaps = set(periods), []
    while f"{y:04d}-{m:02d}" <= end:
        p = f"{y:04d}-{m:02d}"
        if p not in present:
            gaps.append(p)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return gaps
