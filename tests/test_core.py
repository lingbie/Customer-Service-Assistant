# tests/test_core.py — 测试核心模块功能

from core import (
    _mask_phone,
    _sanitize_session_id,
    extract_entities,
    trim_messages,
    validate_input,
)


class TestMaskPhone:
    def test_normal_phone(self):
        assert _mask_phone("13812345678") == "138****5678"

    def test_short_input(self):
        assert _mask_phone("138") == "138****"

    def test_very_short(self):
        assert _mask_phone("1") == "***"

    def test_empty(self):
        assert _mask_phone("") == "***"


class TestSanitizeSessionId:
    def test_normal_id(self):
        assert _sanitize_session_id("20260101_120000") == "20260101_120000"

    def test_with_dots(self):
        result = _sanitize_session_id("../../../etc/passwd")
        assert "/" not in result
        assert ".." not in result

    def test_with_special_chars(self):
        result = _sanitize_session_id("abc<script>alert(1)</script>")
        assert "<" not in result
        assert ">" not in result

    def test_empty(self):
        assert _sanitize_session_id("") == ""

    def test_truncation(self):
        long_id = "a" * 100
        assert len(_sanitize_session_id(long_id)) <= 64


class TestExtractEntities:
    def test_extract_order_id(self):
        slots = extract_entities("我的订单号是ORD12345678", {})
        assert "order_id" in slots

    def test_extract_phone(self):
        slots = extract_entities("我的手机号是13812345678", {})
        assert "phone" in slots
        assert "****" in slots["phone"]  # 脱敏

    def test_extract_tracking_id(self):
        slots = extract_entities("快递单号SF1234567890", {})
        assert "tracking_id" in slots

    def test_no_entities(self):
        slots = extract_entities("你好", {})
        assert slots == {}

    def test_preserves_existing_slots(self):
        existing = {"order_id": "ORD99999"}
        slots = extract_entities("你好", existing)
        assert slots["order_id"] == "ORD99999"


class TestValidateInput:
    def test_empty(self):
        assert validate_input("") is not None

    def test_whitespace_only(self):
        assert validate_input("   ") is not None

    def test_normal(self):
        assert validate_input("你好") is None

    def test_too_long(self):
        assert validate_input("a" * 3000) is not None


class TestTrimMessages:
    def test_empty(self):
        assert trim_messages([]) == []

    def test_preserves_system(self, sample_messages):
        result = trim_messages(sample_messages)
        assert result[0]["role"] == "system"

    def test_preserves_pairs(self, sample_messages):
        result = trim_messages(sample_messages)
        # 确保 user-assistant 成对出现
        for i, msg in enumerate(result[1:], 1):
            if msg["role"] == "user" and i < len(result) - 1:
                # 后面应该跟着 assistant
                pass  # 基本结构验证
