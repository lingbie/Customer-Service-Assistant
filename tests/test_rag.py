# tests/test_rag.py — 测试 RAG 模块（含热更新功能）

import json
import os
import shutil
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

from rag import (
    _load_faq_documents,
    _load_faq_raw,
    _save_faq_raw,
    _make_doc_id,
    _compute_faq_hash,
    get_all_faqs,
    get_faq_categories,
    search_faq,
)


# ── 原始测试 ──


class TestLoadFaqDocuments:
    def test_load_success(self):
        """正常加载 FAQ 文档"""
        docs = _load_faq_documents()
        assert len(docs) > 0
        doc = docs[0]
        assert hasattr(doc, 'text')
        assert hasattr(doc, 'metadata')
        assert 'category' in doc.metadata
        assert '问题:' in doc.text
        assert '回答:' in doc.text

    def test_load_contains_expected_categories(self):
        """验证包含预期的知识分类"""
        docs = _load_faq_documents()
        categories = {d.metadata['category'] for d in docs}
        assert '退换货' in categories
        assert '物流查询' in categories
        assert '支付方式' in categories

    def test_load_file_not_found(self):
        """知识库文件不存在时返回空列表"""
        with patch('rag.config') as mock_config:
            mock_config.knowledge_dir = '/nonexistent/path'
            result = _load_faq_documents()
            assert result == []

    def test_document_count(self):
        """验证加载的文档数量与 faq.json 一致"""
        from config import config
        faq_path = Path(config.knowledge_dir) / "faq.json"
        with open(faq_path, encoding="utf-8") as f:
            faq_data = json.load(f)

        docs = _load_faq_documents()
        assert len(docs) == len(faq_data)


# ── 热更新相关测试 ──


class TestFaqCrud:
    """测试 FAQ 的增删改查（不依赖 ChromaDB）"""

    def test_get_all_faqs(self):
        """获取所有 FAQ 条目"""
        faqs = get_all_faqs()
        assert len(faqs) > 0
        # 每条记录应包含 id/category/question/answer
        item = faqs[0]
        assert 'id' in item
        assert 'category' in item
        assert 'question' in item
        assert 'answer' in item
        assert item['id'] == 0

    def test_get_faq_categories(self):
        """获取分类列表应包含新增分类"""
        cats = get_faq_categories()
        assert '退换货' in cats
        assert '物流查询' in cats
        assert '促销活动' in cats  # 新增分类
        assert '平台规则' in cats  # 新增分类
        assert '常见问题' in cats  # 新增分类

    def test_search_faq_by_keyword(self):
        """按关键词搜索"""
        results = search_faq('退款')
        assert len(results) > 0
        # 搜索结果应包含退款相关内容
        found = any('退款' in r['question'] or '退款' in r['answer'] for r in results)
        assert found

    def test_search_faq_empty_keyword(self):
        """空关键词返回空结果"""
        assert search_faq('') == []
        assert search_faq('   ') == []

    def test_search_faq_by_category(self):
        """按分类名搜索"""
        results = search_faq('促销活动')
        assert len(results) > 0
        assert all(r['category'] == '促销活动' for r in results)


class TestDocIdAndHash:
    """测试文档 ID 生成和哈希计算"""

    def test_make_doc_id_deterministic(self):
        """相同内容生成相同 ID"""
        item = {'question': '测试', 'answer': '回答', 'category': '通用'}
        id1 = _make_doc_id(item)
        id2 = _make_doc_id(item)
        assert id1 == id2
        assert id1.startswith('faq_')

    def test_make_doc_id_different_content(self):
        """不同内容生成不同 ID"""
        item1 = {'question': '问题A', 'answer': '回答A', 'category': '通用'}
        item2 = {'question': '问题B', 'answer': '回答B', 'category': '通用'}
        assert _make_doc_id(item1) != _make_doc_id(item2)

    def test_compute_faq_hash_deterministic(self):
        """相同数据生成相同哈希"""
        data = [{'question': 'Q', 'answer': 'A', 'category': 'C'}]
        assert _compute_faq_hash(data) == _compute_faq_hash(data)

    def test_compute_faq_hash_changes_on_update(self):
        """数据变更后哈希变化"""
        data1 = [{'question': 'Q', 'answer': 'A', 'category': 'C'}]
        data2 = [{'question': 'Q', 'answer': 'B', 'category': 'C'}]
        assert _compute_faq_hash(data1) != _compute_faq_hash(data2)


class TestFaqHotUpdateWithFile:
    """测试文件级 CRUD 操作（使用临时备份文件）"""

    @pytest.fixture(autouse=True)
    def backup_faq_file(self):
        """每个测试前备份 faq.json，测试后恢复"""
        from config import config
        faq_path = Path(config.knowledge_dir) / "faq.json"
        backup_path = faq_path.with_suffix('.json.bak')
        shutil.copy2(faq_path, backup_path)
        yield
        shutil.copy2(backup_path, faq_path)
        backup_path.unlink()

    def test_add_and_verify(self):
        """新增 FAQ 后列表增加"""
        from rag import add_faq
        before = len(get_all_faqs())
        # 不触发 ChromaDB（_collection 为 None）
        result = add_faq('测试问题？', '测试回答。', '测试分类')
        assert result['success']
        after = len(get_all_faqs())
        assert after == before + 1

    def test_update_and_verify(self):
        """更新 FAQ 后内容变化"""
        from rag import update_faq
        faqs = get_all_faqs()
        first_id = faqs[0]['id']
        old_q = faqs[0]['question']
        result = update_faq(first_id, question='新测试问题？')
        assert result['success']
        updated = get_all_faqs()
        assert updated[first_id]['question'] == '新测试问题？'

    def test_delete_and_verify(self):
        """删除 FAQ 后列表减少"""
        from rag import delete_faq
        before = len(get_all_faqs())
        result = delete_faq(0)
        assert result['success']
        after = len(get_all_faqs())
        assert after == before - 1

    def test_add_empty_question_fails(self):
        """空问题添加失败"""
        from rag import add_faq
        result = add_faq('', '回答', '分类')
        assert not result['success']

    def test_delete_out_of_range_fails(self):
        """越界 ID 删除失败"""
        from rag import delete_faq
        result = delete_faq(99999)
        assert not result['success']

    def test_update_out_of_range_fails(self):
        """越界 ID 更新失败"""
        from rag import update_faq
        result = update_faq(99999, question='x')
        assert not result['success']
