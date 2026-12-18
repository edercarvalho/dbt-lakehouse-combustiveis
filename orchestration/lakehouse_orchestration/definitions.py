"""Orquestração com Dagster: ingestão da ANP -> dbt build, com agendamento semanal.

    uv run dagster dev -m lakehouse_orchestration.definitions        # UI em http://localhost:3000
    uv run dagster job execute -m lakehouse_orchestration.definitions -j pipeline_completo

- A ingestão é um asset com a mesma chave da source do dbt (anp/precos_revenda), então
  todos os modelos dbt aparecem como dependentes dela na linhagem.
- Cada modelo, seed e snapshot do dbt vira um asset; cada teste vira um asset check.
"""

# Sem "from __future__ import annotations": o Dagster lê as anotações de tipo em tempo de execução.
import os
from datetime import date
from pathlib import Path

from dagster import (
    AssetExecutionContext,
    AssetSelection,
    Definitions,
    Failure,
    MaterializeResult,
    MetadataValue,
    ScheduleDefinition,
    asset,
    define_asset_job,
)
from dagster_dbt import DbtCliResource, DbtProject, dbt_assets, get_asset_key_for_source

from anp_ingest import cli as ingest_cli

REPO_ROOT = Path(__file__).resolve().parents[2]
LAKE_ROOT = REPO_ROOT / "data" / "lake"

# O dbt roda com cwd = transform/; caminhos absolutos evitam depender do diretório atual.
os.environ.setdefault("LAKE_ROOT", LAKE_ROOT.as_posix())
os.environ.setdefault("DUCKDB_PATH", (REPO_ROOT / "data" / "warehouse" / "dev.duckdb").as_posix())

dbt_project = DbtProject(project_dir=REPO_ROOT / "transform", profiles_dir=REPO_ROOT / "transform")
dbt_project.prepare_if_dev()


@dbt_assets(manifest=dbt_project.manifest_path)
def lakehouse_dbt_assets(context: AssetExecutionContext, dbt: DbtCliResource):
    yield from dbt.cli(["build"], context=context).stream()


def _meses_atras(hoje: date, n: int) -> str:
    total = hoje.year * 12 + (hoje.month - 1) - n
    return f"{total // 12:04d}-{total % 12 + 1:02d}"


@asset(
    key=get_asset_key_for_source([lakehouse_dbt_assets], "anp"),
    group_name="ingestao",
    kinds={"python", "duckdb"},
    description=(
        "Descobre, baixa e carrega na bronze os arquivos mensais da ANP. "
        "Reprocessa os 2 últimos meses para pegar republicações da origem."
    ),
)
def anp_precos_revenda(context: AssetExecutionContext) -> MaterializeResult:
    since = _meses_atras(date.today(), 2)
    context.log.info("ingestão a partir de %s", since)
    # --force: os meses recentes são republicados pela ANP; baixa de novo e reprocessa
    rc = ingest_cli.main(["--since", since, "--lake-root", str(LAKE_ROOT), "--force"])
    if rc != 0:
        raise Failure(f"ingestão terminou com código {rc}; veja o log para os arquivos com falha")
    return MaterializeResult(metadata={"desde": since, "lake_root": MetadataValue.path(str(LAKE_ROOT))})


pipeline_completo = define_asset_job("pipeline_completo", selection=AssetSelection.all())

# A ANP publica os arquivos mensais ao longo do mês; rodar semanalmente pega as atualizações.
semanal = ScheduleDefinition(
    job=pipeline_completo,
    cron_schedule="0 6 * * 1",
    execution_timezone="America/Sao_Paulo",
)

defs = Definitions(
    assets=[anp_precos_revenda, lakehouse_dbt_assets],
    jobs=[pipeline_completo],
    schedules=[semanal],
    resources={"dbt": DbtCliResource(project_dir=dbt_project)},
)
