-- ============================================================
-- Tea Knowledge QA System - Database Initialization Script
-- Database: GS_database
-- Version: 2.0.0
-- Created: 2024-03-29
-- Updated: 2026-04-01
-- ============================================================

-- Warning: destructive operation for local initialization only.
DROP DATABASE IF EXISTS GS_database;

CREATE DATABASE IF NOT EXISTS GS_database
DEFAULT CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;

USE GS_database;

-- ============================================================
-- 1. Admin users
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT 'Admin user ID',
    username VARCHAR(50) NOT NULL COMMENT 'Login username',
    password_hash VARCHAR(255) NOT NULL COMMENT 'Password hash',
    role ENUM('admin', 'operator') NOT NULL DEFAULT 'operator' COMMENT 'Role',
    is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT 'Whether active',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Created time',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Updated time',
    last_login DATETIME NULL COMMENT 'Last login time',
    deleted_at DATETIME NULL COMMENT 'Soft delete time',

    UNIQUE KEY uk_username (username),
    KEY idx_role (role),
    KEY idx_is_active (is_active),
    KEY idx_deleted_at (deleted_at)
) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Admin users';

-- ============================================================
-- 2. Web users
-- ============================================================
CREATE TABLE IF NOT EXISTS web_users (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT 'Web user ID',
    username VARCHAR(50) NULL COMMENT 'Username',
    phone VARCHAR(20) NULL COMMENT 'Phone number',
    openid VARCHAR(100) NULL COMMENT 'Wechat openid',
    nickname VARCHAR(100) NULL COMMENT 'Nickname',
    avatar_url VARCHAR(500) NULL COMMENT 'Avatar URL',
    password_hash VARCHAR(255) NULL COMMENT 'Password hash',
    is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT 'Whether active',
    last_login DATETIME NULL COMMENT 'Last login time',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Created time',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Updated time',

    UNIQUE KEY uk_phone (phone),
    UNIQUE KEY uk_openid (openid),
    KEY idx_username (username),
    KEY idx_is_active (is_active),
    KEY idx_created_at (created_at)
) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Web users';

