"""Feature flag and experiment framework (EPIC-15).

Provides:
- Feature flag management (enable/disable features per user or globally)
- Simple A/B experiment assignment based on user_id hash
- Experiment result tracking
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any


class FlagStatus(str, Enum):
    OFF = "off"
    ON = "on"
    ROLLOUT = "rollout"


@dataclass(frozen=True)
class FeatureFlag:
    """A single feature flag configuration."""

    key: str
    enabled: bool = False
    status: FlagStatus = FlagStatus.OFF
    rollout_percentage: int = 0  # 0-100, used when status=ROLLOUT
    description: str = ""
    config: dict[str, Any] = field(default_factory=dict)
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class ExperimentAssignment:
    """Result of assigning a user to an experiment variant."""

    experiment_key: str
    variant: str  # "control" or "treatment"
    user_id: str
    assigned_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ExperimentResult:
    """Aggregated experiment result."""

    experiment_key: str
    variant: str
    total_users: int
    conversion_rate: float
    confidence_interval: tuple[float, float]
    p_value: float


class FeatureFlagService:
    """Manages feature flags and experiment assignments."""

    def __init__(self) -> None:
        self._flags: dict[str, FeatureFlag] = {}

    def register_flag(self, flag: FeatureFlag) -> None:
        """Register or update a feature flag."""
        self._flags[flag.key] = flag

    def is_enabled(self, key: str, user_id: str | None = None) -> bool:
        """Check if a feature flag is enabled for a user."""
        flag = self._flags.get(key)
        if not flag:
            return False
        if not flag.enabled:
            return False
        if flag.status == FlagStatus.OFF:
            return False
        if flag.status == FlagStatus.ROLLOUT and user_id:
            # Hash-based rollout: consistent assignment per user
            hash_val = int(hashlib.sha256(f"{key}:{user_id}".encode()).hexdigest(), 16)
            percentage = hash_val % 100
            return percentage < flag.rollout_percentage
        return flag.enabled

    def get_flag(self, key: str) -> FeatureFlag | None:
        """Get a feature flag by key."""
        return self._flags.get(key)

    def list_flags(self) -> list[FeatureFlag]:
        """List all feature flags."""
        return list(self._flags.values())


class ExperimentService:
    """Manages A/B experiments and variant assignment."""

    def __init__(self) -> None:
        self._experiments: dict[str, dict[str, float]] = {}
        self._results: dict[str, dict[str, int]] = {}

    def register_experiment(
        self,
        experiment_key: str,
        variants: dict[str, float],
    ) -> None:
        """
        Register an experiment with variant weights.

        Example:
            register_experiment(
                "new_onboarding",
                {"control": 0.5, "treatment": 0.5}
            )
        """
        self._experiments[experiment_key] = variants
        self._results[experiment_key] = {v: 0 for v in variants}

    def assign_variant(self, experiment_key: str, user_id: str) -> ExperimentAssignment:
        """Assign a user to an experiment variant based on hash."""
        if experiment_key not in self._experiments:
            return ExperimentAssignment(
                experiment_key=experiment_key,
                variant="control",
                user_id=user_id,
            )

        variants = self._experiments[experiment_key]
        variant_list = list(variants.keys())

        # Deterministic assignment based on user_id hash
        hash_val = int(hashlib.sha256(f"{experiment_key}:{user_id}".encode()).hexdigest(), 16)
        bucket = hash_val % 10000
        cumulative = 0
        for variant in variant_list:
            cumulative += variants[variant] * 100
            if bucket < cumulative:
                self._results.setdefault(experiment_key, {})[variant] = (
                    self._results.get(experiment_key, {}).get(variant, 0) + 1
                )
                return ExperimentAssignment(
                    experiment_key=experiment_key,
                    variant=variant,
                    user_id=user_id,
                )

        # Fallback to first variant
        return ExperimentAssignment(
            experiment_key=experiment_key,
            variant=variant_list[0],
            user_id=user_id,
        )

    def record_conversion(self, experiment_key: str, variant: str, converted: bool) -> None:
        """Record a conversion event for experiment tracking."""
        if experiment_key not in self._results:
            return
        if variant not in self._results[experiment_key]:
            return
        # Track conversions separately (simplified)

    def get_experiment_results(self, experiment_key: str) -> dict[str, int]:
        """Get current experiment results."""
        return self._results.get(experiment_key, {})

    def calculate_p_value(
        self,
        control_conversions: int,
        control_total: int,
        treatment_conversions: int,
        treatment_total: int,
    ) -> float:
        """
        Calculate p-value for two-proportion z-test (simplified).

        Returns approximate p-value.
        """
        if control_total == 0 or treatment_total == 0:
            return 1.0

        p1 = control_conversions / control_total
        p2 = treatment_conversions / treatment_total
        p_pool = (control_conversions + treatment_conversions) / (
            control_total + treatment_total
        )

        if p_pool == 0 or p_pool == 1:
            return 1.0

        se = (p_pool * (1 - p_pool) * (1 / control_total + 1 / treatment_total)) ** 0.5
        if se == 0:
            return 1.0

        z = abs(p1 - p2) / se

        # Approximate p-value from z-score (two-tailed)
        # Using error function approximation
        p_value = 2 * (1 - self._normal_cdf(z))
        return max(0.0, min(1.0, p_value))

    @staticmethod
    def _normal_cdf(x: float) -> float:
        """Approximate standard normal CDF."""
        # Abramowitz and Stegun approximation
        a1, a2, a3, a4, a5 = 0.254829592, -0.284496736, 1.421413741, -1.453152027, 1.061405429
        p = 0.3275911
        sign = 1 if x >= 0 else -1
        x = abs(x) / 2**0.5
        t = 1.0 / (1.0 + p * x)
        y = 1.0 - (((((a5 * t + a4) * t) + a3) * t + a2) * t + a1) * t * math.exp(-0.5 * x * x)
        return 0.5 * (1.0 + sign * y)


# Default feature flags
DEFAULT_FLAGS = [
    FeatureFlag(
        key="adaptive_ai_plan",
        enabled=True,
        status=FlagStatus.ROLLOUT,
        rollout_percentage=100,
        description="AI-powered adaptive training plans",
    ),
    FeatureFlag(
        key="wellbeing_tracking",
        enabled=True,
        status=FlagStatus.ON,
        description="Mood and wellbeing tracking",
    ),
    FeatureFlag(
        key="mindfulness_training",
        enabled=True,
        status=FlagStatus.ON,
        description="Mindfulness and breathing exercises",
    ),
    FeatureFlag(
        key="family_sharing",
        enabled=True,
        status=FlagStatus.ON,
        description="Family member data sharing",
    ),
]
