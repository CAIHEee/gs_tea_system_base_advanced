import os
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

os.environ["APP_ENV"] = "testing"
os.environ["DEBUG"] = "false"
os.environ["DEV_AUTH_BYPASS_ENABLED"] = "false"


def main() -> int:
    app = None
    db_session = None
    try:
        from app.database import Base, get_db, load_model_metadata
        from app.dependencies import require_admin, require_operator_or_admin
        from app.main import app
        from app.models.knowledge_version import KnowledgeType, KnowledgeVersion
        from app.models.user import User
        from app.services import knowledge_service

        load_model_metadata()

        test_engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

        Base.metadata.drop_all(bind=test_engine)
        Base.metadata.create_all(bind=test_engine)
        db_session = TestingSessionLocal()

        admin_user = User(
            id=1,
            username="admin",
            password_hash="hashed",
            role="admin",
            is_active=True,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )
        operator_user = User(
            id=2,
            username="operator",
            password_hash="hashed",
            role="operator",
            is_active=True,
            created_at=datetime.now(),
            updated_at=datetime.now(),
        )

        from app import main as app_main

        app_main.init_db = lambda: None

        def override_get_db():
            try:
                yield db_session
            finally:
                pass

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[require_admin] = lambda: admin_user
        app.dependency_overrides[require_operator_or_admin] = lambda: operator_user

        class FakeResponse:
            def __init__(self, payload, status_code=200):
                self.status_code = status_code
                self._payload = payload
                self.content = b"json"
                self.text = ""

            def json(self):
                return self._payload

        class FakeKnowledgeHttpClient:
            def __init__(self, timeout=None):
                self.timeout = timeout

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

            def request(self, method, url, headers=None, params=None, json=None, files=None, data=None):
                captured_requests.append(
                    {
                        "method": method,
                        "url": url,
                        "headers": headers or {},
                        "params": params,
                        "json": json,
                        "files": files,
                        "data": data,
                    }
                )
                path = urlparse(url).path
                if method == "GET" and path == "/api/admin/knowledge/faq/export":
                    return FakeResponse(
                        {
                            "type": "faq",
                            "exported_at": "2026-04-08T10:30:00Z",
                            "total_count": 2,
                            "items": [
                                {
                                    "id": "faq-1",
                                    "question": "How to brew black tea?",
                                    "answer": "Use water around 90C.",
                                    "source": "faq_database",
                                    "created_at": "2026-04-08T10:00:00Z",
                                },
                                {
                                    "id": "faq-2",
                                    "question": "How to store green tea?",
                                    "answer": "Keep it sealed and cool.",
                                    "source": "faq_database",
                                    "created_at": "2026-04-08T10:01:00Z",
                                },
                            ],
                        }
                    )
                if method == "GET" and path == "/api/admin/knowledge/documents/export":
                    return FakeResponse(
                        {
                            "type": "document",
                            "exported_at": "2026-04-08T10:31:00Z",
                            "total_count": 1,
                            "items": [
                                {
                                    "id": "doc-1",
                                    "content": "This is a document chunk.",
                                    "source": "tea-guide.md",
                                    "created_at": "2026-04-08T10:02:00Z",
                                    "metadata": {"source": "tea-guide.md", "title": "tea-guide"},
                                }
                            ],
                        }
                    )
                if method == "POST" and path == "/api/admin/knowledge/documents/text":
                    return FakeResponse(
                        {
                            "version_id": "ignored-by-admin-backend",
                            "version": "rag-doc-v2",
                            "imported_count": 1,
                            "total_count": 1,
                        }
                    )
                if method == "DELETE" and path == "/api/admin/knowledge/documents/source/same-source.md":
                    return FakeResponse(
                        {
                            "success": True,
                            "deleted_count": 2,
                            "source": "same-source.md",
                            "task_id": "task-delete-source",
                        }
                    )
                raise AssertionError(f"Unexpected outbound request: method={method} path={path}")

        captured_requests = []
        original_client = knowledge_service.httpx.Client
        knowledge_service.httpx.Client = FakeKnowledgeHttpClient

        try:
            with TestClient(app) as client:
                faq_export = client.get("/api/knowledge/faq/export")
                doc_export = client.get("/api/knowledge/documents/export")
                doc_replace = client.post(
                    "/api/knowledge/documents/text",
                    json={
                        "text": "Replaced document body",
                        "title": "rebuilt-doc",
                        "source": "rebuilt-doc.md",
                        "description": "replace all docs",
                        "replace_all": True,
                    },
                )
                delete_by_source = client.delete("/api/knowledge/documents/source/same-source.md")
        finally:
            knowledge_service.httpx.Client = original_client

        faq_payload = faq_export.json()
        doc_export_payload = doc_export.json()
        doc_replace_payload = doc_replace.json()
        delete_payload = delete_by_source.json()
        versions = db_session.query(KnowledgeVersion).order_by(KnowledgeVersion.id.asc()).all()

        faq_ok = (
            faq_export.status_code == 200
            and faq_payload["data"]["type"] == "faq"
            and faq_payload["data"]["total_count"] == 2
            and faq_payload["data"]["items"][0]["question"] == "How to brew black tea?"
        )
        doc_export_ok = (
            doc_export.status_code == 200
            and doc_export_payload["data"]["type"] == "document"
            and doc_export_payload["data"]["total_count"] == 1
            and doc_export_payload["data"]["items"][0]["source"] == "tea-guide.md"
        )
        doc_replace_ok = (
            doc_replace.status_code == 200
            and doc_replace_payload["data"]["imported_count"] == 1
            and doc_replace_payload["data"]["total_count"] == 1
            and len(versions) == 1
            and versions[0].type == KnowledgeType.DOCUMENT.value
            and versions[0].description == "replace all docs"
            and versions[0].record_count == 1
            and versions[0].file_path == "rebuilt-doc"
        )
        delete_ok = (
            delete_by_source.status_code == 200
            and delete_payload["data"]["deleted_count"] == 2
            and delete_payload["data"]["source"] == "same-source.md"
        )
        outbound_ok = (
            len(captured_requests) == 4
            and urlparse(captured_requests[0]["url"]).path == "/api/admin/knowledge/faq/export"
            and urlparse(captured_requests[1]["url"]).path == "/api/admin/knowledge/documents/export"
            and urlparse(captured_requests[2]["url"]).path == "/api/admin/knowledge/documents/text"
            and captured_requests[2]["json"]["replace_all"] is True
            and urlparse(captured_requests[3]["url"]).path == "/api/admin/knowledge/documents/source/same-source.md"
            and all("X-Internal-Token" in item["headers"] for item in captured_requests)
        )

        print(f"faq_export_status={faq_export.status_code}")
        print(f"doc_export_status={doc_export.status_code}")
        print(f"doc_replace_status={doc_replace.status_code}")
        print(f"delete_by_source_status={delete_by_source.status_code}")

        if faq_ok and doc_export_ok and doc_replace_ok and delete_ok and outbound_ok:
            print("RESULT=PASS")
            return 0

        print("RESULT=FAIL")
        print(
            f"faq_ok={faq_ok} doc_export_ok={doc_export_ok} "
            f"doc_replace_ok={doc_replace_ok} delete_ok={delete_ok} outbound_ok={outbound_ok}"
        )
        return 1
    except Exception as exc:
        print("RESULT=FAIL")
        print(f"error={exc}")
        return 1
    finally:
        if db_session is not None:
            try:
                db_session.close()
            except Exception:
                pass
        if app is not None:
            try:
                app.dependency_overrides.clear()
            except Exception:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
