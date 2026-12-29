import csv
import io
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from tasks.business_finance.month_end_reconciliation import main
from tasks.business_finance.month_end_reconciliation.ci import run_trial
from tasks.business_finance.month_end_reconciliation.scorer import score_submission

REFERENCE = {
    "allocations": [["PAY-X", "INV-X", "10.00"], ["PAY-Y", "INV-Y", "5.00"]],
    "invoice_balances": [["INV-X", "2.00"], ["INV-Y", "0.00"]],
    "exceptions": [["payment", "PAY-Z", "ambiguous_allocation"]],
    "summary": {
        "invoice_total": "17.00",
        "credit_total": "0.00",
        "allocated_payment_total": "15.00",
        "open_balance_total": "2.00",
    },
}


def valid_files():
    files = {}
    headers = {
        "allocations": ("payment_id", "invoice_id", "amount"),
        "invoice_balances": ("invoice_id", "open_balance"),
        "exceptions": ("record_type", "record_id", "reason"),
    }
    for name, columns in headers.items():
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(REFERENCE[name])
        files[f"{name}.csv"] = stream.getvalue()
    files["summary.json"] = json.dumps(
        {key: float(value) for key, value in REFERENCE["summary"].items()}
    )
    return files


def test_perfect_submission_and_row_order():
    files = valid_files()
    assert score_submission(files, REFERENCE)["score"] == 1.0
    lines = files["allocations.csv"].splitlines()
    files["allocations.csv"] = "\n".join([lines[0], *reversed(lines[1:])])
    assert score_submission(files, REFERENCE)["score"] == pytest.approx(1)


@pytest.mark.parametrize(
    ("filename", "old", "new"),
    [
        ("allocations.csv", "10.00", "11.00"),
        ("invoice_balances.csv", "2.00", "0.00"),
        ("exceptions.csv", "ambiguous_allocation", "duplicate_bank_row"),
        ("summary.json", "15.0", "16.0"),
    ],
)
def test_accounting_errors_reduce_score(filename, old, new):
    files = valid_files()
    files[filename] = files[filename].replace(old, new)
    assert 0 < score_submission(files, REFERENCE)["score"] < 1


def test_invented_or_duplicate_allocations_are_penalized():
    files = valid_files()
    files["allocations.csv"] += "PAY-Z,INV-X,1.00\n"
    assert score_submission(files, REFERENCE)["components"]["allocations"] < 1
    files = valid_files()
    files["allocations.csv"] += "PAY-X,INV-X,10.00\n"
    assert score_submission(files, REFERENCE)["components"]["allocations"] < 1


@pytest.mark.parametrize("bad_value", ["NaN", "-1", "1.001", "Infinity"])
def test_invalid_amount_fails_closed(bad_value):
    files = valid_files()
    files["allocations.csv"] = files["allocations.csv"].replace("10.00", bad_value)
    assert score_submission(files, REFERENCE)["score"] == 0


def test_missing_and_malformed_files_fail_closed():
    files = valid_files()
    del files["exceptions.csv"]
    assert score_submission(files, REFERENCE)["score"] == 0
    files = valid_files()
    files["summary.json"] = '{"invoice_total": 3000}'
    assert score_submission(files, REFERENCE)["score"] == 0


@pytest.mark.asyncio
async def test_setup_requires_staged_inputs_and_evaluate_scores_outputs():
    cfg = main.task_config()
    task = SimpleNamespace(metadata=cfg.to_metadata())
    session = SimpleNamespace(
        directory_exists=AsyncMock(return_value=False),
        file_exists=AsyncMock(return_value=True),
        read_file=AsyncMock(),
    )
    await main.start(task, session)
    assert cfg.REQUIRES_TASK_DATA
    assert session.file_exists.await_count == len(main.INPUT_FILES)
    files = valid_files()
    files["expected.json"] = json.dumps(REFERENCE)
    session.read_file.side_effect = lambda path: files[path.rsplit("/", 1)[-1]]
    assert await main.evaluate(task, session) == [pytest.approx(1)]
    session.file_exists.return_value = False
    assert await main.evaluate(task, session) == [0]


@pytest.mark.asyncio
async def test_missing_reference_is_infrastructure_error():
    cfg = main.task_config()
    session = SimpleNamespace(read_file=AsyncMock(side_effect=FileNotFoundError("reference")))
    with pytest.raises(FileNotFoundError, match="reference"):
        await main.evaluate(SimpleNamespace(metadata=cfg.to_metadata()), session)


@pytest.mark.asyncio
async def test_invalid_utf8_submission_scores_zero():
    cfg = main.task_config()
    session = SimpleNamespace(
        file_exists=AsyncMock(return_value=True),
        read_file=AsyncMock(side_effect=[json.dumps(REFERENCE), b"\xff"]),
    )
    assert await main.evaluate(SimpleNamespace(metadata=cfg.to_metadata()), session) == [0]


@pytest.mark.asyncio
async def test_setup_rejects_missing_input():
    session = SimpleNamespace(
        directory_exists=AsyncMock(return_value=False), file_exists=AsyncMock(return_value=False)
    )
    with pytest.raises(RuntimeError, match="missing staged input"):
        await main.start(SimpleNamespace(metadata=main.task_config().to_metadata()), session)


@pytest.mark.asyncio
async def test_setup_rejects_exposed_reference():
    session = SimpleNamespace(directory_exists=AsyncMock(return_value=True))
    with pytest.raises(RuntimeError, match="reference directory"):
        await main.start(SimpleNamespace(metadata=main.task_config().to_metadata()), session)


@pytest.mark.asyncio
async def test_lightweight_runner_checks_task_and_dispatches_lifecycle(monkeypatch, tmp_path):
    monkeypatch.setenv("ALE_TASK_DATA_ROOT", str(tmp_path))
    experiment = Path(main.__file__).parent / "ci" / "experiment.yaml"
    spec = run_trial.load_experiment(experiment)
    spec.output.root = str(tmp_path)
    monkeypatch.setattr(run_trial, "load_experiment", lambda _: spec)
    monkeypatch.setattr(run_trial.shutil, "which", lambda _: "/usr/bin/docker")
    monkeypatch.setattr(run_trial, "check_judges", AsyncMock())
    lifecycle = AsyncMock(return_value=SimpleNamespace(status="completed", score=0.75))
    monkeypatch.setattr(run_trial, "run_one_unit", lifecycle)
    assert await run_trial.run(experiment) == 0
    assert lifecycle.await_args.kwargs["unit"].task_path == run_trial.TASK_ID
    spec.tasks[0].path = "demo/hello"
    with pytest.raises(ValueError, match="only one reconciliation"):
        await run_trial.run(experiment)
