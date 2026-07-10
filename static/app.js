// app.js — 淘宝暖橙色风格电商客服前端
console.log('[App] app.js loaded, version 6');

const state = {
    sessionId: null,
    streaming: false,
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

const chatMessages = $('#chat-messages');
const messageInput = $('#message-input');
const sendBtn = $('#send-btn');
const sessionList = $('#session-list');
const chatTitle = $('#chat-title');
const newChatBtn = $('#new-chat-btn');
const sidebarToggle = $('#sidebar-toggle');
const sidebar = $('#sidebar');

// ── marked.js 配置 ──
if (typeof marked !== 'undefined') {
    marked.setOptions({ breaks: true, gfm: true });
}

// ── 工具函数 ──

function scrollToBottom() {
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function formatTime(timestamp) {
    if (timestamp) return timestamp;
    const now = new Date();
    return now.getHours().toString().padStart(2, '0') + ':' + now.getMinutes().toString().padStart(2, '0');
}

function renderMarkdown(text) {
    if (typeof marked !== 'undefined') {
        return marked.parse(text);
    }
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML.replace(/\n/g, '<br>');
}

// ── SVG 图标模板 ──
const ICONS = {
    assistant: '<svg viewBox="0 0 24 24"><path d="M12 2a2 2 0 012 2c0 .74-.4 1.39-1 1.73V7h1a7 7 0 017 7v1h1a1 1 0 011 1v3a1 1 0 01-1 1h-7.07A5.001 5.001 0 0115 23h-6a5.001 5.001 0 01-.07-3H2a1 1 0 01-1-1v-3a1 1 0 011-1h1v-1a7 7 0 017-7h1V5.73c-.6-.34-1-.99-1-1.73a2 2 0 012-2zM9 16a1 1 0 00-1 1 1 1 0 001 1 1 1 0 001-1 1 1 0 00-1-1zm6 0a1 1 0 00-1 1 1 1 0 001 1 1 1 0 001-1 1 1 0 00-1-1z"/></svg>',
    user: '<svg viewBox="0 0 24 24"><path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/></svg>',
};

// ── 消息渲染 ──

function addMessage(role, content, timestamp) {
    const welcome = chatMessages.querySelector('.welcome-message');
    if (welcome) welcome.remove();

    const div = document.createElement('div');
    div.className = `message ${role}`;

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.innerHTML = role === 'user' ? ICONS.user : ICONS.assistant;
    div.appendChild(avatar);

    const body = document.createElement('div');
    body.className = 'message-body';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    if (role === 'assistant') {
        contentDiv.innerHTML = renderMarkdown(content);
    } else {
        contentDiv.textContent = content;
    }
    body.appendChild(contentDiv);

    const timeDiv = document.createElement('div');
    timeDiv.className = 'message-time';
    timeDiv.textContent = formatTime(timestamp);
    body.appendChild(timeDiv);

    // 客服消息添加反馈按钮
    if (role === 'assistant') {
        const feedback = document.createElement('div');
        feedback.className = 'message-feedback';

        const helpfulBtn = document.createElement('button');
        helpfulBtn.className = 'feedback-btn';
        helpfulBtn.textContent = '👍 有帮助';
        helpfulBtn.onclick = function() {
            this.classList.toggle('active');
            this.textContent = this.classList.contains('active') ? '👍 已反馈' : '👍 有帮助';
        };

        const notHelpfulBtn = document.createElement('button');
        notHelpfulBtn.className = 'feedback-btn';
        notHelpfulBtn.textContent = '👎 没帮助';
        notHelpfulBtn.onclick = function() {
            this.classList.toggle('active');
            this.textContent = this.classList.contains('active') ? '👎 已反馈' : '👎 没帮助';
        };

        feedback.appendChild(helpfulBtn);
        feedback.appendChild(notHelpfulBtn);
        body.appendChild(feedback);
    }

    div.appendChild(body);
    chatMessages.appendChild(div);
    scrollToBottom();
    return contentDiv;
}

function addTypingIndicator() {
    const div = document.createElement('div');
    div.className = 'message assistant';
    div.id = 'typing-message';

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.innerHTML = ICONS.assistant;
    div.appendChild(avatar);

    const body = document.createElement('div');
    body.className = 'message-body';

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.innerHTML = '<div class="typing-indicator"><span></span><span></span><span></span><span class="typing-text">正在输入...</span></div>';
    body.appendChild(contentDiv);

    div.appendChild(body);
    chatMessages.appendChild(div);
    scrollToBottom();
    return div;
}

function removeTypingIndicator() {
    const el = document.getElementById('typing-message');
    if (el) el.remove();
}

function updateLastMessageContent(text) {
    const msgs = chatMessages.querySelectorAll('.message.assistant');
    const last = msgs[msgs.length - 1];
    if (last) {
        last.querySelector('.message-content').innerHTML = renderMarkdown(text);
        scrollToBottom();
    }
}

function addIntentTag(intentName) {
    const msgs = chatMessages.querySelectorAll('.message.assistant');
    const last = msgs[msgs.length - 1];
    if (last) {
        const body = last.querySelector('.message-body');
        const contentDiv = body.querySelector('.message-content');
        const tag = document.createElement('span');
        tag.className = 'message-intent';
        tag.textContent = intentName;
        body.insertBefore(tag, contentDiv);
    }
}

function addSmartTags() {
    const tagsContainer = document.createElement('div');
    tagsContainer.className = 'smart-tags';
    const tags = ['查订单', '退换货政策', '优惠券使用', '发货时间', '快递到哪了', '商品保修'];
    tags.forEach(text => {
        const btn = document.createElement('button');
        btn.className = 'smart-tag';
        btn.textContent = text;
        btn.onclick = () => sendMessage(text);
        tagsContainer.appendChild(btn);
    });
    chatMessages.appendChild(tagsContainer);
}

function setInputState(disabled) {
    messageInput.disabled = disabled;
    sendBtn.disabled = disabled || !messageInput.value.trim();
    if (!disabled) messageInput.focus();
}

// ── 欢迎页 ──

function showWelcome() {
    chatMessages.innerHTML = `
        <div class="welcome-message">
            <div class="welcome-icon">
                <svg viewBox="0 0 24 24"><path d="M12 2a2 2 0 012 2c0 .74-.4 1.39-1 1.73V7h1a7 7 0 017 7v1h1a1 1 0 011 1v3a1 1 0 01-1 1h-7.07A5.001 5.001 0 0115 23h-6a5.001 5.001 0 01-.07-3H2a1 1 0 01-1-1v-3a1 1 0 011-1h1v-1a7 7 0 017-7h1V5.73c-.6-.34-1-.99-1-1.73a2 2 0 012-2z"/></svg>
            </div>
            <h2>您好，我是智能客服小橙</h2>
            <p>我可以帮您解答退换货、物流、商品、支付等问题</p>
            <div class="faq-categories">
                <div class="faq-card" data-msg="如何申请退换货？退款多久到账？">
                    <div class="faq-icon" style="background:#FFF2E8;">
                        <svg viewBox="0 0 24 24" fill="#FF6A00"><path d="M12 4V1L8 5l4 4V6c3.31 0 6 2.69 6 6 0 1.01-.25 1.97-.7 2.8l1.46 1.46C19.54 15.03 20 13.57 20 12c0-4.42-3.58-8-8-8zm0 14c-3.31 0-6-2.69-6-6 0-1.01.25-1.97.7-2.8L5.24 7.74C4.46 8.97 4 10.43 4 12c0 4.42 3.58 8 8 8v3l4-4-4-4v3z"/></svg>
                    </div>
                    <div class="faq-text">
                        <div class="faq-card-title">售后服务</div>
                        <div class="faq-card-desc">退换流程、运费、退款到账</div>
                    </div>
                </div>
                <div class="faq-card" data-msg="快递一般几天能到？如何查询物流？">
                    <div class="faq-icon" style="background:#E8F5E9;">
                        <svg viewBox="0 0 24 24" fill="#4CAF50"><path d="M20 8h-3V4H3c-1.1 0-2 .9-2 2v11h2c0 1.66 1.34 3 3 3s3-1.34 3-3h6c0 1.66 1.34 3 3 3s3-1.34 3-3h2v-5l-3-4zM6 18.5c-.83 0-1.5-.67-1.5-1.5s.67-1.5 1.5-1.5 1.5.67 1.5 1.5-.67 1.5-1.5 1.5zm13.5-9l1.96 2.5H17V9.5h2.5zm-1.5 9c-.83 0-1.5-.67-1.5-1.5s.67-1.5 1.5-1.5 1.5.67 1.5 1.5-.67 1.5-1.5 1.5z"/></svg>
                    </div>
                    <div class="faq-text">
                        <div class="faq-card-title">物流查询</div>
                        <div class="faq-card-desc">发货时间、配送时效、物流跟踪</div>
                    </div>
                </div>
                <div class="faq-card" data-msg="商品有保修期吗？是正品吗？">
                    <div class="faq-icon" style="background:#E3F2FD;">
                        <svg viewBox="0 0 24 24" fill="#2196F3"><path d="M18 6h-2c0-2.21-1.79-4-4-4S8 3.79 8 6H6c-1.1 0-2 .9-2 2v12c0 1.1.9 2 2 2h12c1.1 0 2-.9 2-2V8c0-1.1-.9-2-2-2zm-6-2c1.1 0 2 .9 2 2h-4c0-1.1.9-2 2-2zm6 16H6V8h2v2c0 .55.45 1 1 1s1-.45 1-1V8h4v2c0 .55.45 1 1 1s1-.45 1-1V8h2v12z"/></svg>
                    </div>
                    <div class="faq-text">
                        <div class="faq-card-title">商品咨询</div>
                        <div class="faq-card-desc">质保说明、正品保障、发票</div>
                    </div>
                </div>
                <div class="faq-card" data-msg="转人工">
                    <div class="faq-icon" style="background:#FFF3E0;">
                        <svg viewBox="0 0 24 24" fill="#FF9800"><path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/></svg>
                    </div>
                    <div class="faq-text">
                        <div class="faq-card-title">人工客服</div>
                        <div class="faq-card-desc">转接人工服务</div>
                    </div>
                </div>
            </div>
        </div>
    `;
    // 绑定 FAQ 卡片点击
    chatMessages.querySelectorAll('.faq-card').forEach(card => {
        card.style.cursor = 'pointer';
        card.addEventListener('click', () => {
            const msg = card.dataset.msg;
            console.log('[Welcome] FAQ card clicked:', card.querySelector('.faq-card-title').textContent, '->', msg);
            // 点击动画反馈
            card.style.transform = 'scale(0.95)';
            card.style.opacity = '0.7';
            setTimeout(() => {
                card.style.transform = '';
                card.style.opacity = '';
            }, 200);
            sendMessage(msg);
        });
    });
}

// ── 会话管理 ──

function renderSessionList(sessions) {
    sessionList.innerHTML = '';
    sessions.forEach(session => {
        const div = document.createElement('div');
        div.className = 'session-item' + (session.id === state.sessionId ? ' active' : '');
        div.dataset.id = session.id;

        const title = document.createElement('span');
        title.className = 'session-title';
        title.textContent = session.title;

        const delBtn = document.createElement('button');
        delBtn.className = 'session-delete';
        delBtn.textContent = '✕';
        delBtn.onclick = async (e) => {
            e.stopPropagation();
            if (confirm('确定删除此对话吗？')) {
                await deleteSession(session.id);
            }
        };

        div.appendChild(title);
        div.appendChild(delBtn);
        div.addEventListener('click', () => loadSession(session.id));
        sessionList.appendChild(div);
    });
}

async function loadSessions() {
    try {
        const res = await fetch('/api/sessions');
        const sessions = await res.json();
        renderSessionList(sessions);
    } catch (e) {
        console.error('加载会话列表失败', e);
    }
}

async function loadSession(sessionId) {
    state.sessionId = sessionId;

    try {
        const res = await fetch(`/api/sessions/${sessionId}`);
        const data = await res.json();

        chatTitle.textContent = data.title || '在线客服';
        chatMessages.innerHTML = '';

        if (data.messages && data.messages.length > 0) {
            data.messages.forEach(m => addMessage(m.role, m.content, m.timestamp));
            addSmartTags();
        } else {
            showWelcome();
        }
    } catch (e) {
        console.error('加载会话失败', e);
        showWelcome();
    }

    await loadSessions();
}

async function deleteSession(sessionId) {
    try {
        await fetch(`/api/sessions/${sessionId}`, { method: 'DELETE' });
        if (state.sessionId === sessionId) {
            state.sessionId = null;
            chatTitle.textContent = '在线客服';
            showWelcome();
        }
        await loadSessions();
    } catch (e) {
        console.error('删除会话失败', e);
    }
}

async function createSession() {
    state.sessionId = null;
    chatTitle.textContent = '在线客服';
    showWelcome();
    await loadSessions();
}

// ── 发送消息 ──

async function sendMessage(text) {
    const msg = text || messageInput.value.trim();
    if (!msg || state.streaming) return;

    messageInput.value = '';
    messageInput.style.height = 'auto';
    sendBtn.disabled = true;

    const welcome = chatMessages.querySelector('.welcome-message');
    if (welcome) welcome.remove();
    const smartTags = chatMessages.querySelector('.smart-tags');
    if (smartTags) smartTags.remove();

    if (!state.sessionId) {
        try {
            const res = await fetch('/api/sessions', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({}),
            });
            const data = await res.json();
            state.sessionId = data.session_id;
            await loadSessions();
        } catch (e) {
            console.error('[sendMessage] 创建会话失败:', e);
            addMessage('assistant', '❌ 服务连接失败，请检查后端是否已启动。');
            state.streaming = false;
            setInputState(false);
            return;
        }
    }

    addMessage('user', msg);
    state.streaming = true;
    setInputState(true);

    addTypingIndicator();
    let collected = '';

    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: state.sessionId, message: msg }),
        });

        if (res.status === 429) {
            removeTypingIndicator();
            addMessage('assistant', '⚠️ 请求过于频繁，请稍后再试。');
            state.streaming = false;
            setInputState(false);
            return;
        }

        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const parts = buffer.split('\n');
            buffer = parts.pop();

            for (const part of parts) {
                const trimmed = part.trim();
                if (!trimmed.startsWith('data: ')) continue;
                const raw = trimmed.slice(6);
                try {
                    const data = JSON.parse(raw);
                    if (data.error) {
                        removeTypingIndicator();
                        addMessage('assistant', `❌ 错误: ${data.error}`);
                        break;
                    }
                    if (data.intent_name) {
                        removeTypingIndicator();
                        addMessage('assistant', '');
                        addIntentTag(data.intent_name);
                        break;
                    }
                    if (data.done) {
                        state.sessionId = data.session_id;
                        removeTypingIndicator();
                        const assistantMsgs = chatMessages.querySelectorAll('.message.assistant');
                        if (assistantMsgs.length === 0) {
                            addMessage('assistant', collected);
                        }
                        chatTitle.textContent = msg.slice(0, 20) + (msg.length > 20 ? '...' : '');
                        addSmartTags();
                        await loadSessions();
                        break;
                    }
                    collected += data.content;
                    updateLastMessageContent(collected);
                } catch (e) {
                    // ignore parse errors
                }
            }
        }
    } catch (e) {
        removeTypingIndicator();
        addMessage('assistant', `❌ 网络错误: ${e.message}`);
    }

    state.streaming = false;
    setInputState(false);
}

