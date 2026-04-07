# Tea Bot API Interface Spec

## 1. Overview

This document reflects the current two-service architecture:

- `admin_backend`: `http://localhost:8001`
- `advanced_rag`: `http://localhost:8000`

Current design:

- `8001` manages admin APIs, knowledge management, session metadata, chat history persistence, and user-facing session management APIs.
- `8000` handles chat generation and RAG retrieval.
- User-facing chat requests should carry a stable `session_id`.
- Conversation history is persisted in MySQL using:
  - `user_sessions`
  - `session_messages`
  - `chat_logs`

## 2. Common Response Format

### Success

```json
{
  "code": 200,
  "message": "success",
  "data": {},
  "timestamp": "2026-04-01T10:00:00.000000"
}
```

### Paginated

```json
{
  "code": 200,
  "message": "query success",
  "data": [],
  "total": 10,
  "page": 1,
  "page_size": 20,
  "total_pages": 1,
  "timestamp": "2026-04-01T10:00:00.000000"
}
```

### Error

```json
{
  "code": 422,
  "message": "validation failed",
  "data": {
    "errors": []
  },
  "timestamp": "2026-04-01T10:00:00.000000"
}
```

## 3. Session Model

### 3.1 Concepts

- `user_id`: the owner of multiple sessions
- `session_id`: one conversation window
- `session_messages`: the canonical message history
- `chat_logs`: one request/response pair for admin analytics

### 3.2 Recommended User Flow

1. User clicks "new chat"
2. Frontend calls `POST /api/chat-sessions` on `8001`
3. Frontend gets a new `session_id`
4. Frontend sends chat messages to `8000` with that `session_id`
5. `8000` generates the answer and reports the conversation back to `8001`

## 4. User Session APIs (`8001`)

Base path: `/api/chat-sessions`

These APIs are for user-facing session management and can be used by the customer chat frontend.

### 4.1 Create Session

- Method: `POST`
- URL: `http://localhost:8001/api/chat-sessions`

Request body:

```json
{
  "user_id": 1,
  "title": "新会话",
  "source": "web"
}
```

Notes:

- `user_id` is optional
- `session_id` can also be supplied manually, but server-generated IDs are recommended
- `source` defaults to `web`

Response:

```json
{
  "code": 200,
  "message": "Session created",
  "data": {
    "id": 1,
    "session_id": "sess_49a4ed5d398e4d8bb6ab3e34",
    "user_id": 1,
    "title": "新会话",
    "summary": null,
    "source": "web",
    "message_count": 0,
    "turn_count": 0,
    "last_message_at": null,
    "last_user_message": null,
    "last_ai_message": null,
    "pinned_at": null,
    "is_archived": false,
    "is_deleted": false,
    "created_at": "2026-04-01T10:00:00",
    "updated_at": "2026-04-01T10:00:00"
  },
  "timestamp": "2026-04-01T10:00:00.000000"
}
```

### 4.2 List Sessions

- Method: `GET`
- URL: `http://localhost:8001/api/chat-sessions?user_id=1&page=1&page_size=20`

Query params:

- `user_id`: optional
- `page`
- `page_size`
- `include_archived`
- `include_deleted`

### 4.3 Get Session Detail and Messages

- Method: `GET`
- URL: `http://localhost:8001/api/chat-sessions/{session_id}?page=1&page_size=100`

