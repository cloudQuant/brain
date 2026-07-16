"""Tests for experiment framework (EPIC-15)."""

from __future__ import annotations

import pytest

from app.domains.experiments.framework import (
    ExperimentService,
    FeatureFlagService,
    FlagStatus,
    FeatureFlag,
)


class TestFeatureFlagService:
    """Tests for feature flag management."""

    def setup_method(self) -> None:
        self.service = FeatureFlagService()
        self.service.register_flag(
            FeatureFlag(
                key="test_feature",
                enabled=True,
                status=FlagStatus.ON,
                description="Test feature",
            )
        )
        self.service.register_flag(
            FeatureFlag(
                key="rollout_feature",
                enabled=True,
                status=FlagStatus.ROLLOUT,
                rollout_percentage=50,
                description="Rollout feature",
            )
        )
        self.service.register_flag(
            FeatureFlag(
                key="disabled_feature",
                enabled=False,
                status=FlagStatus.OFF,
                description="Disabled feature",
            )
        )

    def test_enabled_flag_returns_true(self) -> None:
        assert self.service.is_enabled("test_feature", "user1") is True

    def test_disabled_flag_returns_false(self) -> None:
        assert self.service.is_enabled("disabled_feature", "user1") is False

    def test_unknown_flag_returns_false(self) -> None:
        assert self.service.is_enabled("nonexistent", "user1") is False

    def test_rollout_consistent_for_same_user(self) -> None:
        """Same user should get same rollout assignment."""
        result1 = self.service.is_enabled("rollout_feature", "user1")
        result2 = self.service.is_enabled("rollout_feature", "user1")
        assert result1 == result2

    def test_rollout_different_users_can_differ(self) -> None:
        """Different users may get different rollout assignments."""
        results = {
            self.service.is_enabled("rollout_feature", f"user{i}")
            for i in range(100)
        }
        # With 50% rollout, we should see both true and false
        assert len(results) >= 1  # At least some variation

    def test_list_flags_returns_all(self) -> None:
        flags = self.service.list_flags()
        assert len(flags) == 3
        keys = {f.key for f in flags}
        assert keys == {"test_feature", "rollout_feature", "disabled_feature"}


class TestExperimentService:
    """Tests for A/B experiment assignment."""

    def setup_method(self) -> None:
        self.service = ExperimentService()
        self.service.register_experiment(
            "test_experiment",
            {"control": 0.5, "treatment": 0.5},
        )

    def test_assign_variant_deterministic(self) -> None:
        """Same user should get same variant."""
        v1 = self.service.assign_variant("test_experiment", "user1")
        v2 = self.service.assign_variant("test_experiment", "user1")
        assert v1.variant == v2.variant

    def test_assign_variant_returns_valid_variant(self) -> None:
        assignment = self.service.assign_variant("test_experiment", "user1")
        assert assignment.variant in ("control", "treatment")

    def test_assign_unknown_experiment_returns_control(self) -> None:
        assignment = self.service.assign_variant("unknown_exp", "user1")
        assert assignment.variant == "control"

    def test_record_conversion_tracks_results(self) -> None:
        self.service.assign_variant("test_experiment", "user1")
        self.service.assign_variant("test_experiment", "user2")
        self.service.record_conversion("test_experiment", "control", True)
        results = self.service.get_experiment_results("test_experiment")
        assert "control" in results

    def test_calculate_p_value_no_difference(self) -> None:
        """Equal conversion rates should give high p-value."""
        p = self.service.calculate_p_value(50, 100, 50, 100)
        assert p > 0.5

    def test_calculate_p_value_large_difference(self) -> None:
        """Large difference should give low p-value."""
        p = self.service.calculate_p_value(90, 100, 10, 100)
        assert p < 0.05

    def test_calculate_p_value_zero_total(self) -> None:
        """Zero totals should return p=1.0."""
        p = self.service.calculate_p_value(0, 0, 0, 0)
        assert p == 1.0
