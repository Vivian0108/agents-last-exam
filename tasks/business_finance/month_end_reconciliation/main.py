"""Synthetic month-end accounts receivable reconciliation task."""

from __future__ import annotations

import json
import logging

import cua_bench as cb

from tasks.business_finance.month_end_reconciliation.scorer import score_submission
from tasks.common_setup import BaseTaskSetup
from tasks.linux_runtime import LinuxTaskConfig

INPUT_FILES = (
    "task_prompt.md",
    "invoices.csv",
    "payments.csv",
    "bank.csv",
    "credits.csv",
    "refunds.csv",
)
OUTPUT_FILES = ("allocations.csv", "invoice_balances.csv", "exceptions.csv", "summary.json")
logger = logging.getLogger(__name__)


def task_config() -> LinuxTaskConfig:
    return LinuxTaskConfig(
        DOMAIN_NAME="business_finance",
        TASK_NAME="month_end_reconciliation",
        VARIANT_NAME="base",
        OS_TYPE="linux",
        REQUIRES_TASK_DATA=True,
    )


@cb.tasks_config(split="train")
def load():
    cfg = task_config()
    return [
        cb.Task(
            description=(
                "Reconcile the fictional Juniper Row Supply accounts receivable at "
                f"2025-03-31. Read {cfg.input_dir}/task_prompt.md and the supplied "
                f"CSV files. Write the four specified outputs to {cfg.remote_output_dir}. "
                "Do not modify the inputs or use external data."
            ),
            metadata=cfg.to_metadata(),
            computer={"provider": "computer", "setup_config": {"os_type": "linux"}},
        )
    ]


@cb.setup_task(split="train")
async def start(task_cfg, session: cb.DesktopSession):
    await BaseTaskSetup()(task_cfg, session)
    meta = task_cfg.metadata
    if await session.directory_exists(meta["reference_dir"]):
        raise RuntimeError("reference directory is visible before the agent run")
    for filename in INPUT_FILES:
        if not await session.file_exists(f"{meta['input_dir']}/{filename}"):
            raise RuntimeError(f"missing staged input: {filename}")


@cb.evaluate_task(split="train")
async def evaluate(task_cfg, session: cb.DesktopSession) -> list[float]:
    reference_content = await session.read_file(
        f"{task_cfg.metadata['reference_dir']}/expected.json"
    )
    reference = json.loads(reference_content)
    output_dir = task_cfg.metadata["remote_output_dir"]
    files = {}
    for filename in OUTPUT_FILES:
        path = f"{output_dir}/{filename}"
        if not await session.file_exists(path):
            return [0.0]
        content = await session.read_file(path)
        try:
            files[filename] = content.decode("utf-8") if isinstance(content, bytes) else content
        except UnicodeDecodeError:
            return [0.0]
    result = score_submission(files, reference)
    logger.info("reconciliation score: %s", result)
    return [result["score"]]