// ── 输入框自适应 & 发送按钮状态 ──

function autoResize() {
    messageInput.style.height = 'auto';
    messageInput.style.height = Math.min(messageInput.scrollHeight, 100) + 'px';
    sendBtn.disabled = !messageInput.value.trim() || state.streaming;
}

messageInput.addEventListener('input', autoResize);
messageInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
    }
});

sendBtn.addEventListener('click', () => sendMessage());
newChatBtn.addEventListener('click', createSession);

// ── 转人工按钮 ──
$('#human-btn').addEventListener('click', () => sendMessage('转人工'));

// ── 清空对话 ──
$('#clear-btn').addEventListener('click', () => {
    if (confirm('确定清空当前对话吗？')) {
        createSession();
    }
});

// ── 侧边栏切换 ──
sidebarToggle.addEventListener('click', () => {
    sidebar.classList.toggle('open');
});

document.addEventListener('click', (e) => {
    if (window.innerWidth <= 768 && sidebar.classList.contains('open')
        && !sidebar.contains(e.target) && e.target !== sidebarToggle) {
        sidebar.classList.remove('open');
    }
});

// ── 满意度评价 ──
const ratingOverlay = $('#rating-overlay');
const ratingForm = $('#rating-form');
const ratingThanks = $('#rating-thanks');
const ratingStarsEl = $('#rating-stars');
const ratingTagsEl = $('#rating-tags');

