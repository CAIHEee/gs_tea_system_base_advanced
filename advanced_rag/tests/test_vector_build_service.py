import sys
import threading
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from main.vector_build_service import VectorBuildService


def test_submit_build_reuses_running_duplicate_request_key():
    service = VectorBuildService()
    service._initialize()

    started = threading.Event()
    release = threading.Event()

    def build_callable(task_id: str):
        started.set()
        release.wait(timeout=2)
        return {"task_id": task_id, "ok": True}

    first = service.submit_build(
        knowledge_type="document",
        operation="delete-document-source",
        description="delete same-source.md",
        build_callable=build_callable,
        request_key="delete-document-source:same-source.md",
    )

    assert first["reused"] is False
    assert started.wait(timeout=1)

    second = service.submit_build(
        knowledge_type="document",
        operation="delete-document-source",
        description="delete same-source.md",
        build_callable=build_callable,
        request_key="delete-document-source:same-source.md",
    )

    assert second["reused"] is True
    assert second["reused_reason"] == "running_duplicate"
    assert second["task_id"] == first["task_id"]

    release.set()
    finished = service.wait_for_task(first["task_id"], timeout=2)
    assert finished["status"] == "completed"


def test_submit_build_reuses_recent_completed_duplicate_request_key():
    service = VectorBuildService()
    service._initialize()

    task = service.submit_build(
        knowledge_type="faq",
        operation="delete-faq",
        description="delete faq-1",
        build_callable=lambda task_id: {"task_id": task_id, "ok": True},
        request_key="delete-faq:faq-1",
    )

    finished = service.wait_for_task(task["task_id"], timeout=2)
    assert finished["status"] == "completed"

    duplicated = service.submit_build(
        knowledge_type="faq",
        operation="delete-faq",
        description="delete faq-1",
        build_callable=lambda task_id: {"task_id": task_id, "ok": True},
        request_key="delete-faq:faq-1",
    )

    assert duplicated["reused"] is True
    assert duplicated["reused_reason"] == "recent_completed_duplicate"
    assert duplicated["task_id"] == task["task_id"]
