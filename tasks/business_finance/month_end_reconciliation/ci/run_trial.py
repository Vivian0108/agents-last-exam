"""Run this single task using ALE's lifecycle and task-scoped host checks."""

from __future__ import annotations

import asyncio
import importlib
import logging
import shutil
import sys
from pathlib import Path

from ale_run.orchestration.config_loader import load_experiment
from ale_run.orchestration.factory import EnvironmentRouter
from ale_run.orchestration.judge_preflight import check_judges
from ale_run.orchestration.lifecycle import install_signal_handlers, run_one_unit
from ale_run.orchestration.runner import Runner
from ale_run.tasks.loader import TaskLoader

TASK_ID = "business_finance/month_end_reconciliation"


async def run(path: Path) -> int:
    spec = load_experiment(path)
    runner = Runner(spec)
    units = runner.enumerate_units()
    if len(units) != 1 or units[0].task_path != TASK_ID:
        raise ValueError("The lightweight runner supports only one reconciliation task")

    for module in ("cua_bench", "requests", "pydantic", "yaml"):
        importlib.import_module(module)
    if shutil.which("docker") is None:
        raise RuntimeError("Docker is required")
    TaskLoader(f"tasks/{TASK_ID}")._load_module()
    await check_judges(units)
    install_signal_handlers()
    runner.output_root.mkdir(parents=True, exist_ok=True)

    result = await run_one_unit(
        unit=units[0],
        router=EnvironmentRouter(spec.environment),
        output_root=runner.output_root,
        artifacts=spec.artifacts,
        sem=asyncio.Semaphore(1),
        cleanup_mode=spec.cleanup_mode,
        prompt_suffix=spec.prompt_suffix,
        wall_time_s=spec.wall_time_s,
    )
    print(f"status={result.status} score={result.score}")
    return 0 if result.status == "completed" else 1


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(asyncio.run(run(Path(sys.argv[1]))))