Response:

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "session": {
      "id": 1,
      "session_id": "sess_49a4ed5d398e4d8bb6ab3e34",
      "user_id": 1,
      "title": "绿茶问题",
      "summary": null,
      "source": "web",
      "message_count": 4,
      "turn_count": 2,
      "last_message_at": "2026-04-01T10:05:21",
      "last_user_message": "绿茶和红茶有什么区别？",
      "last_ai_message": "绿茶是不发酵茶，红茶是全发酵茶。",
      "pinned_at": null,
      "is_archived": false,
      "is_deleted": false,
      "created_at": "2026-04-01T10:00:00",
      "updated_at": "2026-04-01T10:05:21"
    },
    "messages": [
      {
        "id": 101,
        "session_id": "sess_49a4ed5d398e4d8bb6ab3e34",
        "request_id": "40f11110-4f83-44d5-87b3-3d672b5f8d4f",
        "sender": "user_001",
        "role": "user",
        "message_index": 1,
        "content": "什么是绿茶？",
        "content_type": "text",
        "strategy": null,
        "sources": null,
        "response_time_ms": null,
        "token_count": null,
        "metadata": {
          "stream": true
        },
        "created_at": "2026-04-01T10:01:10"
      },
      {
        "id": 102,
        "session_id": "sess_49a4ed5d398e4d8bb6ab3e34",
        "request_id": "40f11110-4f83-44d5-87b3-3d672b5f8d4f",
        "sender": "assistant",
        "role": "assistant",
        "message_index": 2,
        "content": "绿茶是不发酵茶，核心工艺在于杀青。",
        "content_type": "text",
        "strategy": "faq_exact",
        "sources": ["FAQ知识库"],
        "response_time_ms": 428,
        "token_count": null,
        "metadata": {
          "stream": true
        },
        "created_at": "2026-04-01T10:01:11"
      }
    ],
    "total": 4,
    "page": 1,
    "page_size": 100
  },
  "timestamp": "2026-04-01T10:10:00.000000"
}
```

### 4.4 Update Session

- Method: `PATCH`
- URL: `http://localhost:8001/api/chat-sessions/{session_id}`

Request body:

```json
{
  "title": "绿茶问题",
  "summary": "用户咨询绿茶定义和分类",
  "is_archived": false,
  "pinned": false
}
```

### 4.5 Delete Session

- Method: `DELETE`
- URL: `http://localhost:8001/api/chat-sessions/{session_id}`

Notes:

- This is a soft delete at the session level
- Related `session_messages` and `chat_logs` are retained for analytics unless later purged

### 4.6 Claim Anonymous Sessions After Login

- Method: `POST`
- URL: `http://localhost:8001/api/chat-sessions/claim`
- Header: `Authorization: Bearer <web_user_access_token>`

Request body:

```json
{
  "session_ids": [
    "sess_guest_001",
    "sess_guest_002"
  ]
}
```

Response:

```json
{
  "code": 200,
  "message": "会话归档成功",
  "data": {
    "claimed_count": 2
  },
  "timestamp": "2026-04-01T10:12:00.000000"
}
```

Notes:

- This endpoint is used right after web user login
- Only anonymous sessions with `user_id = null` will be claimed
- Claimed sessions will belong to the current logged-in web user

## 5. Web User Auth APIs (`8001`)

Base path: `/api/web-auth`

These APIs are for the customer-facing web page, not for admin operators.

### 5.1 Register Web User

- Method: `POST`
- URL: `http://localhost:8001/api/web-auth/register`

Request body:

```json
{
  "username": "tea_user_01",
  "phone": "13800138000",
  "nickname": "茶友A",
  "password": "Tea12345"
}
```

### 5.2 Login Web User

- Method: `POST`
- URL: `http://localhost:8001/api/web-auth/login`

Request body:

```json
{
  "account": "tea_user_01",
  "password": "Tea12345"
}
```

Response:

```json
{
  "code": 200,
  "message": "登录成功",
  "data": {
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer",
    "expires_in": 86400,
    "user_id": 1,
    "username": "tea_user_01",
    "nickname": "茶友A",
    "avatar_url": null
  },
  "timestamp": "2026-04-01T10:13:00.000000"
}
```

### 5.3 Get Current Web User

- Method: `GET`
- URL: `http://localhost:8001/api/web-auth/me`
- Header: `Authorization: Bearer <web_user_access_token>`

## 6. Chat APIs (`8000`)

### 5.1 Sync Chat

- Method: `POST`
- URL: `http://localhost:8000/api/chat/ai`

Request body:

```json
{
  "message": "什么是绿茶？",
  "session_id": "sess_49a4ed5d398e4d8bb6ab3e34",
  "user_id": 1,
  "sender": "user_001",
  "session_title": "绿茶问题",
  "stream": false
}
```

Notes:

- `session_id` is strongly recommended
- `sender` is kept for compatibility and client identity
- `session_title` is optional and useful when the first turn creates semantic context for the session

Response:

