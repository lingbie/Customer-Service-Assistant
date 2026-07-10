# core.py

import json
import logging
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple

import httpx
from httpx import HTTPTransport

for key in ['http_proxy', 'https_proxy', 'ALL_PROXY', 'all_proxy', 'HTTP_PROXY', 'HTTPS_PROXY']:
    os.environ.pop(key, None)

from openai import OpenAI, APIError, APITimeoutError, APIConnectionError

from config import config, PROJECT_ROOT

logger = logging.getLogger(__name__)

# ── OpenAI 客户端（含超时控制） ──

transport = HTTPTransport(proxy=None)

client = OpenAI(
    api_key=config.api_key,
    base_url=config.base_url,
    timeout=30.0,
    http_client=httpx.Client(transport=transport),
)

# ── 重试配置 ──
MAX_RETRIES = 3
RETRY_BACKOFF_BASE = 1.0  # 秒
RETRYABLE_ERRORS = (APITimeoutError, APIConnectionError)

# ── Token 计数 ──

try:
    import tiktoken

    _enc = tiktoken.get_encoding("cl100k_base")

    def count_tokens(text: str) -> int:
        return len(_enc.encode(text))
except ImportError:

    def count_tokens(text: str) -> int:
        return max(1, len(text) // 4)


# ── 实体提取 ──

def extract_entities(text: str, slots: Dict[str, str]) -> Dict[str, str]:
    """从文本中提取关键实体（订单号、手机号、快递单号）"""
    updated = slots.copy()
    for key, patterns in config.entity_patterns.items():
        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                value = match.group(1) if match.lastindex else match.group()
                if key == "phone":
                    value = _mask_phone(value)
                updated[key] = value
                break
    return updated


def _mask_phone(phone: str) -> str:
    """手机号脱敏: 138****1234"""
    if len(phone) >= 11:
        return phone[:3] + "****" + phone[-4:]
    return phone[:3] + "****" if len(phone) >= 3 else "***"


def build_slots_message(slots: Dict[str, str]) -> Optional[Dict[str, str]]:
    """构建槽位信息消息，注入到对话中"""
    if not slots:
        return None
    lines = ["[已确认的用户信息]"]
    for key, value in slots.items():
        name = config.entity_names.get(key, key)
        lines.append(f"- {name}: {value}")
    return {"role": "system", "content": "\n".join(lines)}


# ── 消息裁剪 ──

def trim_messages(messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """按轮次裁剪消息，确保 user-assistant 成对保留"""
    if not messages:
        return []

    system_msg = messages[0]
    system_tokens = count_tokens(system_msg.get("content", ""))

    kept: List[Dict[str, str]] = []
    total = 0

    if system_tokens > config.context_length // 2:
        truncated_content = system_msg["content"][: config.context_length // 2 * 4]
        kept.append({"role": "system", "content": truncated_content})
        total = count_tokens(truncated_content)
        logger.warning("System prompt 过长 (%d tokens)，已截断", system_tokens)
    else:
        kept.append(system_msg)
        total = system_tokens

    # 从后往前收集完整的轮次
    rounds: List[Tuple[Dict, ...]] = []
    i = len(messages) - 1
    while i >= 1:
        if i >= 2 and messages[i]["role"] == "assistant" and messages[i - 1]["role"] == "user":
            pair_tokens = count_tokens(messages[i]["content"]) + count_tokens(messages[i - 1]["content"])
            if total + pair_tokens > config.context_length:
                break
            rounds.append((messages[i - 1], messages[i]))
            total += pair_tokens
            i -= 2
        elif messages[i]["role"] == "user":
            msg_tokens = count_tokens(messages[i]["content"])
            if total + msg_tokens <= config.context_length:
                rounds.append((messages[i],))
                total += msg_tokens
            i -= 1
        else:
            i -= 1

    for pair in reversed(rounds):
        kept.extend(pair)

    return kept


# ── Session 管理 ──


def _sanitize_session_id(session_id: str) -> str:
    """[FIXED] 清洗 session_id，防止路径穿越攻击

    仅允许字母、数字、下划线、短横线，长度限制 64 字符。
    """
    if not session_id:
        return ""
    sanitized = re.sub(r"[^a-zA-Z0-9_\-.]", "", session_id)
    sanitized = sanitized.replace("..", "").lstrip("/\\")
    if len(sanitized) > 64:
        sanitized = sanitized[:64]
    return sanitized


def _session_path(session_id: str) -> Path:
    """获取 session 文件的 Path 对象，经过安全清洗"""
    safe_id = _sanitize_session_id(session_id)
    if not safe_id:
        raise ValueError(f"无效的 session_id: {session_id!r}")
    save_dir = PROJECT_ROOT / config.save_dir
    full_path = (save_dir / f"{safe_id}.json").resolve()
    if save_dir.resolve() not in full_path.parents and full_path != save_dir.resolve():
        raise ValueError(
            f"非法的 session 路径: {session_id!r} 试图访问 save_dir 以外的文件"
        )
    return full_path


def load_session(session_id: Optional[str] = None) -> Tuple[List[Dict], Dict[str, str]]:
    """加载会话"""
    default = [{"role": "system", "content": config.system_prompt}], {}
    if session_id is None:
        return default
    try:
        path = _session_path(session_id)
    except ValueError:
        logger.warning("非法的 session_id: %s", session_id)
        return default
    if path.exists():
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            logger.error("会话文件损坏: %s — %s", path, e)
            return default
        if isinstance(data, list):
            return data, {}
        return data.get("messages", []), data.get("slots", {})
    return default


def save_session(
    messages: List[Dict],
    slots: Optional[Dict[str, str]] = None,
    session_id: Optional[str] = None,
) -> str:
    """保存会话"""
    save_dir = PROJECT_ROOT / config.save_dir
    save_dir.mkdir(parents=True, exist_ok=True)
    if session_id is None:
        session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
    data = {"messages": messages, "slots": slots or {}}
    path = _session_path(session_id)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    return session_id


def list_sessions() -> List[str]:
    """列出所有会话"""
    save_dir = PROJECT_ROOT / config.save_dir
    if not save_dir.exists():
        return []
    return sorted([f.stem for f in save_dir.glob("*.json") if f.stem])


def delete_session(session_id: str) -> bool:
    """删除指定会话文件

    Args:
        session_id: 会话 ID

    Returns:
        True 表示删除成功，False 表示文件不存在

    Raises:
        ValueError: session_id 非法
    """
    path = _session_path(session_id)
    if path.exists():
        path.unlink()
        logger.info("已删除会话: %s", session_id)
        return True
    return False


def get_session_title(messages: List[Dict]) -> str:
    """从消息中提取会话标题"""
    for m in messages:
        if m["role"] == "user":
            content = m["content"]
            # [FIXED] 去除 HTML 标签，防止 XSS（web 端 innerHTML 使用）
            clean = re.sub(r"<[^>]*>", "", content)
            return clean[:30] + "..." if len(clean) > 30 else clean
    return "新对话"


# ── LLM 调用 ──


def _get_last_user_message(messages: List[Dict]) -> Optional[str]:
    """获取最后一条用户消息的内容"""
    for msg in reversed(messages):
        if msg.get("role") == "user":
            return msg.get("content", "")
    return None


def chat_completion(
    messages: List[Dict],
    slots: Dict[str, str],
    stream: bool = True,
) -> Tuple[Any, str]:
    """调用 LLM，支持流式和非流式，集成 RAG 知识库检索和意图路由

    Returns:
        (response, intent): stream=True 时 response 为 generator，否则为字符串；
                            intent 为识别出的意图类别
    """
    from router import classify_intent, is_direct_response_intent, get_human_transfer_response

    # 意图识别
    user_query = _get_last_user_message(messages)
    intent = classify_intent(user_query or "")

    # 直接回复意图（如转人工），跳过 LLM 调用
    if is_direct_response_intent(intent):
        response_text = get_human_transfer_response()
        if stream:
            def _direct_gen():
                yield response_text
            return _direct_gen(), intent
        return response_text, intent

    # 构建消息（注入槽位信息）
    messages_for_llm = messages.copy()
    slots_msg = build_slots_message(slots)
    if slots_msg:
        messages_for_llm.insert(1, slots_msg)

    # RAG 检索：从知识库获取相关信息
    from rag import retrieve_context
    if user_query:
        rag_context = retrieve_context(user_query)
        if rag_context:
            rag_msg = {
                "role": "system",
                "content": (
                    "以下是来自知识库的参考信息，请优先基于这些信息准确回答用户问题。"
                    "如果参考信息不足以回答，再结合你自身的知识补充：\n\n"
                    + rag_context
                ),
            }
            # 插入到 system prompt 之后、槽位信息之前
            insert_pos = 2 if slots_msg else 1
            messages_for_llm.insert(insert_pos, rag_msg)

    if stream:
        return _stream_response(messages_for_llm), intent
    else:
        return _sync_response(messages_for_llm), intent


def _sync_response(messages: List[Dict]) -> str:
    """非流式调用（含重试机制）"""
    last_error = None
    for attempt in range(MAX_RETRIES):
        try:
            response = client.chat.completions.create(
                model=config.model,
                messages=messages,
                max_tokens=config.max_tokens,
                stream=False,
            )
            return response.choices[0].message.content or ""
        except RETRYABLE_ERRORS as e:
            last_error = e
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("LLM 调用失败 (attempt %d/%d): %s, %0.1fs 后重试",
                           attempt + 1, MAX_RETRIES, type(e).__name__, wait)
            time.sleep(wait)
        except APIError:
            raise  # 4xx 等不可重试错误直接抛出
    raise last_error  # type: ignore


def _stream_response(messages: List[Dict]) -> Generator[str, None, None]:
    """流式调用生成器（含重试机制）"""
    last_error = None
    for attempt in range(MAX_RETRIES):
        try:
            stream = client.chat.completions.create(
                model=config.model,
                messages=messages,
                max_tokens=config.max_tokens,
                stream=True,
            )
            for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
            return  # 成功完成，直接返回
        except RETRYABLE_ERRORS as e:
            last_error = e
            wait = RETRY_BACKOFF_BASE * (2 ** attempt)
            logger.warning("LLM 流式调用失败 (attempt %d/%d): %s, %0.1fs 后重试",
                           attempt + 1, MAX_RETRIES, type(e).__name__, wait)
            time.sleep(wait)
        except APIError:
            raise
    raise last_error  # type: ignore


def validate_input(text: str) -> Optional[str]:
    """校验用户输入，返回错误信息或 None"""
    if not text or not text.strip():
        return "消息不能为空"
    if len(text) > config.max_input_length:
        return f"消息过长，请控制在 {config.max_input_length} 字以内"
    return None
