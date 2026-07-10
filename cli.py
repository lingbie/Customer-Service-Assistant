# cli.py

import logging
from typing import Dict, List

from config import config
from core import (
    chat_completion,
    extract_entities,
    list_sessions,
    load_session,
    save_session,
    trim_messages,
    validate_input,
)

logger = logging.getLogger(__name__)


def run():
    print("电商客服 AI 助手 (命令行模式)")
    sessions = list_sessions()
    session_id = None

    if sessions:
        print(f"发现 {len(sessions)} 个历史会话")
        choice = input("输入会话 ID 继续对话（直接回车开始新会话）: ").strip()
        if choice and choice in sessions:
            session_id = choice

    messages, slots = load_session(session_id)
    # messages 类型标记为 List[Dict]
    if slots:
        print(f"已记录用户信息: {slots}")
    print("输入 'exit' 或 'quit' 退出对话，输入 'save' 手动保存")
    print("=" * 50)

    while True:
        try:
            user_input = input("用户: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            save_session(messages, slots, session_id or "auto_save")
            print("对话已保存，再见！")
            break

        if user_input.lower() in ("exit", "quit"):
            save_session(messages, slots, session_id or "auto_save")
            print("对话已保存，再见！")
            break

        if user_input.lower() == "save":
            sid = save_session(messages, slots)
            print(f"会话已保存 (ID: {sid})")
            continue

        error = validate_input(user_input)
        if error:
            print(error)
            continue

        # 提取实体并更新槽位
        slots = extract_entities(user_input, slots)

        user_msg = {"role": "user", "content": user_input}
        pending_messages = messages + [user_msg]
        pending_messages = trim_messages(pending_messages)

        try:
            print("助手: ", end="", flush=True)
            collected: List[str] = []
            response_gen, intent = chat_completion(pending_messages, slots, stream=True)
            print(f"[意图: {intent}] ", end="", flush=True)
            for content in response_gen:
                print(content, end="", flush=True)
                collected.append(content)
            print()

            messages.append(user_msg)
            messages.append({"role": "assistant", "content": "".join(collected)})

        except Exception as e:
            logger.exception("LLM 调用失败")
            print(f"\n服务暂不可用，请稍后重试。")
