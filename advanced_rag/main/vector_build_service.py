import threading
import time
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional
from uuid import uuid4


class VectorBuildService:
    _instance = None
    _instance_lock = threading.Lock()

    def __new__(cls):
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialize()
        return cls._instance

    def _initialize(self) -> None:
        self._tasks: Dict[str, Dict[str, Any]] = {}
        self._tasks_lock = threading.Lock()
        self._recent_request_ttl_seconds = 90
        self._knowledge_type_locks = {
            "faq": threading.Lock(),
            "document": threading.Lock(),
        }

    @staticmethod
    def _now() -> str:
        return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"

    def _serialize_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        return {
            key: value
            for key, value in task.items()
            if key not in {"_event", "_build_callable", "_completed_at_ts"}
        }

    def _get_running_task(self, knowledge_type: str) -> Optional[Dict[str, Any]]:
        for task in self._tasks.values():
            if task["knowledge_type"] != knowledge_type:
                continue
            if task["status"] in {"queued", "building", "activating"}:
                return task
        return None

    def _get_running_task_by_request_key(self, knowledge_type: str, request_key: str) -> Optional[Dict[str, Any]]:
        for task in self._tasks.values():
            if task["knowledge_type"] != knowledge_type:
                continue
            if task.get("request_key") != request_key:
                continue
            if task["status"] in {"queued", "building", "activating"}:
                return task
        return None

    def _get_recent_completed_task_by_request_key(
        self,
        knowledge_type: str,
        request_key: str,
        ttl_seconds: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        effective_ttl = float(ttl_seconds or self._recent_request_ttl_seconds)
        now_ts = time.time()

        for task in sorted(self._tasks.values(), key=lambda item: item.get("_completed_at_ts") or 0, reverse=True):
            if task["knowledge_type"] != knowledge_type:
                continue
            if task.get("request_key") != request_key:
                continue
            if task["status"] != "completed":
                continue
            completed_at_ts = task.get("_completed_at_ts")
            if completed_at_ts is None:
                continue
            if now_ts - completed_at_ts <= effective_ttl:
                return task
        return None

    def submit_build(
        self,
        *,
        knowledge_type: str,
        operation: str,
        description: Optional[str],
        build_callable: Callable[[str], Dict[str, Any]],
        request_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        with self._tasks_lock:
            if request_key:
                existing_duplicate = self._get_running_task_by_request_key(knowledge_type, request_key)
                if existing_duplicate:
                    serialized = self._serialize_task(existing_duplicate)
                    serialized["reused"] = True
                    serialized["reused_reason"] = "running_duplicate"
                    return serialized

                recent_completed = self._get_recent_completed_task_by_request_key(knowledge_type, request_key)
                if recent_completed:
                    serialized = self._serialize_task(recent_completed)
                    serialized["reused"] = True
                    serialized["reused_reason"] = "recent_completed_duplicate"
                    return serialized

            existing = self._get_running_task(knowledge_type)
            if existing:
                raise RuntimeError(
                    f"{knowledge_type} vector store build already in progress: {existing['task_id']}"
                )

            task_id = uuid4().hex
            task = {
                "task_id": task_id,
                "knowledge_type": knowledge_type,
                "operation": operation,
                "description": description,
                "request_key": request_key,
                "status": "queued",
                "created_at": self._now(),
                "started_at": None,
                "completed_at": None,
                "error": None,
                "result": None,
                "_completed_at_ts": None,
                "_event": threading.Event(),
                "_build_callable": build_callable,
            }
            self._tasks[task_id] = task
            serialized = self._serialize_task(task)
            serialized["reused"] = False

        worker = threading.Thread(target=self._run_task, args=(task_id,), daemon=True)
        worker.start()
        return serialized

    def _run_task(self, task_id: str) -> None:
        task = self._tasks[task_id]
        type_lock = self._knowledge_type_locks[task["knowledge_type"]]

        try:
            with type_lock:
                task["status"] = "building"
                task["started_at"] = self._now()
                result = task["_build_callable"](task_id)
                task["status"] = "completed"
                task["result"] = result
        except Exception as exc:
            task["status"] = "failed"
            task["error"] = str(exc)
        finally:
            task["completed_at"] = self._now()
            task["_completed_at_ts"] = time.time()
            task["_event"].set()

    def wait_for_task(self, task_id: str, timeout: float) -> Dict[str, Any]:
        task = self._tasks.get(task_id)
        if not task:
            raise KeyError(f"Task not found: {task_id}")
        finished = task["_event"].wait(timeout=timeout)
        if not finished:
            raise TimeoutError(f"Timed out while waiting for task {task_id}")
        return self._serialize_task(task)

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        task = self._tasks.get(task_id)
        return self._serialize_task(task) if task else None

    def list_tasks(self, knowledge_type: Optional[str] = None, limit: int = 20) -> List[Dict[str, Any]]:
        tasks = list(self._tasks.values())
        if knowledge_type:
            tasks = [task for task in tasks if task["knowledge_type"] == knowledge_type]
        tasks.sort(key=lambda item: item["created_at"], reverse=True)
        return [self._serialize_task(task) for task in tasks[:limit]]


vector_build_service = VectorBuildService()
