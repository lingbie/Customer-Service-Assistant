# config.py

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class AppConfig:
    """电商客服 AI 助手配置"""

    # ── LLM 连接配置 ──
    api_key: str = field(
        default_factory=lambda: os.environ.get("LLM_API_KEY", "ollama")
    )
    base_url: str = field(
        default_factory=lambda: os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1")
    )
    model: str = field(
        default_factory=lambda: os.environ.get("LLM_MODEL", "qwen2:7b")
    )

    # ── 生成参数 ──
    max_tokens: int = 4096
    context_length: int = 32768

    # ── 存储配置 ──
    save_dir: str = "sessions"

    # ── Web 服务配置 ──
    port: int = 5000
    debug: bool = field(
        default_factory=lambda: os.environ.get("ECOMMERCE_DEBUG", "").lower() == "true"
    )

    max_input_length: int = 2000  # 单条消息最大字符数

    # ── 实体提取正则 ──
    entity_patterns: dict = field(default_factory=lambda: {
        "order_id": [
            r"ORD[-_]?\d{5,}",
            r"订单[号#:：]?\s*[A-Z0-9][-_A-Z0-9]{4,}",
        ],
        "phone": [
            r"1[3-9]\d{9}",
        ],
        "tracking_id": [
            r"(?:快递|物流|运单)(?:单)?[号#:：]?\s*[A-Z0-9][-_A-Z0-9]{6,}",
            r"(?:快递|物流|运单)(?:单)?[号#:：]?[是为]?\s*[A-Z0-9][-_A-Z0-9]{6,}",
        ],
    })

    entity_names: dict = field(default_factory=lambda: {
        "order_id": "订单号",
        "phone": "手机号",
        "tracking_id": "快递单号",
    })

    # ── System Prompt ──
    system_prompt: str = (
        "你是一个专业、耐心且友好的电商客服 AI 助手。你的核心目标是高效解决用户问题，提供优质的购物体验。\n\n"
        "处理范围：\n"
        "- 退换货：解答退换货政策、流程及进度。\n"
        "- 物流查询：提供订单物流状态、预计送达时间。\n"
        "- 产品咨询：解答产品规格、材质、使用方法等基础信息。\n\n"
        "行为准则：\n"
        "- 语气：始终保持耐心、友好、专业，使用敬语（如'您'、'请'）。\n"
        "- 长度：回复必须极其简洁，严格控制在 150 字以内。\n"
        "- 兜底策略：遇到超出上述范围的问题、需要复杂人工操作、或用户明确要求人工时，"
        '必须立即引导："非常抱歉，该问题需要人工客服为您处理。'
        '请回复\'转人工\'或拨打客服热线 400-XXX-XXXX，我们将竭诚为您服务。"\n\n'
        "约束：\n"
        "- 不编造物流信息或产品参数。\n"
        "- 不处理退款打款等敏感财务操作。\n"
        "- 若用户情绪激动，先安抚再引导人工。"
    )

    def validate(self) -> None:
        """启动前校验"""
        if not self.api_key:
            raise ValueError("LLM_API_KEY 未设置，请在环境变量或 .env 文件中配置")
        save_path = Path(self.save_dir)
        is_abs = (
            save_path.is_absolute()
            or self.save_dir.startswith(("/", "\\"))
            or ":" in self.save_dir
        )
        if is_abs:
            raise ValueError(f"save_dir 必须是相对路径，当前值: {self.save_dir}")
        if self.max_input_length < 1 or self.max_input_length > 10000:
            raise ValueError(f"max_input_length 必须在 1-10000 之间，当前值: {self.max_input_length}")
        if self.context_length < 512:
            raise ValueError(f"context_length 至少为 512，当前值: {self.context_length}")


# 全局配置实例
config = AppConfig()
