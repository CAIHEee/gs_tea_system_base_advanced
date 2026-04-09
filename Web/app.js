const CONFIG = {
    // 使用相对路径，通过代理访问后端服务
    RAG_API_BASE_URL: '',  // 空字符串表示使用相对路径
    ADMIN_API_BASE_URL: '',
    CHAT_STREAM_ENDPOINT: '/rag/api/chat/ai/stream',
    CHAT_SESSION_ENDPOINT: '/admin/api/chat-sessions',
    WEB_AUTH_ENDPOINT: '/admin/api/web-auth',
    STORAGE_SENDER_KEY: 'tea_chat_sender',
    STORAGE_SESSION_IDS_KEY: 'tea_chat_session_ids',
    STORAGE_CURRENT_SESSION_KEY: 'tea_chat_current_session',
    STORAGE_WEB_TOKEN_KEY: 'tea_web_access_token',
    STORAGE_WEB_REFRESH_TOKEN_KEY: 'tea_web_refresh_token',
    STORAGE_WEB_USER_KEY: 'tea_web_user',
    STORAGE_NICKNAME_MAP_KEY: 'tea_web_nickname_map',
    DEFAULT_SESSION_TITLE: '新会话',

    getSender() {
        let sender = localStorage.getItem(this.STORAGE_SENDER_KEY);
        if (!sender) {
            sender = `user_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
            localStorage.setItem(this.STORAGE_SENDER_KEY, sender);
        }
        return sender;
    },
};

const elements = {
    sidebar: document.getElementById('sidebar'),
    sidebarBackdrop: document.getElementById('sidebar-backdrop'),
    sidebarOpenBtn: document.getElementById('sidebar-open-btn'),
    sidebarCloseBtn: document.getElementById('sidebar-close-btn'),
    sessionList: document.getElementById('session-list'),
    sessionCount: document.getElementById('session-count'),
    newSessionBtn: document.getElementById('new-session-btn'),
    authBtn: document.getElementById('auth-btn'),
    logoutBtn: document.getElementById('logout-btn'),
    accountMenu: document.getElementById('account-menu'),
    renameSessionBtn: document.getElementById('rename-session-btn'),
    sessionTitle: document.getElementById('session-title'),
    sessionMeta: document.getElementById('session-meta'),
    userCard: document.getElementById('user-card'),
    userCardSlot: document.getElementById('user-card-slot'),
    userStatus: document.getElementById('user-status'),
    userSubstatus: document.getElementById('user-substatus'),
    welcomeMessage: document.getElementById('welcome-message'),
    chatHistory: document.getElementById('chat-history'),
    loadingIndicator: document.getElementById('loading-indicator'),
    userInput: document.getElementById('user-input'),
    sendBtn: document.getElementById('send-btn'),
    charCount: document.getElementById('char-count'),
    errorToast: document.getElementById('error-toast'),
    errorMessage: document.getElementById('error-message'),
    sessionActionMenu: document.getElementById('session-action-menu'),
    sessionActionDeleteBtn: document.getElementById('session-action-delete-btn'),
    deleteConfirmModal: document.getElementById('delete-confirm-modal'),
    deleteConfirmCloseBtn: document.getElementById('delete-confirm-close-btn'),
    deleteConfirmCancelBtn: document.getElementById('delete-confirm-cancel-btn'),
    deleteConfirmSubmitBtn: document.getElementById('delete-confirm-submit-btn'),
    deleteConfirmDesc: document.getElementById('delete-confirm-desc'),
    renameModal: document.getElementById('rename-modal'),
    renameInput: document.getElementById('rename-input'),
    renameCloseBtn: document.getElementById('rename-close-btn'),
    renameCancelBtn: document.getElementById('rename-cancel-btn'),
    renameSubmitBtn: document.getElementById('rename-submit-btn'),
    authModal: document.getElementById('auth-modal'),
    authModalTitle: document.getElementById('auth-modal-title'),
    authModalDesc: document.getElementById('auth-modal-desc'),
    closeAuthModalBtn: document.getElementById('close-auth-modal-btn'),
    switchLoginBtn: document.getElementById('switch-login-btn'),
    switchRegisterBtn: document.getElementById('switch-register-btn'),
    authForm: document.getElementById('auth-form'),
    accountLabel: document.getElementById('account-label'),
    accountInput: document.getElementById('auth-account'),
    passwordInput: document.getElementById('auth-password'),
    registerExtraFields: document.getElementById('register-extra-fields'),
    registerNickname: document.getElementById('register-nickname'),
    submitAuthBtn: document.getElementById('submit-auth-btn'),
};

const state = {
    sessions: [],
    currentSessionId: null,
    isStreaming: false,
    abortController: null,
    authMode: 'login',
    webUser: null,
    accessToken: null,
    refreshToken: null,
    actionMenuSessionId: null,
    deleteConfirmResolver: null,
    renameTargetSessionId: null,
};

function isMobileViewport() {
    return window.matchMedia('(max-width: 980px)').matches;
}

function openSidebar() {
    if (!isMobileViewport()) {
        return;
    }
    document.body.classList.add('sidebar-open');
}

function closeSidebar() {
    document.body.classList.remove('sidebar-open');
}

function toggleSidebar() {
    if (!isMobileViewport()) {
        return;
    }
    if (document.body.classList.contains('sidebar-open')) {
        closeSidebar();
    } else {
        openSidebar();
    }
}

function closeSidebarIfMobile() {
    if (isMobileViewport()) {
        closeSidebar();
    }
}

function formatTime(value) {
    if (!value) {
        return '刚刚创建';
    }

    const date = new Date(value);
    if (Number.isNaN(date.getTime())) {
        return '时间未知';
    }

    return date.toLocaleString('zh-CN', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
    });
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text ?? '';
    return div.innerHTML;
}

function showError(message) {
    elements.errorMessage.textContent = message;
    elements.errorToast.classList.remove('hidden');
    window.setTimeout(hideError, 4000);
}

function hideError() {
    elements.errorToast.classList.add('hidden');
}

function setInput(text) {
    elements.userInput.value = text;
    updateCharCount();
    autoResizeTextarea();
    elements.userInput.focus();
}

function updateCharCount() {
    elements.charCount.textContent = `${elements.userInput.value.length}/2000`;
}

function autoResizeTextarea() {
    elements.userInput.style.height = 'auto';
    elements.userInput.style.height = `${Math.min(elements.userInput.scrollHeight, 140)}px`;
}

function getAuthHeaders() {
    if (!state.accessToken) {
        return {};
    }
    return {
        Authorization: `Bearer ${state.accessToken}`,
    };
}

function saveAuthState() {
    if (state.accessToken) {
        localStorage.setItem(CONFIG.STORAGE_WEB_TOKEN_KEY, state.accessToken);
    } else {
        localStorage.removeItem(CONFIG.STORAGE_WEB_TOKEN_KEY);
    }

    if (state.refreshToken) {
        localStorage.setItem(CONFIG.STORAGE_WEB_REFRESH_TOKEN_KEY, state.refreshToken);
    } else {
        localStorage.removeItem(CONFIG.STORAGE_WEB_REFRESH_TOKEN_KEY);
    }

    if (state.webUser) {
        localStorage.setItem(CONFIG.STORAGE_WEB_USER_KEY, JSON.stringify(state.webUser));
    } else {
        localStorage.removeItem(CONFIG.STORAGE_WEB_USER_KEY);
    }
}

function loadAuthState() {
    state.accessToken = localStorage.getItem(CONFIG.STORAGE_WEB_TOKEN_KEY);
    state.refreshToken = localStorage.getItem(CONFIG.STORAGE_WEB_REFRESH_TOKEN_KEY);

    const rawUser = localStorage.getItem(CONFIG.STORAGE_WEB_USER_KEY);
    state.webUser = rawUser ? JSON.parse(rawUser) : null;
}

function getStoredNicknameMap() {
    const raw = localStorage.getItem(CONFIG.STORAGE_NICKNAME_MAP_KEY);
    if (!raw) {
        return {};
    }
    try {
        return JSON.parse(raw);
    } catch (_) {
        return {};
    }
}

function saveStoredNickname(account, nickname) {
    if (!account || !nickname) {
        return;
    }
    const map = getStoredNicknameMap();
    map[account] = nickname;
    localStorage.setItem(CONFIG.STORAGE_NICKNAME_MAP_KEY, JSON.stringify(map));
}

function resolveDisplayName(user) {
    return user?.nickname || user?.username || `用户 ${user?.id ?? ''}`;
}

function mountUserCardAboveAuth() {
    if (!elements.userCard || !elements.userCardSlot) {
        return;
    }
    if (elements.userCard.parentElement !== elements.userCardSlot) {
        elements.userCardSlot.appendChild(elements.userCard);
    }
}

function updateUserPanel() {
    if (state.webUser) {
        const displayName = resolveDisplayName(state.webUser);
        elements.userStatus.textContent = displayName;
        elements.userSubstatus.textContent = '已登录，当前会话会自动归档到你的账号。';
        elements.authBtn.textContent = displayName;
        elements.userCard.classList.add('hidden');
    } else {
        elements.userStatus.textContent = '游客模式';
        elements.userSubstatus.textContent = '未登录时会话保存在当前浏览器，登录后会自动归档到账号。';
        elements.authBtn.textContent = '登录 / 注册';
        elements.userCard.classList.remove('hidden');
        hideAccountMenu();
    }
}

function showAccountMenu() {
    if (state.webUser) {
        elements.accountMenu.classList.remove('hidden');
    }
}

function hideAccountMenu() {
    elements.accountMenu.classList.add('hidden');
}

function saveSessionIds() {
    localStorage.setItem(
        CONFIG.STORAGE_SESSION_IDS_KEY,
        JSON.stringify(state.sessions.map((item) => item.session_id)),
    );
}

function getStoredSessionIds() {
    const raw = localStorage.getItem(CONFIG.STORAGE_SESSION_IDS_KEY);
    return raw ? JSON.parse(raw) : [];
}

function setCurrentSession(sessionId) {
    state.currentSessionId = sessionId;
    localStorage.setItem(CONFIG.STORAGE_CURRENT_SESSION_KEY, sessionId || '');
}

function getCurrentSession() {
    return state.sessions.find((item) => item.session_id === state.currentSessionId) || null;
}

function renderSessionList() {
    elements.sessionCount.textContent = String(state.sessions.length);

    if (!state.sessions.length) {
        elements.sessionList.innerHTML = '<div class="empty-sessions">还没有会话，点击“新建会话”开始。</div>';
        return;
    }

    elements.sessionList.innerHTML = state.sessions.map((session) => {
        const active = session.session_id === state.currentSessionId ? 'active' : '';
        return `
            <div class="session-item ${active}" role="button" tabindex="0" data-session-id="${session.session_id}">
                <button
                    class="session-more-btn"
                    type="button"
                    title="会话操作"
                    aria-label="会话操作"
                    data-menu-session-id="${session.session_id}"
                >⋯</button>
                <div class="session-item-title">${escapeHtml(session.title || CONFIG.DEFAULT_SESSION_TITLE)}</div>
                <div class="session-item-meta">${formatTime(session.last_message_at || session.created_at)}</div>
                <div class="session-preview">${escapeHtml(session.last_user_message || session.last_ai_message || '暂无消息')}</div>
            </div>
        `;
    }).join('');

    elements.sessionList.querySelectorAll('.session-item[data-session-id]').forEach((button) => {
        button.addEventListener('click', () => openSession(button.dataset.sessionId));
        button.addEventListener('keydown', (event) => {
            if (event.key === 'Enter' || event.key === ' ') {
                event.preventDefault();
                openSession(button.dataset.sessionId);
            }
        });
    });
    elements.sessionList.querySelectorAll('.session-more-btn[data-menu-session-id]').forEach((button) => {
        button.addEventListener('click', (event) => {
            event.stopPropagation();
            const sessionId = button.dataset.menuSessionId;
            openSessionActionMenu(button, sessionId);
        });
    });
}

function closeAllSessionMenus() {
    state.actionMenuSessionId = null;
    elements.sessionActionMenu.classList.add('hidden');
}

function closeDeleteConfirmModal(confirmed = false) {
    elements.deleteConfirmModal.classList.add('hidden');
    if (state.deleteConfirmResolver) {
        const resolver = state.deleteConfirmResolver;
        state.deleteConfirmResolver = null;
        resolver(confirmed);
    }
}

function openDeleteConfirmModal(sessionTitle) {
    elements.deleteConfirmDesc.textContent = `删除“${sessionTitle}”后，聊天记录将不可恢复。`;
    elements.deleteConfirmModal.classList.remove('hidden');
    return new Promise((resolve) => {
        state.deleteConfirmResolver = resolve;
    });
}

function closeRenameModal() {
    elements.renameModal.classList.add('hidden');
    state.renameTargetSessionId = null;
}

function openRenameModal(session) {
    state.renameTargetSessionId = session.session_id;
    elements.renameInput.value = session.title || CONFIG.DEFAULT_SESSION_TITLE;
    elements.renameModal.classList.remove('hidden');
    window.setTimeout(() => {
        elements.renameInput.focus();
        elements.renameInput.select();
    }, 0);
}

function openSessionActionMenu(triggerButton, sessionId) {
    const rect = triggerButton.getBoundingClientRect();
    const menu = elements.sessionActionMenu;

    state.actionMenuSessionId = sessionId;
    menu.classList.remove('hidden');

    const spacing = 8;
    const menuWidth = menu.offsetWidth || 132;
    const menuHeight = menu.offsetHeight || 44;

    let left = rect.right - menuWidth;
    let top = rect.bottom + spacing;

    if (left < spacing) {
        left = spacing;
    }
    if (left + menuWidth > window.innerWidth - spacing) {
        left = window.innerWidth - menuWidth - spacing;
    }
    if (top + menuHeight > window.innerHeight - spacing) {
        top = rect.top - menuHeight - spacing;
    }
    if (top < spacing) {
        top = spacing;
    }

    menu.style.left = `${left}px`;
    menu.style.top = `${top}px`;
}

function updateHeader(session) {
    if (!session) {
        elements.sessionTitle.textContent = '未选择会话';
        elements.sessionMeta.textContent = '点击左侧新建会话开始提问';
        return;
    }

    elements.sessionTitle.textContent = session.title || CONFIG.DEFAULT_SESSION_TITLE;
    elements.sessionMeta.textContent = `会话ID: ${session.session_id} · 最近更新: ${formatTime(session.last_message_at || session.created_at)}`;
}

function createReferenceSection(sources = [], references = []) {
    if ((!sources || !sources.length) && (!references || !references.length)) {
        return '';
    }

    const summary = sources.length
        ? `参考来源（${sources.length}）: ${escapeHtml(sources.join('、'))}`
        : `参考来源（${references.length}）`;
    const items = references.length
        ? references.map((item, index) => `
            <div class="reference-item">
                <div class="reference-item-head">
                    <span class="reference-index">#${index + 1}</span>
                    <span class="reference-source">${escapeHtml(item.source || '未知来源')}</span>
                </div>
                <div class="reference-snippet">${escapeHtml(item.snippet || '')}</div>
            </div>
        `).join('')
        : '<div class="reference-empty">暂无可展开的引用片段</div>';

    return `
        <details class="message-references">
            <summary>${summary}</summary>
            <div class="reference-list">${items}</div>
        </details>
    `;
}

function createCopyButtonHtml() {
    return `
        <button class="message-copy-btn" type="button" data-copy-message aria-label="复制消息">
            <span class="message-copy-icon" aria-hidden="true"></span>
            <span class="message-copy-label">复制</span>
        </button>
    `;
}

async function copyMessageText(button) {
    const contentElement = button.closest('.message-content');
    const text = contentElement?.dataset.copyText || '';
    if (!text) {
        showError('没有可复制的内容');
        return;
    }

    try {
        await navigator.clipboard.writeText(text);
        const previousHtml = button.innerHTML;
        button.innerHTML = '<span class="message-copy-label">已复制</span>';
        button.disabled = true;
        window.setTimeout(() => {
            button.innerHTML = previousHtml;
            button.disabled = false;
        }, 1200);
    } catch (error) {
        console.error('Copy message failed', error);
        showError('复制失败，请检查浏览器权限');
    }
}

function createMessageBubble(role, content, sources = null, references = []) {
    const wrapper = document.createElement('div');
    wrapper.className = `message ${role === 'user' ? 'user' : 'ai'}`;
    const avatar = role === 'user' ? '我' : '茶';
    const referenceHtml = createReferenceSection(sources || [], references || []);

    const contentHtml = role === 'user'
        ? escapeHtml(content)
        : `<div class="markdown-body">${marked.parse(content)}</div>`;

    wrapper.innerHTML = `
        <div class="avatar">${avatar}</div>
        <div class="message-content has-copy-action">${createCopyButtonHtml()}${contentHtml}${referenceHtml}</div>
    `;
    wrapper.querySelector('.message-content').dataset.copyText = content;
    return wrapper;
}

function renderMessages(messages) {
    elements.chatHistory.innerHTML = '';

    if (!messages || !messages.length) {
        elements.welcomeMessage.classList.remove('hidden');
        return;
    }

    elements.welcomeMessage.classList.add('hidden');
    messages.forEach((message) => {
        const role = message.role === 'user' ? 'user' : 'assistant';
        elements.chatHistory.appendChild(createMessageBubble(role, message.content, message.sources, message.references || []));
    });
    scrollToBottom();
}

function scrollToBottom() {
    elements.chatHistory.parentElement.scrollTop = elements.chatHistory.parentElement.scrollHeight;
}

async function fetchJson(url, options = {}) {
    const response = await fetch(url, options);
    const payload = await response.json().catch(() => null);
    if (!response.ok) {
        throw new Error(payload?.message || `HTTP ${response.status}`);
    }
    return payload;
}

async function createSession(title = CONFIG.DEFAULT_SESSION_TITLE) {
    const payload = await fetchJson(`${CONFIG.ADMIN_API_BASE_URL}${CONFIG.CHAT_SESSION_ENDPOINT}`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            ...getAuthHeaders(),
        },
        body: JSON.stringify({ title, source: 'web' }),
    });

    const session = payload.data;
    state.sessions = [session, ...state.sessions.filter((item) => item.session_id !== session.session_id)];
    saveSessionIds();
    renderSessionList();
    return session;
}

async function fetchSessionDetail(sessionId) {
    const payload = await fetchJson(
        `${CONFIG.ADMIN_API_BASE_URL}${CONFIG.CHAT_SESSION_ENDPOINT}/${sessionId}?page=1&page_size=200`,
        {
            headers: {
                ...getAuthHeaders(),
            },
        },
    );
    return payload.data;
}

async function loadUserSessions() {
    const payload = await fetchJson(
        `${CONFIG.ADMIN_API_BASE_URL}${CONFIG.CHAT_SESSION_ENDPOINT}?page=1&page_size=100`,
        {
            headers: {
                ...getAuthHeaders(),
            },
        },
    );
    state.sessions = payload.data;
    saveSessionIds();
}

async function hydrateAnonymousSessions() {
    const storedIds = getStoredSessionIds();
    if (!storedIds.length) {
        const session = await createSession();
        setCurrentSession(session.session_id);
        return;
    }

    const loaded = [];
    for (const sessionId of storedIds) {
        try {
            const detail = await fetchSessionDetail(sessionId);
            loaded.push(detail.session);
        } catch (error) {
            console.warn('Skip unavailable session', sessionId, error);
        }
    }

    state.sessions = loaded;
    saveSessionIds();

    if (!state.sessions.length) {
        const session = await createSession();
        setCurrentSession(session.session_id);
        return;
    }

    const storedCurrent = localStorage.getItem(CONFIG.STORAGE_CURRENT_SESSION_KEY);
    const current = state.sessions.find((item) => item.session_id === storedCurrent) || state.sessions[0];
    setCurrentSession(current.session_id);
}

async function claimAnonymousSessions() {
    const sessionIds = getStoredSessionIds();
    if (!sessionIds.length || !state.accessToken) {
        return;
    }

    await fetchJson(`${CONFIG.ADMIN_API_BASE_URL}${CONFIG.CHAT_SESSION_ENDPOINT}/claim`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            ...getAuthHeaders(),
        },
        body: JSON.stringify({ session_ids: sessionIds }),
    });
}

async function openSession(sessionId) {
    const detail = await fetchSessionDetail(sessionId);
    const idx = state.sessions.findIndex((item) => item.session_id === sessionId);
    if (idx >= 0) {
        state.sessions[idx] = detail.session;
    } else {
        state.sessions.unshift(detail.session);
    }

    setCurrentSession(sessionId);
    renderSessionList();
    updateHeader(detail.session);
    renderMessages(detail.messages);
    closeSidebarIfMobile();
}

async function renameCurrentSession() {
    const session = getCurrentSession();
    if (!session) {
        showError('请先创建会话');
        return;
    }

    openRenameModal(session);
}

async function submitRenameSession() {
    const sessionId = state.renameTargetSessionId;
    if (!sessionId) {
        return;
    }
    const title = elements.renameInput.value.trim();
    if (!title) {
        showError('请输入会话标题');
        return;
    }

    try {
        const payload = await fetchJson(`${CONFIG.ADMIN_API_BASE_URL}${CONFIG.CHAT_SESSION_ENDPOINT}/${sessionId}`, {
            method: 'PATCH',
            headers: {
                'Content-Type': 'application/json',
                ...getAuthHeaders(),
            },
            body: JSON.stringify({ title }),
        });

        const updated = payload.data;
        state.sessions = state.sessions.map((item) => (
            item.session_id === updated.session_id ? updated : item
        ));
        renderSessionList();
        updateHeader(updated);
        closeRenameModal();
    } catch (error) {
        console.error('Rename session failed', error);
        showError(`重命名失败: ${error.message}`);
    }
}

async function deleteSession(sessionId) {
    const session = state.sessions.find((item) => item.session_id === sessionId);
    if (!session) {
        return;
    }

    if (state.isStreaming && sessionId === state.currentSessionId) {
        showError('当前会话正在回答，请等待结束后再删除');
        return;
    }

    const sessionTitle = session.title || CONFIG.DEFAULT_SESSION_TITLE;
    const confirmed = await openDeleteConfirmModal(sessionTitle);
    if (!confirmed) {
        return;
    }

    try {
        await fetchJson(`${CONFIG.ADMIN_API_BASE_URL}${CONFIG.CHAT_SESSION_ENDPOINT}/${sessionId}`, {
            method: 'DELETE',
            headers: {
                ...getAuthHeaders(),
            },
        });

        state.sessions = state.sessions.filter((item) => item.session_id !== sessionId);
        const deletedCurrent = sessionId === state.currentSessionId;

        if (!state.sessions.length) {
            const newSession = await createSession();
            setCurrentSession(newSession.session_id);
            renderSessionList();
            updateHeader(newSession);
            renderMessages([]);
            return;
        }

        if (deletedCurrent) {
            setCurrentSession(state.sessions[0].session_id);
            renderSessionList();
            await openSession(state.currentSessionId);
            return;
        }

        saveSessionIds();
        renderSessionList();
        updateHeader(getCurrentSession());
    } catch (error) {
        console.error('Delete session failed', error);
        showError(`删除会话失败: ${error.message}`);
    }
}

function ensureSessionTitle(message) {
    const session = getCurrentSession();
    if (!session) {
        return null;
    }
    if (session.title && session.title !== CONFIG.DEFAULT_SESSION_TITLE) {
        return session.title;
    }
    const title = message.length > 20 ? `${message.slice(0, 20)}...` : message;
    session.title = title;
    renderSessionList();
    updateHeader(session);
    return title;
}

async function syncSessionTitle(sessionId, title) {
    if (!title) {
        return;
    }
    try {
        const payload = await fetchJson(`${CONFIG.ADMIN_API_BASE_URL}${CONFIG.CHAT_SESSION_ENDPOINT}/${sessionId}`, {
            method: 'PATCH',
            headers: {
                'Content-Type': 'application/json',
                ...getAuthHeaders(),
            },
            body: JSON.stringify({ title }),
        });
        const updated = payload.data;
        state.sessions = state.sessions.map((item) => (
            item.session_id === updated.session_id ? updated : item
        ));
        renderSessionList();
        updateHeader(updated);
    } catch (error) {
        console.warn('Sync session title failed', error);
    }
}

function addStreamingUserMessage(message) {
    elements.welcomeMessage.classList.add('hidden');
    elements.chatHistory.appendChild(createMessageBubble('user', message));
    scrollToBottom();
}

function addStreamingAssistantMessage() {
    elements.welcomeMessage.classList.add('hidden');
    const wrapper = document.createElement('div');
    wrapper.className = 'message ai';
    wrapper.innerHTML = `
        <div class="avatar">茶</div>
        <div class="message-content is-streaming"><span class="typing-cursor"></span></div>
    `;
    elements.chatHistory.appendChild(wrapper);
    scrollToBottom();
    const contentElement = wrapper.querySelector('.message-content');
    contentElement.dataset.copyText = '';
    return contentElement;
}

function updateStreamingAssistant(contentElement, text, sources, references = []) {
    const sourceList = sources ? sources.split(/\s*,\s*/) : [];
    const referenceHtml = createReferenceSection(sourceList, references);
    contentElement.dataset.copyText = text;
    contentElement.innerHTML = `<div class="markdown-body">${marked.parse(text)}</div>${referenceHtml}<span class="typing-cursor"></span>`;
    scrollToBottom();
}

function finalizeStreamingAssistant(contentElement, text, sources, references = []) {
    const sourceList = sources ? sources.split(/\s*,\s*/) : [];
    const referenceHtml = createReferenceSection(sourceList, references);
    contentElement.dataset.copyText = text;
    contentElement.classList.remove('is-streaming');
    contentElement.classList.add('has-copy-action');
    contentElement.innerHTML = `${createCopyButtonHtml()}<div class="markdown-body">${marked.parse(text)}</div>${referenceHtml}`;
    scrollToBottom();
}

async function sendMessage() {
    const message = elements.userInput.value.trim();
    if (!message) {
        showError('请输入问题内容');
        return;
    }
    if (state.isStreaming) {
        showError('当前回答尚未完成');
        return;
    }

    let session = getCurrentSession();
    if (!session) {
        session = await createSession();
        setCurrentSession(session.session_id);
        renderSessionList();
        updateHeader(session);
    }

    state.isStreaming = true;
    elements.userInput.disabled = true;
    elements.sendBtn.disabled = true;
    elements.loadingIndicator.classList.remove('hidden');

    addStreamingUserMessage(message);
    elements.userInput.value = '';
    updateCharCount();
    autoResizeTextarea();

    const aiContentElement = addStreamingAssistantMessage();
    const sessionTitle = ensureSessionTitle(message);
    state.abortController = new AbortController();

    try {
        const response = await fetch(`${CONFIG.RAG_API_BASE_URL}${CONFIG.CHAT_STREAM_ENDPOINT}`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Accept': 'text/plain',
            },
            body: JSON.stringify({
                message,
                session_id: session.session_id,
                user_id: state.webUser?.id || null,
                sender: CONFIG.getSender(),
                session_title: sessionTitle,
                stream: true,
            }),
            signal: state.abortController.signal,
        });

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}: ${response.statusText}`);
        }

        elements.loadingIndicator.classList.add('hidden');
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let fullText = '';
        let sources = '';
        let references = [];

        while (true) {
            const { done, value } = await reader.read();
            if (done) {
                break;
            }

            const chunk = decoder.decode(value, { stream: true });
            fullText += chunk;

            const referencesMatch = fullText.match(/\n\n\[(?:参考资料JSON|\?{4}JSON)\]([\s\S]+?)\[\/(?:参考资料JSON|\?{4}JSON)\]$/);
            if (referencesMatch) {
                try {
                    references = JSON.parse(referencesMatch[1]);
                } catch (error) {
                    console.warn('Parse references failed', error);
                }
                fullText = fullText.replace(/\n\n\[(?:参考资料JSON|\?{4}JSON)\][\s\S]+?\[\/(?:参考资料JSON|\?{4}JSON)\]$/, '');
            }

            const sourceMatch = fullText.match(/\n\n\[(?:参考来源|鍙傝€冩潵婧?|\?{4})[:：]?\s*(.+)\]$/);
            if (sourceMatch) {
                sources = sourceMatch[1];
                fullText = fullText.replace(/\n\n\[(?:参考来源|鍙傝€冩潵婧?|\?{4})[:：]?\s*.+\]$/, '');
            }

            updateStreamingAssistant(aiContentElement, fullText, sources, references);
        }

        finalizeStreamingAssistant(aiContentElement, fullText, sources, references);
        await syncSessionTitle(session.session_id, sessionTitle);
        renderSessionList();
        updateHeader(getCurrentSession());
    } catch (error) {
        if (error.name === 'AbortError') {
            finalizeStreamingAssistant(aiContentElement, '当前回答已取消', '', []);
        } else {
            console.error('Send message failed', error);
            aiContentElement.innerHTML = '<span style="color:#cb3f3f;">请求失败，请稍后重试</span>';
            showError(`对话请求失败: ${error.message}`);
        }
    } finally {
        state.isStreaming = false;
        elements.userInput.disabled = false;
        elements.sendBtn.disabled = false;
        elements.loadingIndicator.classList.add('hidden');
        elements.userInput.focus();
        state.abortController = null;
    }
}

