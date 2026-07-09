from datetime import UTC, datetime

from app.domains.tasks.catalog import CORE_TASKS
from app.domains.training.models import SessionRecord, TaskRunRecord, TrialRecord
from app.domains.training.scoring import (
    consecutive_low_scores_for_task,
    domain_trend_rows,
    recent_domain_scores,
    run_accuracy,
    run_median_reaction_ms,
)


def _session(slug: str, trials: list[tuple[bool, int | None]]) -> SessionRecord:
    run = TaskRunRecord(id="run_1", task_slug=slug, task_version="1.0.0", started_at=datetime.now(UTC))
    run.trials = [
        TrialRecord(trial_index=i, stimulus={}, response={}, correct=correct, reaction_ms=ms)
        for i, (correct, ms) in enumerate(trials, start=1)
    ]
    return SessionRecord(
        id="sess_1",
        user_id="user_1",
        daily_plan_id="plan_1",
        status="completed",
        started_at=datetime.now(UTC),
        task_runs=[run],
    )


def test_run_accuracy_and_median() -> None:
    session = _session("visual-n-back", [(True, 700), (False, 900), (True, 800)])
    run = session.task_runs[0]
    assert run_accuracy(run) == 2 / 3
    assert run_median_reaction_ms(run) == 800


def test_run_median_reaction_ms_none_when_untimed() -> None:
    session = _session("delayed-recall", [(True, None), (False, None)])
    assert run_median_reaction_ms(session.task_runs[0]) is None


def test_recent_domain_scores_aggregates_per_domain() -> None:
    sessions = [
        _session("visual-n-back", [(True, 700), (False, 800)]),
        _session("stroop", [(True, 600), (True, 650)]),
    ]
    scores = recent_domain_scores(sessions, CORE_TASKS)
    assert scores["working_memory"] == 0.5
    assert scores["attention_control"] == 1.0


def test_domain_trend_rows_marks_insufficient_data() -> None:
    rows = domain_trend_rows([], CORE_TASKS)
    assert len(rows) >= 4
    assert all(row["status"] == "insufficient_data" for row in rows)
    assert all(row["accuracy"] is None for row in rows)


def test_domain_trend_rows_reports_accuracy_when_enough_trials() -> None:
    sessions = [_session("visual-n-back", [(True, 700)] * 5)]
    rows = domain_trend_rows(sessions, CORE_TASKS)
    wm = next(row for row in rows if row["domain"] == "working_memory")
    assert wm["trial_count"] == 5
    assert wm["accuracy"] == 1.0
    assert wm["status"] == "stable"


def test_consecutive_low_scores_counts_recent_failures() -> None:
    sessions = [
        _session("visual-n-back", [(True, 700), (True, 700)]),
        _session("visual-n-back", [(False, 800), (False, 900)]),
        _session("visual-n-back", [(False, 800), (False, 900)]),
    ]
    assert consecutive_low_scores_for_task(sessions, "visual-n-back") == 2
