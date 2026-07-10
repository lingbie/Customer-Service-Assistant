# rag.py — RAG 检索增强生成模块（基于 LlamaIndex，支持热更新）

import hashlib
import json
import logging
import os
import threading
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from config import config, PROJECT_ROOT

logger = logging.getLogger(__name__)

# ── 模块级状态 ──
_retriever = None
_embedding_model = None
_collection = None
_lock = threading.Lock()  # 保护并发写入


def init_rag() -> None:
    """启动时初始化 RAG 索引

    - 配置硅基流动 OpenAIEmbedding
    - 连接 ChromaDB 持久化存储
    - 首次启动自动构建索引，后续直接加载
    """
    global _retriever, _embedding_model, _collection

    if not config.rag_enabled:
        logger.info("RAG 已禁用，跳过初始化")
        return

    try:
        import chromadb
        from llama_index.core import Settings, VectorStoreIndex
        from llama_index.embeddings.openai import OpenAIEmbedding
        from llama_index.vector_stores.chroma import ChromaVectorStore
    except ImportError as e:
        logger.warning("RAG 依赖缺失 (%s)，RAG 功能已禁用。请安装: pip install llama-index llama-index-vector-stores-chroma llama-index-embeddings-openai chromadb", e)
        config.rag_enabled = False
        return

    # 1. 配置 Embedding（硅基流动 OpenAI 兼容接口）
    embed_model = OpenAIEmbedding(
        api_key=config.embedding_api_key,
        api_base=config.embedding_base_url,
        model_name=config.embedding_model,
        embed_batch_size=10,
    )
    _embedding_model = embed_model
    Settings.embed_model = embed_model
    Settings.llm = None

    # 2. 连接 ChromaDB 持久化存储
    chroma_dir = PROJECT_ROOT / config.chroma_dir
    chroma_dir.mkdir(parents=True, exist_ok=True)
    chroma_client = chromadb.PersistentClient(path=str(chroma_dir))
    collection = chroma_client.get_or_create_collection(
        name="ecommerce_faq",
        metadata={"hnsw:space": "cosine"},
    )
    _collection = collection
    vector_store = ChromaVectorStore(chroma_collection=collection)

    # 3. 智能索引：检测 faq.json 变化，按需更新
    faq_data = _load_faq_raw()
    if not faq_data:
        logger.warning("知识库为空，RAG 功能无数据可用")
        config.rag_enabled = False
        return

    current_hash = _compute_faq_hash(faq_data)
    stored_hash = collection.metadata.get("faq_hash", "") if collection.metadata else ""

    if collection.count() == 0:
        # 首次构建
        logger.info("ChromaDB 为空，正在从知识库构建索引...")
        _build_index_full(collection, embed_model, faq_data)
        _update_collection_hash(collection, current_hash)
    elif stored_hash != current_hash:
        # faq.json 有变化，增量同步
        logger.info("检测到知识库变更，正在同步索引...")
        _sync_index(collection, embed_model, faq_data)
        _update_collection_hash(collection, current_hash)
    else:
        logger.info("知识库索引无变化 (%d 条)，直接加载", collection.count())

    index = VectorStoreIndex.from_vector_store(vector_store)
    _retriever = index.as_retriever(similarity_top_k=config.rag_top_k)
    logger.info("RAG 初始化完成，top_k=%d", config.rag_top_k)


# ── FAQ 数据读写 ──

def _faq_path() -> Path:
    return Path(config.knowledge_dir) / "faq.json"