const RATING_TAGS = ['响应快', '解答专业', '态度好', '解决问题', '很有耐心'];
let selectedTags = new Set();

function initRating() {
    ratingStarsEl.innerHTML = '';
    ratingTagsEl.innerHTML = '';
    selectedTags.clear();
    state.ratingScore = 0;
    ratingForm.style.display = '';
    ratingThanks.style.display = 'none';

    for (let i = 1; i <= 5; i++) {
        const star = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        star.setAttribute('viewBox', '0 0 24 24');
        star.className = 'star';
        star.innerHTML = '<path d="M12 17.27L18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z"/>';
        star.onclick = () => {
            state.ratingScore = i;
            ratingStarsEl.querySelectorAll('.star').forEach((s, idx) => {
                s.classList.toggle('active', idx < i);
            });
        };
        ratingStarsEl.appendChild(star);
    }

    RATING_TAGS.forEach(tag => {
        const btn = document.createElement('button');
        btn.className = 'rating-tag';
        btn.textContent = tag;
        btn.onclick = () => {
            btn.classList.toggle('selected');
            if (selectedTags.has(tag)) selectedTags.delete(tag);
            else selectedTags.add(tag);
        };
        ratingTagsEl.appendChild(btn);
    });
}

$('#rate-btn').addEventListener('click', () => {
    initRating();
    ratingOverlay.classList.add('show');
});

