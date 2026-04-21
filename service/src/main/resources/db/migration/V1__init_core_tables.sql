CREATE TABLE IF NOT EXISTS wechat_users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_name VARCHAR(255) NOT NULL UNIQUE,
    user_type VARCHAR(20) NOT NULL,
    nick_name VARCHAR(255),
    alias VARCHAR(255),
    remark VARCHAR(255),
    is_friend BOOLEAN,
    level VARCHAR(10),
    description TEXT,
    is_starred BOOLEAN NOT NULL DEFAULT 0,
    last_msg_time TIMESTAMP,
    last_msg_content VARCHAR(500),
    unread_count INTEGER NOT NULL DEFAULT 0,
    owner_wxid VARCHAR(255),
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    wechat_seq BIGINT UNIQUE,
    wechat_msg_id BIGINT,
    talker_id INTEGER NOT NULL,
    talker_wxid VARCHAR(255) NOT NULL,
    is_chatroom BOOLEAN NOT NULL DEFAULT 0,
    sender_wxid VARCHAR(255),
    sender_name VARCHAR(255),
    is_self BOOLEAN NOT NULL DEFAULT 0,
    msg_type INTEGER NOT NULL,
    sub_type INTEGER NOT NULL DEFAULT 0,
    content TEXT,
    is_read BOOLEAN NOT NULL DEFAULT 0,
    is_recommended BOOLEAN NOT NULL DEFAULT 0,
    msg_time TIMESTAMP NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ai_configs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) NOT NULL,
    provider VARCHAR(20) NOT NULL,
    base_url VARCHAR(500) NOT NULL,
    api_key VARCHAR(500) NOT NULL,
    model VARCHAR(120) NOT NULL,
    temperature DOUBLE NOT NULL DEFAULT 0.7,
    max_tokens INTEGER NOT NULL DEFAULT 2000,
    timeout INTEGER NOT NULL DEFAULT 30,
    system_prompt TEXT,
    is_active BOOLEAN NOT NULL DEFAULT 0,
    last_test_at TIMESTAMP,
    last_test_result VARCHAR(50),
    total_calls INTEGER NOT NULL DEFAULT 0,
    total_tokens INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ai_personas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) NOT NULL,
    icon VARCHAR(16),
    description TEXT NOT NULL,
    tone_examples TEXT,
    do_list TEXT,
    dont_list TEXT,
    is_preset BOOLEAN NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ai_persona_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    persona_id INTEGER NOT NULL,
    contact_id INTEGER,
    profile_version INTEGER NOT NULL DEFAULT 1,
    summary_json TEXT NOT NULL,
    source_message_count INTEGER NOT NULL DEFAULT 0,
    sample_pairs INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ai_persona_corrections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    persona_id INTEGER NOT NULL,
    contact_id INTEGER,
    scope VARCHAR(20) NOT NULL,
    field_path VARCHAR(200) NOT NULL,
    old_value_json TEXT,
    new_value_json TEXT NOT NULL,
    source_text TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ai_recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    provider VARCHAR(50),
    model VARCHAR(120),
    style VARCHAR(50),
    recommendation TEXT NOT NULL,
    is_accepted BOOLEAN NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ai_recommendation_usages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    message_id INTEGER NOT NULL,
    style VARCHAR(50),
    recommendations TEXT,
    selected_index INTEGER,
    is_accepted BOOLEAN NOT NULL DEFAULT 0,
    generated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    accepted_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ai_recommend_modes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id INTEGER,
    mode VARCHAR(20) NOT NULL DEFAULT 'recommend',
    enabled BOOLEAN NOT NULL DEFAULT 1,
    confidence_threshold DOUBLE NOT NULL DEFAULT 0.85,
    cooldown_seconds INTEGER NOT NULL DEFAULT 120,
    allow_auto_send BOOLEAN NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ai_call_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    trace_id VARCHAR(64) NOT NULL,
    scene VARCHAR(50) NOT NULL,
    config_id INTEGER,
    provider VARCHAR(50),
    model VARCHAR(120),
    url VARCHAR(1000) NOT NULL,
    method VARCHAR(16) NOT NULL,
    attempt_label VARCHAR(32) NOT NULL,
    attempt_index INTEGER NOT NULL,
    request_headers_json TEXT,
    request_body_json TEXT,
    response_status_code INTEGER,
    response_headers_json TEXT,
    response_body_text TEXT,
    success BOOLEAN NOT NULL DEFAULT 0,
    error_message TEXT,
    duration_ms INTEGER,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_messages_talker_id ON messages(talker_id);
CREATE INDEX IF NOT EXISTS idx_messages_msg_time ON messages(msg_time);
CREATE INDEX IF NOT EXISTS idx_ai_profiles_persona ON ai_persona_profiles(persona_id);
CREATE INDEX IF NOT EXISTS idx_ai_profiles_contact ON ai_persona_profiles(contact_id);
CREATE INDEX IF NOT EXISTS idx_ai_recommendations_message ON ai_recommendations(message_id);
CREATE INDEX IF NOT EXISTS idx_ai_recommendation_usages_user ON ai_recommendation_usages(user_id);
CREATE INDEX IF NOT EXISTS idx_ai_recommend_modes_contact ON ai_recommend_modes(contact_id);
