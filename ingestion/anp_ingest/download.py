"""Download idempotente para a landing zone, com retentativas e manifesto de integridade."""

from __future__ import annotations

import hashlib
import json
import logging
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from .catalog import SourceFile

log = logging.getLogger(__name__)

# O portal gov.br recusa clientes sem User-Agent de navegador (HTTP 403).
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; anp-ingest/1.0)"}


def http_get(url: str, retries: int = 3, timeout: int = 120) -> bytes:
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=_HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == retries:
                raise
            wait = 2**attempt
            log.warning("falha ao baixar %s (%s); nova tentativa em %ss", url, exc, wait)
            time.sleep(wait)
    raise AssertionError("inalcançável")


def landing_path(landing_root: Path, sf: SourceFile) -> Path:
    return landing_root / "anp" / sf.dataset / f"{sf.period}.csv"


def download(sf: SourceFile, landing_root: Path, force: bool = False) -> tuple[Path, bool]:
    """Baixa o arquivo se ainda não existir. Retorna (caminho, baixou_agora)."""
    target = landing_path(landing_root, sf)
    if target.exists() and not force:
        return target, False

    data = http_get(sf.url)
    if data[:1] in (b"<", b"{"):
        raise ValueError(f"resposta não parece CSV (HTML/JSON) para {sf.url}")

    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(target)  # escrita atômica: nunca deixa CSV pela metade na landing

    manifest = landing_root / "anp" / "_manifest.jsonl"
    with manifest.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "dataset": sf.dataset,
                    "period": sf.period,
                    "url": sf.url,
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                    "downloaded_at": datetime.now(UTC).isoformat(),
                }
            )
            + "\n"
        )
    return target, True