ratingOverlay.addEventListener('click', (e) => {
    if (e.target === ratingOverlay) ratingOverlay.classList.remove('show');
});

$('#rating-submit').addEventListener('click', () => {
    if (state.ratingScore === 0) return;
    ratingForm.style.display = 'none';
    ratingThanks.style.display = 'block';
    setTimeout(() => ratingOverlay.classList.remove('show'), 1800);
});

// ── 初始化 ──
showWelcome();  // 动态生成欢迎页并绑定 FAQ 卡片点击事件
loadSessions();

// ══════════════════════════════════════
// 知识库管理模块
// ══════════════════════════════════════

const knowledgeOverlay = $('#knowledge-overlay');
const knowledgeList = $('#knowledge-list');
const knowledgeForm = $('#knowledge-form');
const knowledgeStats = $('#knowledge-stats');

let knowledgeData = []; // 缓存当前列表
let knowledgeEditingId = null; // 编辑中的 FAQ ID
let knowledgeCategories = []; // 缓存分类

// ── Toast 提示 ──
function showToast(msg, type = 'success') {
    const toast = document.createElement('div');
    toast.className = `knowledge-toast ${type}`;
    toast.textContent = msg;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 2500);
}

// ── 加载知识库列表 ──
async function loadKnowledgeList(keyword) {
    try {
        const url = keyword ? `/api/knowledge?keyword=${encodeURIComponent(keyword)}` : '/api/knowledge';
        const res = await fetch(url);
        const data = await res.json();
        knowledgeData = data.faqs || [];
        renderKnowledgeList();
        // 加载统计
        const statsRes = await fetch('/api/knowledge/stats');
        const stats = await statsRes.json();
        knowledgeStats.textContent = `共 ${stats.total_faqs} 条 · ${stats.category_count} 个分类 · 索引 ${stats.index_count} 条`;
    } catch (e) {
        console.error('加载知识库失败', e);
        knowledgeList.innerHTML = '<div class="knowledge-empty">加载失败，请检查网络</div>';
    }
}

