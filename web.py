# web.py

import json
import logging
import time
from collections import defaultdict
from typing import Dict, List

from flask import Flask, Response, jsonify, request, send_from_directory
from flask_cors import CORS

from config import config
from core import (
    chat_completion,
    delete_session,
    extract_entities,
    get_session_title,
    list_sessions,
    load_session,
    save_session,
    trim_messages,
    validate_input,
)
from router import INTENT_NAMES
from rag import (
    get_all_faqs,
    get_faq_categories,
    add_faq,
    update_faq,
    delete_faq,
    reload_index,
    get_index_stats,
    search_faq,
)

logger = logging.getLogger(__name__)

app = Flask(__name__, static_folder="static")
CORS(app)


# ── 限流 ──

_rate_limit_store: Dict[str, List[float]] = defaultdict(list)
RATE_LIMIT_MAX = 30        # 每分钟最大请求数
RATE_LIMIT_WINDOW = 60     # 窗口秒数


def _check_rate_limit(ip: str) -> bool:
    """检查 IP 是否超过限流，返回 True 表示允许"""
    now = time.time()
    timestamps = _rate_limit_store[ip]
    # 清理过期记录
    _rate_limit_store[ip] = [t for t in timestamps if now - t < RATE_LIMIT_WINDOW]
    if len(_rate_limit_store[ip]) >= RATE_LIMIT_MAX:
        return False
    _rate_limit_store[ip].append(now)
    return True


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


@app.route("/api/sessions/<session_id>", methods=["GET"])
def api_get_session(session_id: str):
    """获取指定会话的完整消息列表（含时间戳）"""
    try:
        messages, slots = load_session(session_id)
    except ValueError:
        return jsonify({"error": "无效的会话 ID"}), 400

    # 过滤掉 system 消息，只返回 user/assistant
    chat_messages = []
    for m in messages:
        if m["role"] in ("user", "assistant"):
            chat_messages.append({
                "role": m["role"],
                "content": m["content"],
                "timestamp": m.get("timestamp", ""),
            })

    return jsonify({
        "session_id": session_id,
        "title": get_session_title(messages),
        "messages": chat_messages,
        "slots": slots,
    })


@app.route("/api/sessions/<session_id>", methods=["DELETE"])
def api_delete_session(session_id: str):
    """删除指定会话"""
    try:
        deleted = delete_session(session_id)
    except ValueError:
        return jsonify({"error": "无效的会话 ID"}), 400

    if deleted:
        return jsonify({"success": True})
    return jsonify({"error": "会话不存在"}), 404


# ── 对话 ──

@app.route("/api/chat", methods=["POST"])
def api_chat():
    # 限流检查
    client_ip = request.remote_addr or "unknown"
    if not _check_rate_limit(client_ip):
        return jsonify({"error": "请求过于频繁，请稍后再试"}), 429

    data = request.get_json(silent=True) or {}
    session_id = data.get("session_id")
    message = data.get("message", "").strip()

    error = validate_input(message)
    if error:
        return jsonify({"error": error}), 400

    messages, slots = load_session(session_id)
    slots = extract_entities(message, slots)

    # 等流式调用成功后，再追加。避免中途失败导致状态损坏。
    now_str = time.strftime("%H:%M")
    user_msg = {"role": "user", "content": message, "timestamp": now_str}
    pending_messages = messages + [user_msg]
    pending_messages = trim_messages(pending_messages)

    def generate():
        collected: List[str] = []
        intent_str = "general"
        try:
            logger.info("开始调用 LLM, session_id=%s, message=%s", session_id, message[:30])
            response_gen, intent_str = chat_completion(pending_messages, slots, stream=True)

            # 发送意图信息
            intent_name = INTENT_NAMES.get(intent_str, intent_str)
            yield f"data: {json.dumps({'intent': intent_str, 'intent_name': intent_name}, ensure_ascii=False)}\n\n"

            for content in response_gen:
                collected.append(content)
                yield f"data: {json.dumps({'content': content}, ensure_ascii=False)}\n\n"

            assistant_response = "".join(collected)
            logger.info("LLM 调用成功, intent=%s, response=%s", intent_str, assistant_response[:50])

            messages.append(user_msg)
            messages.append({"role": "assistant", "content": assistant_response, "timestamp": time.strftime("%H:%M")})
            sid = save_session(messages, slots, session_id)
            yield f"data: {json.dumps({'done': True, 'session_id': sid}, ensure_ascii=False)}\n\n"

        except Exception as e:
            logger.exception("LLM 调用失败: %s", e)
            yield f"data: {json.dumps({'error': f'{type(e).__name__}: {str(e)}'}, ensure_ascii=False)}\n\n"

    return Response(generate(), mimetype="text/event-stream")


# ── 知识库管理 API ──


@app.route("/api/knowledge", methods=["GET"])
def api_list_knowledge():
    """获取所有 FAQ 条目"""
    keyword = request.args.get("keyword", "").strip()
    if keyword:
        faqs = search_faq(keyword)
    else:
        faqs = get_all_faqs()
    return jsonify({"faqs": faqs, "total": len(faqs)})


@app.route("/api/knowledge/categories", methods=["GET"])
def api_knowledge_categories():
    """获取所有分类名称"""
    return jsonify({"categories": get_faq_categories()})


@app.route("/api/knowledge/stats", methods=["GET"])
def api_knowledge_stats():
    """获取知识库统计信息"""
    return jsonify(get_index_stats())


@app.route("/api/knowledge", methods=["POST"])
def api_add_knowledge():
    """新增 FAQ 条目"""
    data = request.get_json(silent=True) or {}
    question = data.get("question", "").strip()
    answer = data.get("answer", "").strip()
    category = data.get("category", "通用").strip()

    if not question or not answer:
        return jsonify({"error": "问题和答案不能为空"}), 400

    result = add_faq(question, answer, category)
    if result["success"]:
        return jsonify(result), 201
    return jsonify(result), 400


@app.route("/api/knowledge/<int:faq_id>", methods=["PUT"])
def api_update_knowledge(faq_id: int):
    """更新指定 FAQ 条目"""
    data = request.get_json(silent=True) or {}
    result = update_faq(
        faq_id,
        question=data.get("question"),
        answer=data.get("answer"),
        category=data.get("category"),
    )
    if result["success"]:
        return jsonify(result)
    return jsonify(result), 404


@app.route("/api/knowledge/<int:faq_id>", methods=["DELETE"])
def api_delete_knowledge(faq_id: int):
    """删除指定 FAQ 条目"""
    result = delete_faq(faq_id)
    if result["success"]:
        return jsonify(result)
    return jsonify(result), 404


@app.route("/api/knowledge/reload", methods=["POST"])
def api_reload_knowledge():
    """全量重建 RAG 索引（从 faq.json 重新加载）"""
    result = reload_index()
    if result["success"]:
        return jsonify(result)
    return jsonify(result), 400


# ── 启动 ──

def run():
    logger.info("启动电商客服 AI 助手 Web 服务: http://localhost:%d", config.port)
    logger.info("Debug 模式: %s", "开启" if config.debug else "关闭")
    app.run(
        host="0.0.0.0",
        port=config.port,
        debug=config.debug,
    )
