"""Tests for camtasia.frame_stamp module."""
from __future__ import annotations

from datetime import timedelta

import pytest

from camtasia.frame_stamp import FrameStamp, _lcm


class TestFrameStampBasic:
    def test_frame_time(self):
        fs = FrameStamp(frame_number=75, frame_rate=30)
        secs, sub = fs.frame_time
        assert secs == timedelta(seconds=2)
        assert sub == 15

    def test_time_property(self):
        fs = FrameStamp(frame_number=60, frame_rate=30)
        assert fs.time == timedelta(seconds=2)

    def test_str(self):
        fs = FrameStamp(frame_number=75, frame_rate=30)
        assert str(fs) == '0:00:02;15'

    def test_zero_frame(self):
        fs = FrameStamp(frame_number=0, frame_rate=30)
        assert fs.time == timedelta(0)

    def test_invalid_frame_rate(self):
        with pytest.raises(ValueError, match='positive'):
            FrameStamp(frame_number=0, frame_rate=0)
        with pytest.raises(ValueError, match='positive'):
            FrameStamp(frame_number=0, frame_rate=-1)


class TestFrameStampComparison:
    def test_lt_same_rate(self):
        a = FrameStamp(10, 30)
        b = FrameStamp(20, 30)
        assert a < b
        assert not b < a

    def test_lt_different_rates(self):
        a = FrameStamp(30, 30)  # 1 second
        b = FrameStamp(25, 24)  # ~1.04 seconds
        assert a < b


class TestFrameStampArithmetic:
    def test_add_same_rate(self):
        a = FrameStamp(10, 30)
        b = FrameStamp(20, 30)
        result = a + b
        assert result.frame_number == 30
        assert result.frame_rate == 30

    def test_add_different_rates(self):
        a = FrameStamp(10, 30)
        b = FrameStamp(10, 24)
        result = a + b
        assert result.frame_rate == _lcm(30, 24)
        # 10 frames at 30fps = 1/3s, 10 frames at 24fps = 5/12s
        # LCM(30,24) = 120
        # a in LCM: (120/30)*10 = 40, b in LCM: (120/24)*10 = 50
        assert result.frame_number == 90

    def test_sub_same_rate(self):
        a = FrameStamp(30, 30)
        b = FrameStamp(10, 30)
        result = a - b
        assert result.frame_number == 20
        assert result.frame_rate == 30

    def test_sub_negative_result(self):
        a = FrameStamp(5, 30)
        b = FrameStamp(10, 30)
        result = a - b
        assert result.frame_number == -5


class TestLcm:
    def test_basic(self):
        assert _lcm(4, 6) == 12

    def test_same(self):
        assert _lcm(5, 5) == 5

    def test_coprime(self):
        assert _lcm(7, 11) == 77

    def test_zero_raises(self):
        with pytest.raises(ValueError, match='positive'):
            _lcm(0, 5)
        with pytest.raises(ValueError, match='positive'):
            _lcm(5, 0)