function cancelRequest() {
    if (state.abortController) {
        state.abortController.abort();
    }
}

function openAuthModal(mode = 'login') {
    state.authMode = mode;
    syncAuthModeUI();
    elements.authModal.classList.remove('hidden');
}

function closeAuthModal() {
    elements.authModal.classList.add('hidden');
}

function syncAuthModeUI() {
    const isLogin = state.authMode === 'login';
    elements.switchLoginBtn.classList.toggle('active', isLogin);
    elements.switchRegisterBtn.classList.toggle('active', !isLogin);
    elements.registerExtraFields.classList.toggle('hidden', isLogin);
    elements.authModalTitle.textContent = isLogin ? '登录账号' : '注册账号';
    elements.authModalDesc.textContent = isLogin
        ? '登录后可跨设备保留自己的会话列表。'
        : '支持用户名或手机号注册。';
    elements.accountLabel.textContent = isLogin ? '用户名或手机号' : '登录账号';
    elements.submitAuthBtn.textContent = isLogin ? '登录' : '注册';
    elements.accountInput.placeholder = isLogin ? '请输入用户名或手机号' : '请输入用户名或手机号';
}

async function loadWebMe() {
    if (!state.accessToken) {
        return;
    }

    const payload = await fetchJson(`${CONFIG.ADMIN_API_BASE_URL}${CONFIG.WEB_AUTH_ENDPOINT}/me`, {
        headers: {
            ...getAuthHeaders(),
        },
    });
    const prev = state.webUser || {};
    const current = payload.data || {};
    state.webUser = {
        ...current,
        nickname: current.nickname || prev.nickname || null,
    };
    saveAuthState();
}

