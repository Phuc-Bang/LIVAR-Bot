"""Unit tests cho relocalization_node — phần logic thuần (không cần ROS2).

relocalization_node bảo vệ import rclpy bằng try/except, nên trên Windows module
nạp được với ROS_AVAILABLE=False và ta test trực tiếp các hàm quyết định.
"""
import math
import pytest

from livar_bot.relocalization_node import (
    localization_uncertainty,
    classify_state,
    STATE_TRACKING,
    STATE_LOST,
)


def _cov(x_var: float, y_var: float, yaw_var: float) -> list:
    """Dựng covariance 6x6 row-major với x, y, yaw đã cho."""
    cov = [0.0] * 36
    cov[0] = x_var    # x
    cov[7] = y_var    # y
    cov[35] = yaw_var  # yaw
    return cov


class TestLocalizationUncertainty:
    def test_zero_covariance_is_certain(self):
        assert localization_uncertainty(_cov(0.0, 0.0, 0.0)) == 0.0

    def test_position_variance_increases_score(self):
        # x_var = y_var = 0.09 -> pos_std = sqrt(0.18) ~ 0.424
        score = localization_uncertainty(_cov(0.09, 0.09, 0.0))
        assert score == pytest.approx(math.sqrt(0.18), rel=1e-6)

    def test_yaw_weighted_half(self):
        # yaw_var = 1.0 -> yaw_std = 1.0, trọng số 0.5 -> 0.5
        assert localization_uncertainty(_cov(0.0, 0.0, 1.0)) == pytest.approx(0.5)

    def test_combined_position_and_yaw(self):
        expected = math.sqrt(0.18) + 0.5 * 1.0
        assert localization_uncertainty(_cov(0.09, 0.09, 1.0)) == pytest.approx(expected)

    @pytest.mark.parametrize("bad", [[], [0.0] * 10, None, "x" * 36])
    def test_invalid_covariance_returns_inf(self, bad):
        assert localization_uncertainty(bad) == math.inf

    def test_negative_variance_clamped(self):
        # Giá trị âm (vô lý) bị kẹp về 0, không gây ValueError từ sqrt
        assert localization_uncertainty(_cov(-1.0, -1.0, -1.0)) == 0.0


class TestClassifyState:
    LOST_T = 0.6
    OK_T = 0.25

    def test_high_score_is_lost(self):
        assert classify_state(0.9, STATE_TRACKING, self.LOST_T, self.OK_T) == STATE_LOST

    def test_low_score_is_tracking(self):
        assert classify_state(0.1, STATE_LOST, self.LOST_T, self.OK_T) == STATE_TRACKING

    def test_hysteresis_keeps_previous_state_in_middle_band(self):
        # 0.4 nằm giữa ok(0.25) và lost(0.6): giữ nguyên trạng thái trước
        assert classify_state(0.4, STATE_TRACKING, self.LOST_T, self.OK_T) == STATE_TRACKING
        assert classify_state(0.4, STATE_LOST, self.LOST_T, self.OK_T) == STATE_LOST

    def test_boundary_at_lost_threshold_is_lost(self):
        assert classify_state(self.LOST_T, STATE_TRACKING, self.LOST_T, self.OK_T) == STATE_LOST

    def test_boundary_at_ok_threshold_is_tracking(self):
        assert classify_state(self.OK_T, STATE_LOST, self.LOST_T, self.OK_T) == STATE_TRACKING

    def test_inf_score_is_lost(self):
        assert classify_state(math.inf, STATE_TRACKING, self.LOST_T, self.OK_T) == STATE_LOST
