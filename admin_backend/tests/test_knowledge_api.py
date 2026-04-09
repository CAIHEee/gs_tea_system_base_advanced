from urllib.parse import urlparse

from app.models.knowledge_version import KnowledgeType, KnowledgeVersion


def _json_response(httpx_module, method: str, url: str, payload: dict, status_code: int = 200):
    request = httpx_module.Request(method, url)
    return httpx_module.Response(status_code=status_code, json=payload, request=request)


class _FakeKnowledgeHttpClient:
    def __init__(self, handler, timeout=None):
        self._handler = handler
        self.timeout = timeout

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def request(self, method, url, headers=None, params=None, json=None, files=None, data=None):
        return self._handler(
            method=method,
            url=url,
            headers=headers,
            params=params,
            json=json,
            files=files,
            data=data,
        )


def test_export_faq_endpoint_forwards_to_rag_service(client, monkeypatch):
    from app.services import knowledge_service

    captured = {}

    def fake_request(method, url, headers=None, params=None, json=None, files=None, data=None):
        captured["method"] = method
        captured["url"] = url
        captured["headers"] = headers
        return _json_response(
            knowledge_service.httpx,
            method,
            url,
            {
                "type": "faq",
                "exported_at": "2026-04-08T10:30:00Z",
                "total_count": 2,
                "items": [
                    {
                        "id": "faq-1",
                        "question": "红茶怎么泡",
                        "answer": "90度左右冲泡",
                        "source": "faq_database",
                        "created_at": "2026-04-08T10:00:00Z",
                    },
                    {
                        "id": "faq-2",
                        "question": "绿茶怎么存",
                        "answer": "密封冷藏",
                        "source": "faq_database",
                        "created_at": "2026-04-08T10:01:00Z",
                    },
                ],
            },
        )

    monkeypatch.setattr(
        knowledge_service.httpx,
        "Client",
        lambda timeout=None: _FakeKnowledgeHttpClient(fake_request, timeout=timeout),
    )

    response = client.get("/api/knowledge/faq/export")

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 200
    assert payload["data"]["type"] == "faq"
    assert payload["data"]["total_count"] == 2
    assert payload["data"]["items"][0]["question"] == "红茶怎么泡"
    assert captured["method"] == "GET"
    assert urlparse(captured["url"]).path == "/api/admin/knowledge/faq/export"
    assert "X-Internal-Token" in captured["headers"]


def test_export_documents_endpoint_forwards_to_rag_service(client, monkeypatch):
    from app.services import knowledge_service

    captured = {}

    def fake_request(method, url, headers=None, params=None, json=None, files=None, data=None):
        captured["method"] = method
        captured["url"] = url
        captured["headers"] = headers
        return _json_response(
            knowledge_service.httpx,
            method,
            url,
            {
                "type": "document",
                "exported_at": "2026-04-08T10:31:00Z",
                "total_count": 1,
                "items": [
                    {
                        "id": "doc-1",
                        "content": "这是一段文档内容",
                        "source": "tea-guide.md",
                        "created_at": "2026-04-08T10:02:00Z",
                        "metadata": {"source": "tea-guide.md", "title": "tea-guide"},
                    }
                ],
            },
        )

    monkeypatch.setattr(
        knowledge_service.httpx,
        "Client",
        lambda timeout=None: _FakeKnowledgeHttpClient(fake_request, timeout=timeout),
    )

    response = client.get("/api/knowledge/documents/export")

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 200
    assert payload["data"]["type"] == "document"
    assert payload["data"]["total_count"] == 1
    assert payload["data"]["items"][0]["source"] == "tea-guide.md"
    assert captured["method"] == "GET"
    assert urlparse(captured["url"]).path == "/api/admin/knowledge/documents/export"
    assert "X-Internal-Token" in captured["headers"]


def test_import_text_document_replace_all_forwards_and_creates_version(client, db_session, monkeypatch):
    from app.services import knowledge_service

    captured = {}

    def fake_request(method, url, headers=None, params=None, json=None, files=None, data=None):
        captured["method"] = method
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        return _json_response(
            knowledge_service.httpx,
            method,
            url,
            {
                "version_id": "ignored-by-admin-backend",
                "version": "rag-doc-v2",
                "imported_count": 1,
                "total_count": 1,
            },
        )

    monkeypatch.setattr(
        knowledge_service.httpx,
        "Client",
        lambda timeout=None: _FakeKnowledgeHttpClient(fake_request, timeout=timeout),
    )

    response = client.post(
        "/api/knowledge/documents/text",
        json={
            "text": "替换后的完整知识文档",
            "title": "rebuilt-doc",
            "source": "rebuilt-doc.md",
            "description": "replace all docs",
            "replace_all": True,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 200
    assert payload["data"]["imported_count"] == 1
    assert payload["data"]["total_count"] == 1
    assert captured["method"] == "POST"
    assert urlparse(captured["url"]).path == "/api/admin/knowledge/documents/text"
    assert captured["json"]["replace_all"] is True
    assert captured["json"]["source"] == "rebuilt-doc.md"

    versions = db_session.query(KnowledgeVersion).order_by(KnowledgeVersion.id.asc()).all()
    assert len(versions) == 1
    assert versions[0].type == KnowledgeType.DOCUMENT.value
    assert versions[0].description == "replace all docs"
    assert versions[0].record_count == 1
    assert versions[0].file_path == "rebuilt-doc"


def test_delete_document_by_source_forwards_to_rag_service(client, monkeypatch):
    from app.services import knowledge_service

    captured = {}

    def fake_request(method, url, headers=None, params=None, json=None, files=None, data=None):
        captured["method"] = method
        captured["url"] = url
        captured["headers"] = headers
        return _json_response(
            knowledge_service.httpx,
            method,
            url,
            {
                "success": True,
                "deleted_count": 2,
                "source": "same-source.md",
                "task_id": "task-delete-source",
            },
        )

    monkeypatch.setattr(
        knowledge_service.httpx,
        "Client",
        lambda timeout=None: _FakeKnowledgeHttpClient(fake_request, timeout=timeout),
    )

    response = client.delete("/api/knowledge/documents/source/same-source.md")

    assert response.status_code == 200
    payload = response.json()
    assert payload["code"] == 200
    assert payload["data"]["success"] is True
    assert payload["data"]["deleted_count"] == 2
    assert payload["data"]["source"] == "same-source.md"
    assert captured["method"] == "DELETE"
    assert urlparse(captured["url"]).path == "/api/admin/knowledge/documents/source/same-source.md"
    assert "X-Internal-Token" in captured["headers"]
