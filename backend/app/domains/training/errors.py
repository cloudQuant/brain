from __future__ import annotations


class SessionNotActive(Exception):
    """Raised when a task run or trial is added to a non-active session (FR-6)."""

    def __init__(self, session_id: str, status: str) -> None:
        self.session_id = session_id
        self.status = status
        super().__init__(f"session {session_id} is {status}, not active")


class TrialIndexConflict(Exception):
    """Raised when a trial_index already exists for a task run (FR-6 integrity)."""

    def __init__(self, task_run_id: str, trial_index: int) -> None:
        self.task_run_id = task_run_id
        self.trial_index = trial_index
        super().__init__(f"trial_index {trial_index} already exists for run {task_run_id}")


class TaskVersionMismatch(Exception):
    """Raised when a submitted task_version does not match the catalog (FR-12)."""

    def __init__(self, task_slug: str, expected: str, submitted: str) -> None:
        self.task_slug = task_slug
        self.expected = expected
        self.submitted = submitted
        super().__init__(
            f"task {task_slug} version mismatch: expected {expected}, got {submitted}"
        )


class TaskRunConflict(Exception):
    """Raised when a task run already exists for a task in the session (FR-6).

    A completed (or in-progress) task cannot get a second run in the same
    session - this is the backend guard against re-scoring a finished task.
    """

    def __init__(self, session_id: str, task_slug: str) -> None:
        self.session_id = session_id
        self.task_slug = task_slug
        super().__init__(f"task {task_slug} already has a run in session {session_id}")
