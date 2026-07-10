# conftest.py
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest

@pytest.fixture
def sample_messages():
    """示例对话消息列表"""
    return [
        {"role": "system", "content": "你是客服助手"},
        {"role": "user", "content": "你好"},
        {"role": "assistant", "content": "您好！有什么可以帮您？"},
        {"role": "user", "content": "我想退货"},
        {"role": "assistant", "content": "好的，请提供您的订单号。"},
    ]