// ── 加载分类 ──
async function loadKnowledgeCategories() {
    try {
        const res = await fetch('/api/knowledge/categories');
        const data = await res.json();
        knowledgeCategories = data.categories || [];
        const select = $('#knowledge-form-category');
        select.innerHTML = '<option value="">选择分类</option>';
        knowledgeCategories.forEach(cat => {
            const opt = document.createElement('option');
            opt.value = cat;
            opt.textContent = cat;
            select.appendChild(opt);
        });
    } catch (e) {
        console.error('加载分类失败', e);
    }
}

// ── 渲染列表 ──
function renderKnowledgeList() {
    if (!knowledgeData.length) {
        knowledgeList.innerHTML = '<div class="knowledge-empty">暂无知识库条目</div>';
        return;
    }
    knowledgeList.innerHTML = '';
    knowledgeData.forEach(item => {
        const div = document.createElement('div');
        div.className = 'knowledge-item';
        div.innerHTML = `
            <div class="knowledge-item-header">
                <span class="knowledge-item-category">${escapeHtml(item.category)}</span>
                <span class="knowledge-item-question">${escapeHtml(item.question)}</span>
            </div>
            <div class="knowledge-item-answer">${escapeHtml(item.answer)}</div>
            <div class="knowledge-item-actions">
                <button class="knowledge-item-btn edit-btn" data-id="${item.id}">✏️ 编辑</button>
                <button class="knowledge-item-btn del del-btn" data-id="${item.id}">🗑️ 删除</button>
            </div>
        `;
        knowledgeList.appendChild(div);
    });
    // 绑定事件
    knowledgeList.querySelectorAll('.edit-btn').forEach(btn => {
        btn.onclick = () => startEditFaq(parseInt(btn.dataset.id));
    });
    knowledgeList.querySelectorAll('.del-btn').forEach(btn => {
        btn.onclick = () => deleteFaqItem(parseInt(btn.dataset.id));
    });
}

