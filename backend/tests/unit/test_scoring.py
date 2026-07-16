from datetime import UTC, datetime

from app.domains.tasks.catalog import ALL_TASKS, CORE_TASKS
from app.domains.training.models import SessionRecord, TaskRunRecord, TrialRecord
from app.domains.training.scoring import (
    calendar_days_for_month,
    compute_radar_chart_data,
    consecutive_low_scores_for_task,
    domain_trend_rows,
    recent_domain_scores,
    run_accuracy,
    run_median_reaction_ms,
    task_result_rows,
)


def _session(slug: str, trials: list[tuple[bool, int | None]]) -> SessionRecord:
    run = TaskRunRecord(
        id="run_1",
        task_slug=slug,
        task_version="1.0.0",
        started_at=datetime.now(UTC),
        completed_at=datetime.now(UTC),
    )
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


def test_progress_rows_include_only_completed_task_runs() -> None:
    session = _session("visual-n-back", [(True, 700)])
    session.status = "interrupted"
    session.task_runs.append(
        TaskRunRecord(
            id="unfinished",
            task_slug="stroop",
            task_version="1.0.0",
            started_at=datetime.now(UTC),
            trials=[
                TrialRecord(
                    trial_index=1,
                    stimulus={"word": "red"},
                    response={"key": "red"},
                    correct=False,
                    reaction_ms=900,
                )
            ],
        )
    )

    task_rows = task_result_rows([session], ALL_TASKS)
    domain_rows = {row["domain"]: row for row in domain_trend_rows([session], ALL_TASKS)}

    assert [row["task_slug"] for row in task_rows] == ["visual-n-back"]
    assert domain_rows["working_memory"]["trial_count"] == 1
    assert domain_rows["attention_control"]["trial_count"] == 0


def test_all_task_domain_summaries_are_unique_and_include_extended_domains() -> None:
    sessions = [_session("word-fluency", [(True, None)] * 5)]

    trend_rows = domain_trend_rows(sessions, ALL_TASKS)
    radar_rows = compute_radar_chart_data(sessions, ALL_TASKS)

    assert len(trend_rows) == len({row["domain"] for row in trend_rows})
    assert len(radar_rows) == len({row["domain"] for row in radar_rows})
    language = next(row for row in trend_rows if row["domain"] == "language")
    assert language["trial_count"] == 5
    assert language["accuracy"] == 1.0


def test_consecutive_low_scores_counts_recent_failures() -> None:
    sessions = [
        _session("visual-n-back", [(True, 700), (True, 700)]),
        _session("visual-n-back", [(False, 800), (False, 900)]),
        _session("visual-n-back", [(False, 800), (False, 900)]),
    ]
    assert consecutive_low_scores_for_task(sessions, "visual-n-back") == 2


def test_calendar_groups_completed_runs_by_local_date_and_deduplicates_slugs() -> None:
    sessions = [
        SessionRecord(
            id="interrupted",
            user_id="user_1",
            daily_plan_id="plan_1",
            status="interrupted",
            started_at=datetime(2026, 7, 31, 12, tzinfo=UTC),
            task_runs=[
                TaskRunRecord(
                    id="run_1", task_slug="stroop", task_version="1.0.0",
                    started_at=datetime(2026, 7, 31, 12, tzinfo=UTC),
                    completed_at=datetime(2026, 7, 31, 16, tzinfo=UTC),
                ),
                TaskRunRecord(
                    id="run_2", task_slug="stroop", task_version="1.0.0",
                    started_at=datetime(2026, 7, 31, 12, tzinfo=UTC),
                    completed_at=datetime(2026, 8, 1, 1),
                ),
                TaskRunRecord(
                    id="run_3", task_slug="visual-n-back", task_version="1.0.0",
                    started_at=datetime(2026, 7, 31, 12, tzinfo=UTC),
                    completed_at=datetime(2026, 7, 31, 18, tzinfo=UTC),
                ),
                TaskRunRecord(
                    id="unfinished", task_slug="delayed-recall", task_version="1.0.0",
                    started_at=datetime(2026, 7, 31, 12, tzinfo=UTC),
                ),
            ],
        )
    ]

    assert calendar_days_for_month(sessions, month="2026-08", utc_offset_minutes=480) == [
        {
            "date": "2026-08-01",
            "completed_task_slugs": ["stroop", "visual-n-back"],
            "completed_count": 2,
        }
    ]


