"""CLI: descobre, baixa e carrega na bronze os preços de revenda da ANP.

    uv run anp-ingest --since 2023-01 --datasets gasolina-etanol diesel-gnv
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from . import bronze, catalog, download

log = logging.getLogger("anp_ingest")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--since", default="2023-01", help="primeiro período (AAAA-MM)")
    p.add_argument("--until", default=None, help="último período (AAAA-MM)")
    p.add_argument("--datasets", nargs="+", default=["gasolina-etanol", "diesel-gnv"],
                   choices=catalog.DATASETS)
    p.add_argument("--lake-root", type=Path, default=Path("data/lake"))
    p.add_argument("--force", action="store_true", help="baixa e reprocessa mesmo se já existir")
    p.add_argument("--dry-run", action="store_true", help="só lista o que seria processado")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    html = download.http_get(catalog.PAGE_URL).decode("utf-8", "replace")
    full_catalog = catalog.parse_catalog(html)
    if not full_catalog:
        log.error("nenhum arquivo encontrado em %s — o layout da página mudou?", catalog.PAGE_URL)
        return 2
    files = catalog.filter_catalog(full_catalog, set(args.datasets), args.since, args.until)
    log.info("%d arquivos no catálogo para %s a partir de %s", len(files), args.datasets, args.since)
    for ds in args.datasets:
        gaps = catalog.missing_periods(files, ds)
        if gaps:
            log.warning("%s: meses não publicados pela ANP: %s", ds, ", ".join(gaps))

    if args.dry_run:
        for f in files:
            print(f"{f.dataset:16} {f.period}  {f.url}")
        return 0

    landing_root = args.lake_root / "landing"
    failures = 0
    for f in files:
        try:
            csv_path, fresh = download.download(f, landing_root, force=args.force)
            target = bronze.bronze_path(args.lake_root, f)
            if fresh or args.force or not target.exists():
                rows = bronze.to_bronze(csv_path, f, args.lake_root)
                log.info("bronze %s %s: %d linhas", f.dataset, f.period, rows)
            else:
                log.info("bronze %s %s: já carregado, pulando", f.dataset, f.period)
        except Exception:  # um arquivo ruim não deve impedir os demais
            failures += 1
            log.exception("falha em %s %s", f.dataset, f.period)

    if failures:
        log.error("%d arquivo(s) com falha", failures)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