function escapeHtml(str) {
    const div = document.createElement('div');
    div.textContent = str;
    return div.innerHTML;
}

// ── 新增 FAQ ──
function showAddForm() {
    knowledgeEditingId = null;
    $('#knowledge-form-question').value = '';
    $('#knowledge-form-answer').value = '';
    $('#knowledge-form-category').value = '';
    $('#knowledge-form-category-new').value = '';
    knowledgeForm.style.display = '';
    loadKnowledgeCategories();
    $('#knowledge-form-question').focus();
}

// ── 编辑 FAQ ──
function startEditFaq(id) {
    const item = knowledgeData.find(f => f.id === id);
    if (!item) return;
    knowledgeEditingId = id;
    loadKnowledgeCategories().then(() => {
        $('#knowledge-form-category').value = item.category;
        $('#knowledge-form-question').value = item.question;
        $('#knowledge-form-answer').value = item.answer;
        $('#knowledge-form-category-new').value = '';
        knowledgeForm.style.display = '';
        $('#knowledge-form-question').focus();
    });
}

// ── 保存 FAQ ──
async function saveFaq() {
    const category = $('#knowledge-form-category-new').value.trim() || $('#knowledge-form-category').value;
    const question = $('#knowledge-form-question').value.trim();
    const answer = $('#knowledge-form-answer').value.trim();

    if (!question || !answer) {
        showToast('问题和答案不能为空', 'error');
        return;
    }
    if (!category) {
        showToast('请选择或输入分类', 'error');
        return;
    }

    try {
        let res;
        if (knowledgeEditingId !== null) {
            res = await fetch(`/api/knowledge/${knowledgeEditingId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ category, question, answer }),
            });
        } else {
            res = await fetch('/api/knowledge', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ category, question, answer }),
            });
        }
        const data = await res.json();
        if (data.success) {
            showToast(knowledgeEditingId !== null ? '更新成功，索引已热更新' : '新增成功，索引已热更新');
            knowledgeForm.style.display = 'none';
            knowledgeEditingId = null;
            loadKnowledgeList();
        } else {
            showToast(data.error || '操作失败', 'error');
        }
    } catch (e) {
        showToast('网络错误', 'error');
    }
}

// ── 删除 FAQ ──
async function deleteFaqItem(id) {
    const item = knowledgeData.find(f => f.id === id);
    if (!item) return;
    if (!confirm(`确定删除「${item.question}」吗？`)) return;

    try {
        const res = await fetch(`/api/knowledge/${id}`, { method: 'DELETE' });
        const data = await res.json();
        if (data.success) {
            showToast('删除成功，索引已热更新');
            loadKnowledgeList();
        } else {
            showToast(data.error || '删除失败', 'error');
        }
    } catch (e) {
        showToast('网络错误', 'error');
    }
}

// ── 重建索引 ──
async function reloadIndex() {
    if (!confirm('确定要全量重建 RAG 索引吗？这可能需要几秒时间。')) return;
    try {
        const res = await fetch('/api/knowledge/reload', { method: 'POST' });
        const data = await res.json();
        if (data.success) {
            showToast(data.message);
            loadKnowledgeList();
        } else {
            showToast(data.error || '重建失败', 'error');
        }
    } catch (e) {
        showToast('网络错误', 'error');
    }
}

// ── 知识库面板事件绑定 ──
$('#knowledge-btn').addEventListener('click', () => {
    console.log('[App] Knowledge button clicked');
    knowledgeOverlay.classList.add('show');
    loadKnowledgeList();
});

$('#knowledge-close').addEventListener('click', () => {
    console.log('[App] Knowledge panel closed');
    knowledgeOverlay.classList.remove('show');
});

knowledgeOverlay.addEventListener('click', (e) => {
    if (e.target === knowledgeOverlay) knowledgeOverlay.classList.remove('show');
});

$('#knowledge-search-btn').addEventListener('click', () => {
    loadKnowledgeList($('#knowledge-search').value.trim());
});

$('#knowledge-search').addEventListener('keydown', (e) => {
    if (e.key === 'Enter') loadKnowledgeList(e.target.value.trim());
});

$('#knowledge-add-btn').addEventListener('click', showAddForm);
$('#knowledge-form-save').addEventListener('click', saveFaq);
$('#knowledge-form-cancel').addEventListener('click', () => {
    knowledgeForm.style.display = 'none';
    knowledgeEditingId = null;
});
$('#knowledge-reload-btn').addEventListener('click', reloadIndex);
