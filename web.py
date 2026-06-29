# web.py

import json
import logging
from typing import Dict, List

from flask import Flask, Response, jsonify, request, send_from_directory
from flask_cors import CORS

from config import config
from core import (
    chat_completion,
    extract_entities,
    get_session_title,
    list_sessions,
    load_session,
    save_session,
    trim_messages,
    validate_input,
)

logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder="static")
CORS(app)


@app.route("/")
def index():
    return send_from_directory("static", "index.html")


# ── 会话列表 ──

@app.route("/api/sessions", methods=["GET"])
def api_list_sessions():
    sessions = list_sessions()
    result: List[Dict] = []
    for sid in sessions:
        try:
            msgs, slots = load_session(sid)
        except Exception:
            logger.exception("加载会话失败: %s", sid)
            continue
        result.append({
            "id": sid,
            "title": get_session_title(msgs),
            "count": len([m for m in msgs if m["role"] in ("user", "assistant")]),
        })
    return jsonify(result)


@app.route("/api/sessions", methods=["POST"])
def api_create_session():
    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")
    messages, slots = load_session(session_id)
    if session_id is None:
        session_id = save_session(messages, slots)
    return jsonify({"session_id": session_id, "title": get_session_title(messages)})


# ── 对话 ──

@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")
    message = data.get("message", "").strip()

    error = validate_input(message)
    if error:
        return jsonify({"error": error}), 400

    messages, slots = load_session(session_id)
    slots = extract_entities(message, slots)

    # 等流式调用成功后，再追加。避免中途失败导致状态损坏。
    user_msg = {"role": "user", "content": message}
    pending_messages = messages + [user_msg]
    pending_messages = trim_messages(pending_messages)

    def generate():
        collected: List[str] = []
        try:
            logger.info("开始调用 LLM, session_id=%s, message=%s", session_id, message[:30])
            for content in chat_completion(pending_messages, slots, stream=True):
                collected.append(content)
                yield f"data: {json.dumps({'content': content}, ensure_ascii=False)}\n\n"

            assistant_response = "".join(collected)
            logger.info("LLM 调用成功, response=%s", assistant_response[:50])

            messages.append(user_msg)
            messages.append({"role": "assistant", "content": assistant_response})
            sid = save_session(messages, slots, session_id)
            yield f"data: {json.dumps({'done': True, 'session_id': sid}, ensure_ascii=False)}\n\n"

        except Exception as e:
            logger.exception("LLM 调用失败: %s", e)
            import traceback
            yield f"data: {json.dumps({'error': f'{type(e).__name__}: {str(e)}'}, ensure_ascii=False)}\n\n"

    return Response(generate(), mimetype="text/event-stream")


# ── 启动 ──

def run():
    logger.info("启动电商客服 AI 助手 Web 服务: http://localhost:%d", config.port)
    logger.info("Debug 模式: %s", "开启" if config.debug else "关闭")
    app.run(
        host="0.0.0.0",
        port=config.port,
        debug=config.debug,
    )