```json
{
  "success": true,
  "answer": "绿茶是不发酵茶，制作工艺关键在于杀青。",
  "sources": ["FAQ知识库"],
  "strategy": "faq_exact",
  "timestamp": "2026-04-01T10:15:00.000000"
}
```

### 5.2 Streaming Chat

- Method: `POST`
- URL: `http://localhost:8000/api/chat/ai/stream`
- Content-Type: `application/json`

Request body:

```json
{
  "message": "绿茶和红茶有什么区别？",
  "session_id": "sess_49a4ed5d398e4d8bb6ab3e34",
  "user_id": 1,
  "sender": "user_001",
  "session_title": "绿茶问题",
  "stream": true
}
```

Notes:

- The response body is streamed plain text
- At the end of the stream, the service may append:

```text
[参考来源: FAQ知识库, 文档知识库]
```

### 5.3 Clear In-Memory Cache for One Session

- Method: `POST`
- URL: `http://localhost:8000/api/session/clear`

Request body:

```json
{
  "session_id": "sess_49a4ed5d398e4d8bb6ab3e34"
}
```

Notes:

- This only clears the in-memory cache on `8000`
- Persisted history in MySQL remains intact

## 7. Log APIs (`8001`)

Base path: `/api/logs`

### 6.1 List Logs

- Method: `GET`
- URL:

```text
http://localhost:8001/api/logs?page=1&page_size=20&session_id=sess_49a4ed5d398e4d8bb6ab3e34&strategy=faq_exact
```

Supported filters:

- `session_id`
- `sender`
- `strategy`
- `start_date`
- `end_date`
- `keyword`

Response item:

```json
{
  "id": 5001,
  "session_id": "sess_49a4ed5d398e4d8bb6ab3e34",
  "user_id": 1,
  "request_id": "40f11110-4f83-44d5-87b3-3d672b5f8d4f",
  "user_query": "什么是绿茶？",
  "ai_response": "绿茶是不发酵茶，核心工艺在于杀青。",
  "strategy": "faq_exact",
  "sources": ["FAQ知识库"],
  "sender": "user_001",
  "response_time_ms": 428,
  "token_count": null,
  "error_message": null,
  "created_at": "2026-04-01T10:01:11"
}
```

## 8. Internal APIs (`8001`, internal use only)

These APIs are used by `advanced_rag` and should not be called by browsers directly.

### 7.1 Ingest Chat Log

- Method: `POST`
- URL: `http://localhost:8001/api/internal/rag/logs`
- Header: `X-Internal-Token: <shared-token>`

### 7.2 Get Session History for RAG

- Method: `GET`
- URL: `http://localhost:8001/api/internal/rag/logs/sessions/{session_id}/history?limit=6`
- Header: `X-Internal-Token: <shared-token>`

Response:

```json
{
  "code": 200,
  "message": "success",
  "data": {
    "session_id": "sess_49a4ed5d398e4d8bb6ab3e34",
    "history": [
      {
        "role": "user",
        "content": "什么是绿茶？"
      },
      {
        "role": "assistant",
        "content": "绿茶是不发酵茶，核心工艺在于杀青。"
      }
    ]
  },
  "timestamp": "2026-04-01T10:20:00.000000"
}
```

## 9. Frontend Integration Notes

### 8.1 Recommended Customer Chat Frontend Logic

1. Call `POST /api/chat-sessions` to create a session when user clicks "new chat"
2. Save the returned `session_id` in frontend state
3. Send chat requests to `8000` with `session_id`
4. Load session detail from `GET /api/chat-sessions/{session_id}` when switching sessions
5. If user logs in, call `POST /api/chat-sessions/claim` to bind local anonymous sessions to the account
6. After login, use `GET /api/chat-sessions` with the web user token to load the user-owned session list
7. Rename the session after the first user message if the current title is generic

### 8.2 Anonymous User Strategy

If the customer frontend has no login yet:

- `user_id` can be omitted
- Store the created `session_id` list in browser local storage
- Use `GET /api/chat-sessions/{session_id}` for reloading history for locally known sessions

### 8.3 Current Architectural Rule

- `8000` is the only RAG runtime holder
- `8001` is the owner of session metadata and persisted history
- Browsers should not call `8001` internal endpoints
