import copy
import os
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from langchain_core.documents import Document


ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def make_record(record_id: str, content: str, **metadata):
    return {
        "id": record_id,
        "document": Document(page_content=content, metadata=metadata),
    }


class FakeVectorDB:
    def __init__(self, records, active_version: str):
        self.records = list(records)
        self.active_version = active_version
        self._staging = {}

    def snapshot_records(self):
        return [
            {
                "id": item["id"],
                "document": Document(
                    page_content=item["document"].page_content,
                    metadata=copy.deepcopy(item["document"].metadata or {}),
                ),
            }
            for item in self.records
        ]

    def create_staging_version(self, prefix: str = "build"):
        version_name = f"{prefix}-test"
        self._staging[version_name] = []
        return version_name, version_name

    def build_records(self, records, target_path: str):
        self._staging[target_path] = [
            {
                "id": item["id"],
                "document": Document(
                    page_content=item["document"].page_content,
                    metadata=copy.deepcopy(item["document"].metadata or {}),
                ),
            }
            for item in records
        ]
        return len(records)

    def activate_version(self, version_name: str):
        self.records = self._staging.get(version_name, [])
        self.active_version = version_name
        return version_name

    def get_active_version(self):
        return self.active_version

    def get_count(self):
        return len(self.records)


def main() -> int:
    try:
        os.environ["INTERNAL_API_TOKEN"] = "test-internal-token"

        import main.admin_knowledge_api as knowledge_api

        faq_db = FakeVectorDB(
            records=[
                make_record(
                    "faq-old-1",
                    "旧 FAQ 问题 1",
                    question="旧 FAQ 问题 1",
                    answer="旧 FAQ 答案 1",
                    source="faq_database",
                    created_at="2026-04-08T00:00:00Z",
                ),
                make_record(
                    "faq-old-2",
                    "旧 FAQ 问题 2",
                    question="旧 FAQ 问题 2",
                    answer="旧 FAQ 答案 2",
                    source="faq_database",
                    created_at="2026-04-08T00:01:00Z",
                ),
            ],
            active_version="faq-v1",
        )
        doc_db = FakeVectorDB(
            records=[
                make_record(
                    "doc-a-1",
                    "文档 A 切片 1",
                    source="doc-a.md",
                    original_filename="doc-a.md",
                    created_at="2026-04-08T00:02:00Z",
                ),
                make_record(
                    "doc-a-2",
                    "文档 A 切片 2",
                    source="doc-a.md",
                    original_filename="doc-a.md",
                    created_at="2026-04-08T00:03:00Z",
                ),
                make_record(
                    "doc-b-1",
                    "文档 B 切片 1",
                    source="doc-b.md",
                    original_filename="doc-b.md",
                    created_at="2026-04-08T00:04:00Z",
                ),
            ],
            active_version="doc-v1",
        )

        knowledge_api._get_faq_db = lambda: faq_db
        knowledge_api._get_doc_db = lambda: doc_db
        knowledge_api._refresh_runtime_state = lambda: {
            "faq_count": faq_db.get_count(),
            "doc_count": doc_db.get_count(),
        }

        app = FastAPI()
        app.include_router(knowledge_api.router)
        headers = {"X-Internal-Token": "test-internal-token"}

        with TestClient(app) as client:
            faq_export_before = client.get("/api/admin/knowledge/faq/export", headers=headers)
            faq_import_replace = client.post(
                "/api/admin/knowledge/faq",
                headers=headers,
                json={
                    "faqs": [
                        {"question": "新 FAQ 问题", "answer": "新 FAQ 答案"},
                    ],
                    "description": "replace all faq",
                    "replace_all": True,
                },
            )
            faq_export_after = client.get("/api/admin/knowledge/faq/export", headers=headers)

            doc_export_before = client.get("/api/admin/knowledge/documents/export", headers=headers)
            doc_replace = client.post(
                "/api/admin/knowledge/documents/text",
                headers=headers,
                json={
                    "text": "全量重建后的唯一文档内容",
                    "title": "rebuilt-doc",
                    "source": "rebuilt-doc.md",
                    "description": "replace all docs",
                    "replace_all": True,
                },
            )
            doc_export_after_replace = client.get("/api/admin/knowledge/documents/export", headers=headers)

            doc_db.records = [
                make_record(
                    "doc-source-1",
                    "同源文档切片 1",
                    source="same-source.md",
                    original_filename="same-source.md",
                    created_at="2026-04-08T00:05:00Z",
                ),
                make_record(
                    "doc-source-2",
                    "同源文档切片 2",
                    source="same-source.md",
                    original_filename="same-source.md",
                    created_at="2026-04-08T00:06:00Z",
                ),
                make_record(
                    "doc-other-1",
                    "其他文档切片",
                    source="other-source.md",
                    original_filename="other-source.md",
                    created_at="2026-04-08T00:07:00Z",
                ),
            ]

            delete_by_source = client.delete(
                "/api/admin/knowledge/documents/source/same-source.md",
                headers=headers,
            )
            doc_export_after_delete = client.get("/api/admin/knowledge/documents/export", headers=headers)

        faq_before_data = faq_export_before.json()
        faq_replace_data = faq_import_replace.json()
        faq_after_data = faq_export_after.json()
        doc_before_data = doc_export_before.json()
        doc_replace_data = doc_replace.json()
        doc_after_replace_data = doc_export_after_replace.json()
        delete_by_source_data = delete_by_source.json()
        doc_after_delete_data = doc_export_after_delete.json()

        print(f"faq_export_before_status={faq_export_before.status_code}")
        print(f"faq_import_replace_status={faq_import_replace.status_code}")
        print(f"faq_export_after_status={faq_export_after.status_code}")
        print(f"doc_export_before_status={doc_export_before.status_code}")
        print(f"doc_replace_status={doc_replace.status_code}")
        print(f"doc_export_after_replace_status={doc_export_after_replace.status_code}")
        print(f"delete_by_source_status={delete_by_source.status_code}")
        print(f"doc_export_after_delete_status={doc_export_after_delete.status_code}")

        faq_export_ok = (
            faq_export_before.status_code == 200
            and faq_before_data["total_count"] == 2
            and faq_after_data["total_count"] == 1
            and faq_after_data["items"][0]["question"] == "新 FAQ 问题"
            and faq_replace_data["imported_count"] == 1
        )
        doc_export_ok = (
            doc_export_before.status_code == 200
            and doc_before_data["total_count"] == 3
            and doc_after_replace_data["total_count"] >= 1
            and doc_replace_data["imported_count"] == 1
            and all(item["metadata"]["source"] == "rebuilt-doc.md" for item in doc_after_replace_data["items"])
            and all(item["source"] == "rebuilt-doc" for item in doc_after_replace_data["items"])
        )
        delete_by_source_ok = (
            delete_by_source.status_code == 200
            and delete_by_source_data["deleted_count"] == 2
            and doc_after_delete_data["total_count"] == 1
            and doc_after_delete_data["items"][0]["source"] == "other-source.md"
        )

        if faq_export_ok and doc_export_ok and delete_by_source_ok:
            print("\nRESULT=PASS")
            return 0

        print("\nRESULT=FAIL")
        print(
            f"faq_export_ok={faq_export_ok} "
            f"doc_export_ok={doc_export_ok} "
            f"delete_by_source_ok={delete_by_source_ok}"
        )
        return 1
    except Exception as exc:
        print("\nRESULT=FAIL")
        print(f"error={exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