async function handleLogin(account, password, preferredNickname = null) {
    const payload = await fetchJson(`${CONFIG.ADMIN_API_BASE_URL}${CONFIG.WEB_AUTH_ENDPOINT}/login`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({ account, password }),
    });

    const data = payload.data;
    state.accessToken = data.access_token;
    state.refreshToken = data.refresh_token;
    const nicknameMap = getStoredNicknameMap();
    const nicknameFromLocal = nicknameMap[account] || null;
    const resolvedNickname = data.nickname || preferredNickname || nicknameFromLocal || null;
    state.webUser = {
        id: data.user_id,
        username: data.username,
        nickname: resolvedNickname,
        avatar_url: data.avatar_url,
    };
    if (resolvedNickname) {
        saveStoredNickname(account, resolvedNickname);
    }
    saveAuthState();

    await claimAnonymousSessions();
    await loadUserSessions();

    if (!state.sessions.length) {
        const session = await createSession();
        setCurrentSession(session.session_id);
    } else {
        const current = state.sessions.find((item) => item.session_id === state.currentSessionId) || state.sessions[0];
        setCurrentSession(current.session_id);
    }

    updateUserPanel();
    renderSessionList();
    closeAuthModal();
    await openSession(state.currentSessionId);
}

async function handleRegister() {
    const account = elements.accountInput.value.trim();
    const nickname = elements.registerNickname.value.trim() || null;
    const password = elements.passwordInput.value.trim();
    const isPhone = /^1\d{10}$/.test(account);

    if (!account) {
        throw new Error('请输入登录账号');
    }

    await fetchJson(`${CONFIG.ADMIN_API_BASE_URL}${CONFIG.WEB_AUTH_ENDPOINT}/register`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
        },
        body: JSON.stringify({
            username: isPhone ? null : account,
            phone: isPhone ? account : null,
            nickname,
            password,
        }),
    });

    await handleLogin(account, password, nickname);
}