def test_calendar_respects_offset_at_month_boundary() -> None:
    session = SessionRecord(
        id="session_1",
        user_id="user_1",
        daily_plan_id="plan_1",
        status="active",
        started_at=datetime(2026, 7, 31, 12, tzinfo=UTC),
        task_runs=[
            TaskRunRecord(
                id="run_1", task_slug="stroop", task_version="1.0.0",
                started_at=datetime(2026, 7, 31, 12, tzinfo=UTC),
                completed_at=datetime(2026, 7, 31, 18, tzinfo=UTC),
            )
        ],
    )

    assert calendar_days_for_month([session], month="2026-07", utc_offset_minutes=0) == [
        {"date": "2026-07-31", "completed_task_slugs": ["stroop"], "completed_count": 1}
    ]
    assert calendar_days_for_month([session], month="2026-08", utc_offset_minutes=480) == [
        {"date": "2026-08-01", "completed_task_slugs": ["stroop"], "completed_count": 1}
    ]


def test_calendar_uses_iana_timezone_across_spring_dst_transition() -> None:
    session = SessionRecord(
        id="spring_dst",
        user_id="user_1",
        daily_plan_id="plan_1",
        status="interrupted",
        started_at=datetime(2026, 3, 8, tzinfo=UTC),
        task_runs=[
            TaskRunRecord(
                id="before_spring", task_slug="stroop", task_version="1.0.0",
                started_at=datetime(2026, 3, 8, tzinfo=UTC),
                completed_at=datetime(2026, 3, 8, 4, 30, tzinfo=UTC),
            ),
            TaskRunRecord(
                id="after_spring", task_slug="visual-n-back", task_version="1.0.0",
                started_at=datetime(2026, 3, 8, tzinfo=UTC),
                completed_at=datetime(2026, 3, 8, 7, 30, tzinfo=UTC),
            ),
        ],
    )

    assert calendar_days_for_month(
        [session],
        month="2026-03",
        utc_offset_minutes=-240,
        timezone_name="America/New_York",
    ) == [
        {"date": "2026-03-07", "completed_task_slugs": ["stroop"], "completed_count": 1},
        {
            "date": "2026-03-08",
            "completed_task_slugs": ["visual-n-back"],
            "completed_count": 1,
        },
    ]


def test_calendar_uses_timestamp_specific_offset_at_fall_dst_boundary() -> None:
    session = SessionRecord(
        id="fall_dst",
        user_id="user_1",
        daily_plan_id="plan_1",
        status="active",
        started_at=datetime(2026, 11, 1, tzinfo=UTC),
        task_runs=[
            TaskRunRecord(
                id="before_fall", task_slug="stroop", task_version="1.0.0",
                started_at=datetime(2026, 11, 1, tzinfo=UTC),
                completed_at=datetime(2026, 11, 1, 4, 30),
            ),
            TaskRunRecord(
                id="after_fall", task_slug="visual-n-back", task_version="1.0.0",
                started_at=datetime(2026, 11, 1, tzinfo=UTC),
                completed_at=datetime(2026, 11, 1, 6, 30, tzinfo=UTC),
            ),
        ],
    )

    assert calendar_days_for_month(
        [session],
        month="2026-11",
        utc_offset_minutes=-300,
        timezone_name="America/New_York",
    ) == [
        {
            "date": "2026-11-01",
            "completed_task_slugs": ["stroop", "visual-n-back"],
            "completed_count": 2,
        }
    ]