def _load_faq_raw() -> List[Dict]:
    """加载 faq.json 原始数据"""
    faq_path = _faq_path()
    if not faq_path.exists():
        logger.error("知识库文件不存在: %s", faq_path)
        return []
    try:
        with open(faq_path, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.error("读取知识库文件失败: %s", e)
        return []


def _save_faq_raw(data: List[Dict]) -> None:
    """保存 faq.json"""
    faq_path = _faq_path()
    faq_path.parent.mkdir(parents=True, exist_ok=True)
    with open(faq_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _make_doc_id(item: Dict) -> str:
    """根据内容生成稳定的文档 ID"""
    key = f"{item.get('question', '')}||{item.get('answer', '')}||{item.get('category', '')}"
    return "faq_" + hashlib.md5(key.encode()).hexdigest()[:12]


def _compute_faq_hash(data: List[Dict]) -> str:
    """计算整个 FAQ 数据的哈希，用于变更检测"""
    content = json.dumps(data, ensure_ascii=False, sort_keys=True)
    return hashlib.md5(content.encode()).hexdigest()


def _update_collection_hash(collection, hash_val: str) -> None:
    """更新 collection 的 metadata 中的哈希值"""
    try:
        import chromadb
        # ChromaDB 不支持直接修改 metadata，通过更新方式写入
        existing_meta = collection.metadata or {}
        existing_meta["faq_hash"] = hash_val
        collection.modify(metadata=existing_meta)
    except Exception as e:
        logger.warning("更新 collection hash 失败: %s", e)


def _build_index_full(collection, embed_model, faq_data: List[Dict]) -> None:
    """全量构建索引"""
    texts = []
    metadatas = []
    ids = []
    for item in faq_data:
        doc_id = _make_doc_id(item)
        text = f"问题: {item['question']}\n回答: {item['answer']}"
        texts.append(text)
        metadatas.append({
            "category": item.get("category", "通用"),
            "question": item.get("question", ""),
        })
        ids.append(doc_id)

    if not texts:
        return

    embeddings = embed_model.get_text_embedding_batch(texts, show_progress=True)
    collection.add(ids=ids, embeddings=embeddings, documents=texts, metadatas=metadatas)
    logger.info("知识库索引构建完成，共 %d 条文档", len(texts))


def _sync_index(collection, embed_model, faq_data: List[Dict]) -> None:
    """增量同步：对比 faq.json 与 ChromaDB，增删改差异条目"""
    # 计算期望的文档集合
    expected_ids = {}
    expected_texts = {}
    expected_metas = {}
    for item in faq_data:
        doc_id = _make_doc_id(item)
        text = f"问题: {item['question']}\n回答: {item['answer']}"
        expected_ids[doc_id] = True
        expected_texts[doc_id] = text
        expected_metas[doc_id] = {
            "category": item.get("category", "通用"),
            "question": item.get("question", ""),
        }

    # 获取已有文档 ID
    try:
        existing = collection.get()
        existing_ids = set(existing["ids"]) if existing["ids"] else set()
    except Exception:
        existing_ids = set()

    # 需要新增的
    to_add_ids = [did for did in expected_ids if did not in existing_ids]
    # 需要删除的
    to_del_ids = [did for did in existing_ids if did not in expected_ids]

    if to_add_ids:
        texts = [expected_texts[did] for did in to_add_ids]
        metadatas = [expected_metas[did] for did in to_add_ids]
        embeddings = embed_model.get_text_embedding_batch(texts, show_progress=True)
        collection.add(ids=to_add_ids, embeddings=embeddings, documents=texts, metadatas=metadatas)
        logger.info("增量新增 %d 条文档", len(to_add_ids))

    if to_del_ids:
        collection.delete(ids=to_del_ids)
        logger.info("增量删除 %d 条文档", len(to_del_ids))

    logger.info("知识库同步完成，当前共 %d 条文档", collection.count())


# ── 热更新 API（供 web.py 调用） ──


def get_all_faqs() -> List[Dict]:
    """获取所有 FAQ 条目（含索引号）"""
    data = _load_faq_raw()
    result = []
    for i, item in enumerate(data):
        result.append({
            "id": i,
            "category": item.get("category", "通用"),
            "question": item.get("question", ""),
            "answer": item.get("answer", ""),
        })
    return result


def get_faq_categories() -> List[str]:
    """获取所有分类名称"""
    data = _load_faq_raw()
    cats = set()
    for item in data:
        cats.add(item.get("category", "通用"))
    return sorted(cats)


def add_faq(question: str, answer: str, category: str = "通用") -> Dict:
    """新增一条 FAQ 并热更新索引

    Returns:
        {"success": True, "id": 新条目索引号} 或 {"success": False, "error": "..."}
    """
    global _retriever

    if not question.strip() or not answer.strip():
        return {"success": False, "error": "问题和答案不能为空"}

    with _lock:
        data = _load_faq_raw()
        new_item = {"category": category, "question": question.strip(), "answer": answer.strip()}
        data.append(new_item)
        _save_faq_raw(data)

        # 增量更新 ChromaDB
        if config.rag_enabled and _collection and _embedding_model:
            doc_id = _make_doc_id(new_item)
            text = f"问题: {new_item['question']}\n回答: {new_item['answer']}"
            embedding = _embedding_model.get_text_embedding_batch([text])
            _collection.add(
                ids=[doc_id],
                embeddings=embedding,
                documents=[text],
                metadatas=[{"category": category, "question": question.strip()}],
            )
            _update_collection_hash(_collection, _compute_faq_hash(data))
            _rebuild_retriever()
            logger.info("热更新: 新增 FAQ #%d [%s] %s", len(data) - 1, category, question[:30])

    return {"success": True, "id": len(data) - 1}


def update_faq(faq_id: int, question: Optional[str] = None,
               answer: Optional[str] = None, category: Optional[str] = None) -> Dict:
    """更新指定 FAQ 条目并热更新索引"""
    global _retriever

    with _lock:
        data = _load_faq_raw()
        if faq_id < 0 or faq_id >= len(data):
            return {"success": False, "error": f"FAQ ID {faq_id} 不存在（共 {len(data)} 条）"}

        old_item = data[faq_id]
        old_doc_id = _make_doc_id(old_item)

        # 更新字段
        if question is not None and question.strip():
            old_item["question"] = question.strip()
        if answer is not None and answer.strip():
            old_item["answer"] = answer.strip()
        if category is not None and category.strip():
            old_item["category"] = category.strip()

        data[faq_id] = old_item
        _save_faq_raw(data)

        # 更新 ChromaDB：先删旧、再加新
        if config.rag_enabled and _collection and _embedding_model:
            try:
                _collection.delete(ids=[old_doc_id])
            except Exception:
                pass  # 旧 ID 可能不存在，忽略

            new_doc_id = _make_doc_id(old_item)
            text = f"问题: {old_item['question']}\n回答: {old_item['answer']}"
            embedding = _embedding_model.get_text_embedding_batch([text])
            _collection.add(
                ids=[new_doc_id],
                embeddings=embedding,
                documents=[text],
                metadatas=[{"category": old_item["category"], "question": old_item["question"]}],
            )
            _update_collection_hash(_collection, _compute_faq_hash(data))
            _rebuild_retriever()
            logger.info("热更新: 修改 FAQ #%d [%s] %s", faq_id, old_item["category"], old_item["question"][:30])

    return {"success": True, "id": faq_id}


def delete_faq(faq_id: int) -> Dict:
    """删除指定 FAQ 条目并热更新索引"""
    global _retriever

    with _lock:
        data = _load_faq_raw()
        if faq_id < 0 or faq_id >= len(data):
            return {"success": False, "error": f"FAQ ID {faq_id} 不存在（共 {len(data)} 条）"}

        removed = data.pop(faq_id)
        _save_faq_raw(data)

        # 从 ChromaDB 删除
        if config.rag_enabled and _collection and _embedding_model:
            doc_id = _make_doc_id(removed)
            try:
                _collection.delete(ids=[doc_id])
            except Exception:
                pass
            _update_collection_hash(_collection, _compute_faq_hash(data))
            _rebuild_retriever()
            logger.info("热更新: 删除 FAQ #%d [%s] %s", faq_id, removed.get("category"), removed.get("question", "")[:30])

    return {"success": True, "deleted": removed}


def reload_index() -> Dict:
    """全量重建索引（从 faq.json 重新加载）

    适用于直接修改了 faq.json 文件的场景。
    """
    global _retriever, _collection

    if not config.rag_enabled:
        return {"success": False, "error": "RAG 功能未启用"}

    with _lock:
        faq_data = _load_faq_raw()
        if not faq_data:
            return {"success": False, "error": "知识库为空"}

        if _collection and _embedding_model:
            # 清空现有数据
            try:
                existing = _collection.get()
                if existing["ids"]:
                    _collection.delete(ids=existing["ids"])
            except Exception:
                pass

            # 全量重建
            _build_index_full(_collection, _embedding_model, faq_data)
            current_hash = _compute_faq_hash(faq_data)
            _update_collection_hash(_collection, current_hash)

            # 重建 retriever
            _rebuild_retriever()

        return {
            "success": True,
            "count": len(faq_data),
            "message": f"索引重建完成，共 {len(faq_data)} 条知识",
        }


def get_index_stats() -> Dict:
    """获取知识库索引统计信息"""
    faq_data = _load_faq_raw()
    categories = {}
    for item in faq_data:
        cat = item.get("category", "通用")
        categories[cat] = categories.get(cat, 0) + 1

    return {
        "total_faqs": len(faq_data),
        "categories": categories,
        "category_count": len(categories),
        "rag_enabled": config.rag_enabled,
        "index_count": _collection.count() if _collection else 0,
        "embedding_model": config.embedding_model,
        "top_k": config.rag_top_k,
    }


def search_faq(keyword: str) -> List[Dict]:
    """按关键词搜索 FAQ（在 JSON 数据中搜索，不走向量）"""
    if not keyword.strip():
        return []
    keyword = keyword.lower()
    data = _load_faq_raw()
    results = []
    for i, item in enumerate(data):
        if (keyword in item.get("question", "").lower() or
                keyword in item.get("answer", "").lower() or
                keyword in item.get("category", "").lower()):
            results.append({
                "id": i,
                "category": item.get("category", "通用"),
                "question": item.get("question", ""),
                "answer": item.get("answer", ""),
            })
    return results


# ── 内部辅助 ──


def _rebuild_retriever() -> None:
    """重建 retriever（在索引变更后调用）"""
    global _retriever
    try:
        from llama_index.core import VectorStoreIndex
        from llama_index.vector_stores.chroma import ChromaVectorStore
        vector_store = ChromaVectorStore(chroma_collection=_collection)
        index = VectorStoreIndex.from_vector_store(vector_store)
        _retriever = index.as_retriever(similarity_top_k=config.rag_top_k)
    except Exception as e:
        logger.error("重建 retriever 失败: %s", e)


# ── 检索（保持原有接口） ──


def retrieve_context(query: str) -> str:
    """检索与用户问题相关的知识库内容"""
    global _retriever

    if not config.rag_enabled or _retriever is None:
        return ""

    try:
        nodes = _retriever.retrieve(query)
    except Exception as e:
        logger.warning("RAG 检索失败: %s，回退到无 RAG 模式", e)
        return ""

    if not nodes:
        return ""

    parts = []
    for i, node in enumerate(nodes, 1):
        score = node.score
        text = node.node.text
        category = node.node.metadata.get("category", "通用")
        parts.append(f"[知识{i}] (分类: {category}, 相关度: {score:.2f})\n{text}")

    context = "\n\n".join(parts)
    logger.info("RAG 检索到 %d 条相关知识 (query=%s)", len(nodes), query[:30])
    return context


def get_retriever():
    """获取 retriever 实例（供外部测试使用）"""
    return _retriever


# ── 兼容旧接口（内部已不再使用） ──

def _load_faq_documents():
    """[已废弃] 保留兼容，请使用 get_all_faqs()"""
    from llama_index.core import Document
    data = _load_faq_raw()
    documents = []
    for item in data:
        text = f"问题: {item.get('question', '')}\n回答: {item.get('answer', '')}"
        doc = Document(
            text=text,
            metadata={
                "category": item.get("category", "通用"),
                "question": item.get("question", ""),
            },
        )
        documents.append(doc)
    return documents
# rag.py — RAG 检索增强生成模块（基于 LlamaIndex）

import json
import logging
import os
from pathlib import Path
from typing import List, Optional

from config import config, PROJECT_ROOT

logger = logging.getLogger(__name__)

# ── 模块级状态 ──
_retriever = None


def init_rag() -> None:
    """启动时初始化 RAG 索引

    - 配置硅基流动 OpenAIEmbedding
    - 连接 ChromaDB 持久化存储
    - 首次启动自动构建索引，后续直接加载
    """
    global _retriever

    if not config.rag_enabled:
        logger.info("RAG 已禁用，跳过初始化")
        return

    try:
        import chromadb
        from llama_index.core import Document, Settings, VectorStoreIndex
        from llama_index.embeddings.openai import OpenAIEmbedding
        from llama_index.vector_stores.chroma import ChromaVectorStore
    except ImportError as e:
        logger.warning("RAG 依赖缺失 (%s)，RAG 功能已禁用。请安装: pip install llama-index llama-index-vector-stores-chroma llama-index-embeddings-openai chromadb", e)
        config.rag_enabled = False
        return

    # 1. 配置 Embedding（硅基流动 OpenAI 兼容接口）
    embed_model = OpenAIEmbedding(
        api_key=config.embedding_api_key,
        api_base=config.embedding_base_url,
        model_name=config.embedding_model,
        # bge-m3 输出 1024 维向量
        embed_batch_size=10,
    )
    Settings.embed_model = embed_model
    # 禁用 LlamaIndex 默认的 LLM 调用（我们用自己的 LLM）
    Settings.llm = None

    # 2. 连接 ChromaDB 持久化存储（始终相对于项目根目录）
    chroma_dir = PROJECT_ROOT / config.chroma_dir
    chroma_dir.mkdir(parents=True, exist_ok=True)
    chroma_client = chromadb.PersistentClient(path=str(chroma_dir))
    collection = chroma_client.get_or_create_collection(
        name="ecommerce_faq",
        metadata={"hnsw:space": "cosine"},
    )
    vector_store = ChromaVectorStore(chroma_collection=collection)

    # 3. 首次构建 or 加载已有索引
    if collection.count() == 0:
        logger.info("ChromaDB 为空，正在从知识库构建索引...")
        docs = _load_faq_documents()
        if not docs:
            logger.warning("知识库为空，RAG 功能无数据可用")
            config.rag_enabled = False
            return

        # 手动计算 Embedding 并写入 ChromaDB（确保数据可靠持久化）
        texts = [d.text for d in docs]
        metadatas = [d.metadata for d in docs]
        ids = [f"faq_{i}" for i in range(len(docs))]

        embeddings = embed_model.get_text_embedding_batch(texts, show_progress=True)
        collection.add(ids=ids, embeddings=embeddings, documents=texts, metadatas=metadatas)
        logger.info("知识库索引构建完成，共 %d 条文档", collection.count())

        index = VectorStoreIndex.from_vector_store(vector_store)
    else:
        logger.info("检测到已有知识库索引 (%d 条)，直接加载", collection.count())
        index = VectorStoreIndex.from_vector_store(vector_store)

    # 4. 创建 retriever
    _retriever = index.as_retriever(similarity_top_k=config.rag_top_k)
    logger.info("RAG 初始化完成，top_k=%d", config.rag_top_k)


def _load_faq_documents() -> List["Document"]:
    """从 knowledge/faq.json 加载 FAQ 数据，转换为 LlamaIndex Document 对象

    每条 FAQ 的文本格式为: "问题: xxx\n回答: xxx"
    metadata 包含 category 字段。
    """
    from llama_index.core import Document

    knowledge_dir = Path(config.knowledge_dir)
    faq_path = knowledge_dir / "faq.json"

    if not faq_path.exists():
        logger.error("知识库文件不存在: %s", faq_path)
        return []

    try:
        with open(faq_path, encoding="utf-8") as f:
            faq_data = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        logger.error("读取知识库文件失败: %s", e)
        return []

    documents = []
    for item in faq_data:
        category = item.get("category", "通用")
        question = item.get("question", "")
        answer = item.get("answer", "")

        # 组合为检索友好的文本
        text = f"问题: {question}\n回答: {answer}"

        doc = Document(
            text=text,
            metadata={
                "category": category,
                "question": question,
            },
        )
        documents.append(doc)

    logger.info("从 %s 加载了 %d 条 FAQ 数据", faq_path, len(documents))
    return documents


def retrieve_context(query: str) -> str:
    """检索与用户问题相关的知识库内容

    Args:
        query: 用户的问题文本

    Returns:
        格式化的上下文字符串，如果没有检索到结果则返回空字符串
    """
    global _retriever

    if not config.rag_enabled or _retriever is None:
        return ""

    try:
        nodes = _retriever.retrieve(query)
    except Exception as e:
        logger.warning("RAG 检索失败: %s，回退到无 RAG 模式", e)
        return ""

    if not nodes:
        return ""

    parts = []
    for i, node in enumerate(nodes, 1):
        score = node.score
        text = node.node.text
        category = node.node.metadata.get("category", "通用")
        parts.append(f"[知识{i}] (分类: {category}, 相关度: {score:.2f})\n{text}")

    context = "\n\n".join(parts)
    logger.info("RAG 检索到 %d 条相关知识 (query=%s)", len(nodes), query[:30])
    return context


def get_retriever():
    """获取 retriever 实例（供外部测试使用）"""
    return _retriever