function clearAuthForm() {
    elements.accountInput.value = '';
    elements.passwordInput.value = '';
    elements.registerNickname.value = '';
}

async function handleAuthSubmit(event) {
    event.preventDefault();

    try {
        if (state.authMode === 'login') {
            await handleLogin(elements.accountInput.value.trim(), elements.passwordInput.value.trim());
        } else {
            await handleRegister();
        }
        clearAuthForm();
    } catch (error) {
        console.error('Auth failed', error);
        showError(error.message);
    }
}

async function handleAuthButtonClick() {
    if (state.webUser) {
        if (elements.accountMenu.classList.contains('hidden')) {
            showAccountMenu();
        } else {
            hideAccountMenu();
        }
        return;
    }

    openAuthModal('login');
}

async function handleLogout() {
    state.webUser = null;
    state.accessToken = null;
    state.refreshToken = null;
    saveAuthState();
    hideAccountMenu();
    updateUserPanel();
    await hydrateAnonymousSessions();
    renderSessionList();
    if (state.currentSessionId) {
        await openSession(state.currentSessionId);
    }
}

async function createAndOpenSession() {
    try {
        const session = await createSession();
        setCurrentSession(session.session_id);
        renderSessionList();
        updateHeader(session);
        renderMessages([]);
        closeSidebarIfMobile();
    } catch (error) {
        console.error('Create session failed', error);
        showError(`创建会话失败: ${error.message}`);
    }
}