-- ============================================================
-- 3. User sessions
-- One user can own many session windows.
-- Each session window keeps an independent conversation history.
-- ============================================================
CREATE TABLE IF NOT EXISTS user_sessions (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT 'Session record ID',
    session_id VARCHAR(64) NOT NULL COMMENT 'Public session ID',
    user_id BIGINT UNSIGNED NULL COMMENT 'Owner user ID',
    title VARCHAR(200) NULL COMMENT 'Session title',
    summary VARCHAR(1000) NULL COMMENT 'Optional session summary',
    source ENUM('web', 'wechat', 'admin', 'api') NOT NULL DEFAULT 'web' COMMENT 'Session source',
    message_count INT UNSIGNED NOT NULL DEFAULT 0 COMMENT 'Message count',
    turn_count INT UNSIGNED NOT NULL DEFAULT 0 COMMENT 'Round count',
    last_message_at DATETIME NULL COMMENT 'Last message time',
    last_user_message VARCHAR(500) NULL COMMENT 'Last user message preview',
    last_ai_message VARCHAR(500) NULL COMMENT 'Last AI response preview',
    pinned_at DATETIME NULL COMMENT 'Pinned time',
    is_archived TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'Whether archived',
    is_deleted TINYINT(1) NOT NULL DEFAULT 0 COMMENT 'Whether soft deleted',
    deleted_at DATETIME NULL COMMENT 'Soft delete time',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Created time',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Updated time',

    UNIQUE KEY uk_session_id (session_id),
    KEY idx_user_id (user_id),
    KEY idx_source (source),
    KEY idx_is_archived (is_archived),
    KEY idx_is_deleted (is_deleted),
    KEY idx_last_message_at (last_message_at),
    KEY idx_pinned_at (pinned_at),
    KEY idx_created_at (created_at),
    KEY idx_updated_at (updated_at),
    KEY idx_user_session_active (user_id, is_deleted, is_archived, updated_at),

    CONSTRAINT fk_us_user
        FOREIGN KEY (user_id) REFERENCES web_users(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Conversation sessions';

-- ============================================================
-- 4. Session messages
-- Canonical message-level conversation history.
-- Recommended for chat history reconstruction.
-- ============================================================
CREATE TABLE IF NOT EXISTS session_messages (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT 'Message ID',
    session_id VARCHAR(64) NOT NULL COMMENT 'Session ID',
    user_id BIGINT UNSIGNED NULL COMMENT 'Owner user ID',
    request_id VARCHAR(64) NULL COMMENT 'One request/response correlation ID',
    parent_message_id BIGINT UNSIGNED NULL COMMENT 'Parent message ID for threading',
    sender VARCHAR(100) NULL COMMENT 'Sender identifier for compatibility',
    role ENUM('system', 'user', 'assistant', 'tool') NOT NULL COMMENT 'Message role',
    message_index INT UNSIGNED NOT NULL COMMENT 'Monotonic index inside one session',
    content MEDIUMTEXT NOT NULL COMMENT 'Message content',
    content_type ENUM('text', 'markdown', 'json') NOT NULL DEFAULT 'text' COMMENT 'Content type',
    strategy VARCHAR(50) NULL COMMENT 'RAG strategy for assistant message',
    sources JSON NULL COMMENT 'Retrieved sources',
    response_time_ms INT UNSIGNED NULL COMMENT 'Latency in milliseconds',
    token_count INT UNSIGNED NULL COMMENT 'Token count',
    metadata JSON NULL COMMENT 'Extra metadata',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Created time',

    UNIQUE KEY uk_session_message_index (session_id, message_index),
    KEY idx_sm_user_id (user_id),
    KEY idx_sm_request_id (request_id),
    KEY idx_sm_role (role),
    KEY idx_sm_sender (sender),
    KEY idx_sm_strategy (strategy),
    KEY idx_sm_created_at (created_at),
    KEY idx_sm_session_created (session_id, created_at),

    CONSTRAINT fk_sm_user
        FOREIGN KEY (user_id) REFERENCES web_users(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE,
    CONSTRAINT fk_sm_session
        FOREIGN KEY (session_id) REFERENCES user_sessions(session_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE,
    CONSTRAINT fk_sm_parent
        FOREIGN KEY (parent_message_id) REFERENCES session_messages(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Session message history';

-- ============================================================
-- 5. API keys
-- ============================================================
CREATE TABLE IF NOT EXISTS api_keys (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT 'API key ID',
    name VARCHAR(100) NOT NULL COMMENT 'Key name',
    provider ENUM('tongyi', 'siliconflow') NOT NULL COMMENT 'Provider',
    encrypted_key TEXT NOT NULL COMMENT 'Encrypted API key',
    is_active TINYINT(1) NOT NULL DEFAULT 1 COMMENT 'Whether active',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Created time',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Updated time',
    deleted_at DATETIME NULL COMMENT 'Soft delete time',

    KEY idx_provider (provider),
    KEY idx_is_active (is_active),
    KEY idx_deleted_at (deleted_at)
) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='API key configs';

-- ============================================================
-- 6. Chat logs
-- Kept for admin analytics / operational review.
-- One row usually represents one user turn and AI answer pair.
-- ============================================================
CREATE TABLE IF NOT EXISTS chat_logs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT 'Chat log ID',
    session_id VARCHAR(64) NOT NULL COMMENT 'Session ID',
    user_id BIGINT UNSIGNED NULL COMMENT 'Owner user ID',
    request_id VARCHAR(64) NULL COMMENT 'One request/response correlation ID',
    sender VARCHAR(100) NULL COMMENT 'Sender identifier',
    user_query MEDIUMTEXT NOT NULL COMMENT 'User message',
    ai_response MEDIUMTEXT NULL COMMENT 'AI response',
    strategy VARCHAR(50) NULL COMMENT 'Processing strategy',
    sources JSON NULL COMMENT 'Retrieved sources',
    response_time_ms INT UNSIGNED NULL COMMENT 'Latency in milliseconds',
    token_count INT UNSIGNED NULL COMMENT 'Token count',
    error_message VARCHAR(1000) NULL COMMENT 'Error message if failed',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Created time',

    KEY idx_cl_session_id (session_id),
    KEY idx_cl_user_id (user_id),
    KEY idx_cl_request_id (request_id),
    KEY idx_cl_sender (sender),
    KEY idx_cl_strategy (strategy),
    KEY idx_cl_created_at (created_at),
    KEY idx_cl_session_created (session_id, created_at),

    CONSTRAINT fk_cl_user
        FOREIGN KEY (user_id) REFERENCES web_users(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE,
    CONSTRAINT fk_cl_session
        FOREIGN KEY (session_id) REFERENCES user_sessions(session_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Chat logs for admin analytics';

-- ============================================================
-- 7. Knowledge versions
-- ============================================================
CREATE TABLE IF NOT EXISTS knowledge_versions (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT 'Version ID',
    version VARCHAR(20) NOT NULL COMMENT 'Version string',
    type ENUM('faq', 'document') NOT NULL COMMENT 'Knowledge type',
    file_path VARCHAR(500) NULL COMMENT 'Source file path',
    record_count INT UNSIGNED NOT NULL DEFAULT 0 COMMENT 'Record count',
    operator_id INT UNSIGNED NULL COMMENT 'Operator user ID',
    description VARCHAR(500) NULL COMMENT 'Version description',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Created time',

    KEY idx_type (type),
    KEY idx_version (version),
    KEY idx_created_at (created_at),
    KEY idx_operator_id (operator_id),

    CONSTRAINT fk_kv_operator
        FOREIGN KEY (operator_id) REFERENCES users(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Knowledge version records';

-- ============================================================
-- 8. Operation logs
-- ============================================================
CREATE TABLE IF NOT EXISTS operation_logs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT 'Operation log ID',
    user_id INT UNSIGNED NULL COMMENT 'Operator user ID',
    module VARCHAR(50) NOT NULL COMMENT 'Module name',
    action VARCHAR(50) NOT NULL COMMENT 'Action name',
    target_type VARCHAR(50) NULL COMMENT 'Target type',
    target_id INT UNSIGNED NULL COMMENT 'Target ID',
    detail JSON NULL COMMENT 'Detail payload',
    ip_address VARCHAR(45) NULL COMMENT 'IP address',
    user_agent VARCHAR(500) NULL COMMENT 'User agent',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Created time',

    KEY idx_user_id (user_id),
    KEY idx_module (module),
    KEY idx_action (action),
    KEY idx_created_at (created_at),

    CONSTRAINT fk_ol_user
        FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='Operation logs';

-- ============================================================
-- 9. System configs
-- ============================================================
CREATE TABLE IF NOT EXISTS system_configs (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY COMMENT 'Config ID',
    config_key VARCHAR(100) NOT NULL COMMENT 'Config key',
    config_value TEXT NOT NULL COMMENT 'Config value',
    config_type ENUM('string', 'int', 'float', 'bool', 'json') NOT NULL DEFAULT 'string' COMMENT 'Config type',
    description VARCHAR(500) NULL COMMENT 'Description',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT 'Created time',
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT 'Updated time',

    UNIQUE KEY uk_config_key (config_key)
) ENGINE=InnoDB
DEFAULT CHARSET=utf8mb4
COLLATE=utf8mb4_unicode_ci
COMMENT='System configs';

-- ============================================================
-- Seed data
-- ============================================================

INSERT INTO users (username, password_hash, role, is_active)
VALUES ('admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.qO.1BoWBPfGKWe', 'admin', 1)
ON DUPLICATE KEY UPDATE username = VALUES(username);

INSERT INTO system_configs (config_key, config_value, config_type, description) VALUES
('vector_k', '8', 'int', 'Vector retrieval top-k'),
('final_k', '5', 'int', 'Final document count'),
('faq_exact_match_threshold', '0.80', 'float', 'FAQ exact match threshold'),
('faq_fuzzy_match_threshold', '0.70', 'float', 'FAQ fuzzy match threshold'),
('rerank_top_k', '5', 'int', 'Rerank top-k'),
('rerank_score_threshold', '0.30', 'float', 'Rerank score threshold')
ON DUPLICATE KEY UPDATE config_key = VALUES(config_key);

INSERT INTO web_users (id, username, phone, nickname, password_hash, is_active) VALUES
(1, 'test_user', '13800138001', '测试用户', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.qO.1BoWBPfGKWe', 1),
(2, 'tea_lover', '13800138002', '茶叶爱好者', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.qO.1BoWBPfGKWe', 1),
(3, 'guest_user', NULL, '游客用户', NULL, 1)
ON DUPLICATE KEY UPDATE username = VALUES(username);

INSERT INTO user_sessions (
    session_id,
    user_id,
    title,
    summary,
    source,
    message_count,
    turn_count,
    last_message_at,
    last_user_message,
    last_ai_message
) VALUES
('sess_20260329_001', 1, '关于龙井茶的问题', '用户咨询龙井茶特点、冲泡和价格。', 'web', 6, 3, '2026-03-29 10:12:00', '龙井茶的价格大概是多少？', '龙井茶价格会因产地和等级波动。'),
('sess_20260329_002', 1, '普洱茶冲泡方法', '用户咨询普洱茶的冲泡和保存。', 'web', 4, 2, '2026-03-29 11:20:00', '普洱茶有保质期吗？', '普洱茶在合适条件下可以长期保存。'),
('sess_20260329_003', 2, '铁观音产地咨询', '用户咨询铁观音产地、分类和保存。', 'web', 8, 4, '2026-03-29 14:36:00', '铁观音可以泡几次？', '铁观音通常可以冲泡 7 到 10 次。'),
('sess_20260329_004', NULL, '匿名会话', '匿名用户的欢迎对话。', 'web', 2, 1, '2026-03-29 16:05:00', '你好', '您好，我是茶叶知识问答助手。')
ON DUPLICATE KEY UPDATE title = VALUES(title);

INSERT INTO session_messages (
    session_id,
    user_id,
    request_id,
    parent_message_id,
    sender,
    role,
    message_index,
    content,
    content_type,
    strategy,
    sources,
    response_time_ms,
    token_count,
    metadata,
    created_at
) VALUES
('sess_20260329_001', 1, 'req_20260329_001', NULL, 'user', 'user', 1, '龙井茶有什么特点？', 'text', NULL, NULL, NULL, NULL, NULL, '2026-03-29 10:00:00'),
('sess_20260329_001', 1, 'req_20260329_001', NULL, 'assistant', 'assistant', 2, '龙井茶是中国十大名茶之一，具有色绿、香郁、味甘、形美的特点。', 'text', 'faq_exact', JSON_ARRAY('FAQ知识库'), 520, 85, JSON_OBJECT('strategy_display', 'faq_exact'), '2026-03-29 10:00:01'),
('sess_20260329_001', 1, 'req_20260329_002', NULL, 'user', 'user', 3, '龙井茶怎么冲泡最好？', 'text', NULL, NULL, NULL, NULL, NULL, '2026-03-29 10:06:00'),
('sess_20260329_001', 1, 'req_20260329_002', NULL, 'assistant', 'assistant', 4, '建议使用 80 到 85 摄氏度的水温，玻璃杯或盖碗都比较合适。', 'text', 'doc_retrieval', JSON_ARRAY('文档知识库'), 680, 120, JSON_OBJECT('strategy_display', 'doc_retrieval'), '2026-03-29 10:06:01'),
('sess_20260329_001', 1, 'req_20260329_003', NULL, 'user', 'user', 5, '龙井茶的价格大概是多少？', 'text', NULL, NULL, NULL, NULL, NULL, '2026-03-29 10:12:00'),
('sess_20260329_001', 1, 'req_20260329_003', NULL, 'assistant', 'assistant', 6, '龙井茶价格会因产地、采摘时间和等级差异而变化，建议按预算和渠道综合选择。', 'text', 'faq_fuzzy', JSON_ARRAY('FAQ知识库', '价格说明文档'), 450, 95, JSON_OBJECT('strategy_display', 'faq_fuzzy'), '2026-03-29 10:12:01'),
('sess_20260329_002', 1, 'req_20260329_004', NULL, 'user', 'user', 1, '普洱茶应该怎么泡？', 'text', NULL, NULL, NULL, NULL, NULL, '2026-03-29 11:10:00'),
('sess_20260329_002', 1, 'req_20260329_004', NULL, 'assistant', 'assistant', 2, '普洱茶建议使用沸水冲泡，先洗茶，再根据生茶或熟茶调整浸泡时间。', 'text', 'doc_retrieval', JSON_ARRAY('冲泡指南'), 720, 150, JSON_OBJECT('strategy_display', 'doc_retrieval'), '2026-03-29 11:10:01'),
('sess_20260329_002', 1, 'req_20260329_005', NULL, 'user', 'user', 3, '普洱茶有保质期吗？', 'text', NULL, NULL, NULL, NULL, NULL, '2026-03-29 11:20:00'),
('sess_20260329_002', 1, 'req_20260329_005', NULL, 'assistant', 'assistant', 4, '普洱茶在干燥、通风、无异味的环境中可以长期保存。', 'text', 'faq_exact', JSON_ARRAY('FAQ知识库'), 380, 78, JSON_OBJECT('strategy_display', 'faq_exact'), '2026-03-29 11:20:01'),
('sess_20260329_003', 2, 'req_20260329_006', NULL, 'user', 'user', 1, '铁观音产自哪里？', 'text', NULL, NULL, NULL, NULL, NULL, '2026-03-29 14:00:00'),
('sess_20260329_003', 2, 'req_20260329_006', NULL, 'assistant', 'assistant', 2, '铁观音原产于福建安溪，是中国著名乌龙茶之一。', 'text', 'faq_exact', JSON_ARRAY('FAQ知识库'), 410, 82, JSON_OBJECT('strategy_display', 'faq_exact'), '2026-03-29 14:00:01'),
('sess_20260329_003', 2, 'req_20260329_007', NULL, 'user', 'user', 3, '铁观音是绿茶还是乌龙茶？', 'text', NULL, NULL, NULL, NULL, NULL, '2026-03-29 14:12:00'),
('sess_20260329_003', 2, 'req_20260329_007', NULL, 'assistant', 'assistant', 4, '铁观音属于乌龙茶，是半发酵茶。', 'text', 'faq_exact', JSON_ARRAY('FAQ知识库'), 350, 70, JSON_OBJECT('strategy_display', 'faq_exact'), '2026-03-29 14:12:01'),
('sess_20260329_003', 2, 'req_20260329_008', NULL, 'user', 'user', 5, '铁观音怎么保存？', 'text', NULL, NULL, NULL, NULL, NULL, '2026-03-29 14:24:00'),
('sess_20260329_003', 2, 'req_20260329_008', NULL, 'assistant', 'assistant', 6, '建议密封、避光、干燥、低温保存，避免与异味物品放在一起。', 'text', 'doc_retrieval', JSON_ARRAY('保存指南'), 580, 110, JSON_OBJECT('strategy_display', 'doc_retrieval'), '2026-03-29 14:24:01'),
('sess_20260329_003', 2, 'req_20260329_009', NULL, 'user', 'user', 7, '铁观音可以泡几次？', 'text', NULL, NULL, NULL, NULL, NULL, '2026-03-29 14:36:00'),
('sess_20260329_003', 2, 'req_20260329_009', NULL, 'assistant', 'assistant', 8, '铁观音一般可以冲泡 7 到 10 次，好的茶耐泡度更高。', 'text', 'faq_fuzzy', JSON_ARRAY('FAQ知识库'), 420, 88, JSON_OBJECT('strategy_display', 'faq_fuzzy'), '2026-03-29 14:36:01'),
('sess_20260329_004', NULL, 'req_20260329_010', NULL, 'anonymous', 'user', 1, '你好', 'text', NULL, NULL, NULL, NULL, NULL, '2026-03-29 16:05:00'),
('sess_20260329_004', NULL, 'req_20260329_010', NULL, 'assistant', 'assistant', 2, '您好，我是茶叶知识问答助手，有什么可以帮您？', 'text', 'chitchat', JSON_ARRAY(), 280, 45, JSON_OBJECT('strategy_display', 'chitchat'), '2026-03-29 16:05:01')
ON DUPLICATE KEY UPDATE content = VALUES(content);

INSERT INTO chat_logs (
    session_id,
    user_id,
    request_id,
    sender,
    user_query,
    ai_response,
    strategy,
    sources,
    response_time_ms,
    token_count,
    error_message,
    created_at
) VALUES
('sess_20260329_001', 1, 'req_20260329_001', 'user', '龙井茶有什么特点？', '龙井茶是中国十大名茶之一，具有色绿、香郁、味甘、形美的特点。', 'faq_exact', JSON_ARRAY('FAQ知识库'), 520, 85, NULL, '2026-03-29 10:00:01'),
('sess_20260329_001', 1, 'req_20260329_002', 'user', '龙井茶怎么冲泡最好？', '建议使用 80 到 85 摄氏度的水温，玻璃杯或盖碗都比较合适。', 'doc_retrieval', JSON_ARRAY('文档知识库'), 680, 120, NULL, '2026-03-29 10:06:01'),
('sess_20260329_001', 1, 'req_20260329_003', 'user', '龙井茶的价格大概是多少？', '龙井茶价格会因产地、采摘时间和等级差异而变化，建议按预算和渠道综合选择。', 'faq_fuzzy', JSON_ARRAY('FAQ知识库', '价格说明文档'), 450, 95, NULL, '2026-03-29 10:12:01'),
('sess_20260329_002', 1, 'req_20260329_004', 'user', '普洱茶应该怎么泡？', '普洱茶建议使用沸水冲泡，先洗茶，再根据生茶或熟茶调整浸泡时间。', 'doc_retrieval', JSON_ARRAY('冲泡指南'), 720, 150, NULL, '2026-03-29 11:10:01'),
('sess_20260329_002', 1, 'req_20260329_005', 'user', '普洱茶有保质期吗？', '普洱茶在干燥、通风、无异味的环境中可以长期保存。', 'faq_exact', JSON_ARRAY('FAQ知识库'), 380, 78, NULL, '2026-03-29 11:20:01'),
('sess_20260329_003', 2, 'req_20260329_006', 'user', '铁观音产自哪里？', '铁观音原产于福建安溪，是中国著名乌龙茶之一。', 'faq_exact', JSON_ARRAY('FAQ知识库'), 410, 82, NULL, '2026-03-29 14:00:01'),
('sess_20260329_003', 2, 'req_20260329_007', 'user', '铁观音是绿茶还是乌龙茶？', '铁观音属于乌龙茶，是半发酵茶。', 'faq_exact', JSON_ARRAY('FAQ知识库'), 350, 70, NULL, '2026-03-29 14:12:01'),
('sess_20260329_003', 2, 'req_20260329_008', 'user', '铁观音怎么保存？', '建议密封、避光、干燥、低温保存，避免与异味物品放在一起。', 'doc_retrieval', JSON_ARRAY('保存指南'), 580, 110, NULL, '2026-03-29 14:24:01'),
('sess_20260329_003', 2, 'req_20260329_009', 'user', '铁观音可以泡几次？', '铁观音一般可以冲泡 7 到 10 次，好的茶耐泡度更高。', 'faq_fuzzy', JSON_ARRAY('FAQ知识库'), 420, 88, NULL, '2026-03-29 14:36:01'),
('sess_20260329_004', NULL, 'req_20260329_010', 'anonymous', '你好', '您好，我是茶叶知识问答助手，有什么可以帮您？', 'chitchat', JSON_ARRAY(), 280, 45, NULL, '2026-03-29 16:05:01')
ON DUPLICATE KEY UPDATE user_query = VALUES(user_query);

-- ============================================================
-- Validation output
-- ============================================================
SELECT '========================================' AS '';
SELECT 'Database initialization completed.' AS message;
SELECT 'Version: 2.0.0' AS version;
SELECT '========================================' AS '';
SELECT 'Created tables:' AS '';
SHOW TABLES;
SELECT '========================================' AS '';
SELECT 'Default admin user:' AS '';
SELECT id, username, role, is_active, created_at FROM users WHERE username = 'admin';
SELECT '========================================' AS '';
SELECT 'Sample web users:' AS '';
SELECT id, username, nickname, phone, created_at FROM web_users;
SELECT '========================================' AS '';
SELECT 'Sample sessions:' AS '';
SELECT session_id, user_id, title, message_count, turn_count, last_message_at FROM user_sessions;
SELECT '========================================' AS '';
SELECT 'Sample session messages (first 10 rows):' AS '';
SELECT id, session_id, role, message_index, LEFT(content, 30) AS content_preview, created_at
FROM session_messages
ORDER BY session_id, message_index
LIMIT 10;
SELECT '========================================' AS '';
SELECT 'Sample chat logs (first 5 rows):' AS '';
SELECT id, session_id, LEFT(user_query, 30) AS query_preview, strategy, created_at
FROM chat_logs
LIMIT 5;
SELECT '========================================' AS '';
SELECT 'Default system configs:' AS '';
SELECT config_key, config_value, config_type FROM system_configs;
