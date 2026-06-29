// app.js — 前端交互逻辑

const state = {
    sessionId: null,
    messages: [],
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

function scrollToBottom() {
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function addMessage(role, content) {
    const welcome = chatMessages.querySelector('.welcome-message');
    if (welcome) welcome.remove();

    const div = document.createElement('div');
    div.className = `message ${role}`;

    const avatar = document.createElement('div');
    avatar.className = 'message-avatar';
    avatar.textContent = role === 'user' ? '👤' : '🎧';
    div.appendChild(avatar);

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.textContent = content;
    div.appendChild(contentDiv);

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
    avatar.textContent = '🎧';
    div.appendChild(avatar);

    const contentDiv = document.createElement('div');
    contentDiv.className = 'message-content';
    contentDiv.innerHTML = '<div class="typing-indicator"><span></span><span></span><span></span></div>';
    div.appendChild(contentDiv);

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
        last.querySelector('.message-content').textContent = text;
        scrollToBottom();
    }
}

function setInputState(disabled) {
    messageInput.disabled = disabled;
    sendBtn.disabled = disabled;
    if (!disabled) messageInput.focus();
}

function renderSessionList(sessions) {
    sessionList.innerHTML = '';
    sessions.forEach(session => {
        const div = document.createElement('div');
        div.className = 'session-item' + (session.id === state.sessionId ? ' active' : '');
        div.dataset.id = session.id;
        div.textContent = session.title;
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
    clearMessages();
    state.sessionId = sessionId;
    const res = await fetch('/api/sessions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: sessionId }),
    });
    const data = await res.json();
    state.sessionId = data.session_id;
    chatTitle.textContent = data.title || '电商客服';
    await loadSessions();
}

async function createSession() {
    clearMessages();
    state.sessionId = null;
    chatTitle.textContent = '电商客服';
    const res = await fetch('/api/sessions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
    });
    const data = await res.json();
    state.sessionId = data.session_id;
    await loadSessions();
}

function clearMessages() {
    chatMessages.innerHTML = `
        <div class="welcome-message">
            <div class="welcome-icon">🎧</div>
            <h2>您好！我是电商客服 AI 助手</h2>
            <p>我可以帮您处理退换货、物流查询和产品咨询等问题，请随时提问！</p>
        </div>
    `;
}

async function sendMessage(text) {
    const msg = text || messageInput.value.trim();
    if (!msg || state.streaming) return;

    messageInput.value = '';
    messageInput.style.height = 'auto';

    const welcome = chatMessages.querySelector('.welcome-message');
    if (welcome) welcome.remove();

    if (!state.sessionId) {
        const res = await fetch('/api/sessions', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({}),
        });
        const data = await res.json();
        state.sessionId = data.session_id;
        await loadSessions();
    }

    addMessage('user', msg);
    state.streaming = true;
    setInputState(true);

    const typingEl = addTypingIndicator();
    let collected = '';

    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: state.sessionId, message: msg }),
        });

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
                        addMessage('assistant', `错误: ${data.error}`);
                        break;
                    }
                    if (data.done) {
                        state.sessionId = data.session_id;
                        removeTypingIndicator();
                        addMessage('assistant', collected);
                        chatTitle.textContent = msg.slice(0, 30) + (msg.length > 30 ? '...' : '');
                        await loadSessions();
                        break;
                    }
                    collected += data.content;
                    updateLastMessageContent(collected);
                } catch (e) {
                    // ignore parse errors from partial chunks
                }
            }
        }
    } catch (e) {
        removeTypingIndicator();
        addMessage('assistant', `网络错误: ${e.message}`);
    }

    state.streaming = false;
    setInputState(false);
}

function autoResize() {
    messageInput.style.height = 'auto';
    messageInput.style.height = Math.min(messageInput.scrollHeight, 100) + 'px';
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

sidebarToggle.addEventListener('click', () => {
    sidebar.classList.toggle('open');
});

document.addEventListener('click', (e) => {
    if (window.innerWidth <= 768 && sidebar.classList.contains('open') && !sidebar.contains(e.target) && e.target !== sidebarToggle) {
        sidebar.classList.remove('open');
    }
});

// Quick reply buttons
document.querySelectorAll('.quick-reply-btn').forEach(btn => {
    btn.addEventListener('click', () => {
        sendMessage(btn.dataset.msg);
    });
});

// Clear chat button
document.querySelector('.header-action-btn')?.addEventListener('click', () => {
    if (confirm('确定清空当前对话吗？')) {
        createSession();
    }
});

loadSessions();