async function hydrateSessions() {
    if (state.webUser && state.accessToken) {
        await loadUserSessions();
        if (!state.sessions.length) {
            const session = await createSession();
            setCurrentSession(session.session_id);
            return;
        }
        const storedCurrent = localStorage.getItem(CONFIG.STORAGE_CURRENT_SESSION_KEY);
        const current = state.sessions.find((item) => item.session_id === storedCurrent) || state.sessions[0];
        setCurrentSession(current.session_id);
        return;
    }

    await hydrateAnonymousSessions();
}

function bindEvents() {
    elements.sidebarOpenBtn.addEventListener('click', toggleSidebar);
    elements.sidebarCloseBtn.addEventListener('click', closeSidebar);
    elements.sidebarBackdrop.addEventListener('click', closeSidebar);
    elements.newSessionBtn.addEventListener('click', createAndOpenSession);
    elements.renameSessionBtn.addEventListener('click', renameCurrentSession);
    elements.authBtn.addEventListener('click', handleAuthButtonClick);
    elements.logoutBtn.addEventListener('click', handleLogout);
    elements.closeAuthModalBtn.addEventListener('click', closeAuthModal);
    elements.switchLoginBtn.addEventListener('click', () => {
        state.authMode = 'login';
        syncAuthModeUI();
    });
    elements.switchRegisterBtn.addEventListener('click', () => {
        state.authMode = 'register';
        syncAuthModeUI();
    });
    elements.authForm.addEventListener('submit', handleAuthSubmit);
    elements.authModal.addEventListener('click', (event) => {
        if (event.target.dataset.closeModal === 'true') {
            closeAuthModal();
        }
    });
    elements.chatHistory.addEventListener('click', async (event) => {
        const copyButton = event.target.closest('[data-copy-message]');
        if (!copyButton) {
            return;
        }
        await copyMessageText(copyButton);
    });
    document.addEventListener('click', (event) => {
        const target = event.target;
        if (!target.closest('.session-more-btn') && !target.closest('#session-action-menu')) {
            closeAllSessionMenus();
        }
        if (!elements.accountMenu.contains(target) && target !== elements.authBtn) {
            hideAccountMenu();
        }
    });
    elements.sessionActionDeleteBtn.addEventListener('click', async (event) => {
        event.stopPropagation();
        const sessionId = state.actionMenuSessionId;
        closeAllSessionMenus();
        if (sessionId) {
            await deleteSession(sessionId);
        }
    });
    elements.deleteConfirmCloseBtn.addEventListener('click', () => closeDeleteConfirmModal(false));
    elements.deleteConfirmCancelBtn.addEventListener('click', () => closeDeleteConfirmModal(false));
    elements.deleteConfirmSubmitBtn.addEventListener('click', () => closeDeleteConfirmModal(true));
    elements.deleteConfirmModal.addEventListener('click', (event) => {
        if (event.target === elements.deleteConfirmModal) {
            closeDeleteConfirmModal(false);
        }
    });
    elements.renameCloseBtn.addEventListener('click', closeRenameModal);
    elements.renameCancelBtn.addEventListener('click', closeRenameModal);
    elements.renameSubmitBtn.addEventListener('click', submitRenameSession);
    elements.renameModal.addEventListener('click', (event) => {
        if (event.target === elements.renameModal) {
            closeRenameModal();
        }
    });
    elements.renameInput.addEventListener('keydown', (event) => {
        if (event.key === 'Enter') {
            event.preventDefault();
            submitRenameSession();
        }
    });
    window.addEventListener('resize', closeAllSessionMenus);
    window.addEventListener('resize', () => {
        if (!isMobileViewport()) {
            closeSidebar();
        }
    });
    window.addEventListener('scroll', closeAllSessionMenus, true);
    elements.userInput.addEventListener('input', () => {
        updateCharCount();
        autoResizeTextarea();
    });
    elements.userInput.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' && !event.shiftKey) {
            event.preventDefault();
            sendMessage();
        }
    });
    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && !elements.deleteConfirmModal.classList.contains('hidden')) {
            closeDeleteConfirmModal(false);
        }
        if (event.key === 'Escape' && !elements.renameModal.classList.contains('hidden')) {
            closeRenameModal();
        }
    });
    window.addEventListener('beforeunload', cancelRequest);
}

async function initApp() {
    mountUserCardAboveAuth();
    bindEvents();
    loadAuthState();
    syncAuthModeUI();
    updateUserPanel();
    updateCharCount();
    autoResizeTextarea();

    try {
        if (state.accessToken) {
            await loadWebMe();
            updateUserPanel();
        }
        await hydrateSessions();
        renderSessionList();
        updateHeader(getCurrentSession());
        if (state.currentSessionId) {
            await openSession(state.currentSessionId);
        }
    } catch (error) {
        console.error('Init app failed', error);
        showError(`初始化失败: ${error.message}`);
        state.webUser = null;
        state.accessToken = null;
        state.refreshToken = null;
        saveAuthState();
        updateUserPanel();
    }

    elements.userInput.focus();
    closeSidebar();
}

document.addEventListener('DOMContentLoaded', initApp);

window.setInput = setInput;
window.hideError = hideError;
window.sendMessage = sendMessage;


