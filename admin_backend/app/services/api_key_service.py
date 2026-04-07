import base64
import hashlib
import os
import time
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.api_key import APIKey
from app.services.rag_notifier import RAGNotifier
from app.utils.code import Code
from app.utils.exceptions import AppException, ConflictException, NotFoundException, ValidationException
from app.utils.logger import logger


class EncryptionUtil:
    _key: Optional[bytes] = None

    @classmethod
    def _get_key(cls) -> bytes:
        if cls._key is None:
            secret = os.getenv("ENCRYPTION_KEY") or os.getenv("ENCRYPTION_SECRET") or "tea_bot_secret_key_2024"
            cls._key = hashlib.sha256(secret.encode()).digest()
        return cls._key

    @classmethod
    def encrypt(cls, plain_text: str) -> str:
        key = cls._get_key()
        data = plain_text.encode("utf-8")
        encrypted = bytes(a ^ b for a, b in zip(data, key[: len(data)] * (len(data) // len(key) + 1)))
        return base64.b64encode(encrypted).decode("utf-8")

    @classmethod
    def decrypt(cls, encrypted_text: str) -> str:
        key = cls._get_key()
        encrypted = base64.b64decode(encrypted_text.encode("utf-8"))
        decrypted = bytes(
            a ^ b for a, b in zip(encrypted, key[: len(encrypted)] * (len(encrypted) // len(key) + 1))
        )
        return decrypted.decode("utf-8")


class APIKeyService:
    @staticmethod
    def get_key_list(
        db: Session,
        page: int = 1,
        page_size: int = 20,
        provider: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> Tuple[List[Dict], int]:
        query = db.query(APIKey).filter(APIKey.deleted_at.is_(None))

        if provider:
            query = query.filter(APIKey.provider == provider)

        if is_active is not None:
            query = query.filter(APIKey.is_active == is_active)

        total = query.count()
        keys = (
            query.order_by(APIKey.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        return [
            {
                "id": key.id,
                "name": key.name,
                "provider": key.provider,
                "is_active": key.is_active,
                "created_at": key.created_at,
                "updated_at": key.updated_at,
            }
            for key in keys
        ], total

    @staticmethod
    def get_key_detail(db: Session, key_id: int) -> Dict:
        key = db.query(APIKey).filter(APIKey.id == key_id, APIKey.deleted_at.is_(None)).first()
        if not key:
            raise NotFoundException(f"API 配置不存在: {key_id}")

        return {
            "id": key.id,
            "name": key.name,
            "provider": key.provider,
            "is_active": key.is_active,
            "created_at": key.created_at,
            "updated_at": key.updated_at,
        }

    @staticmethod
    def create_key(db: Session, name: str, provider: str, api_key: str) -> APIKey:
        existing = db.query(APIKey).filter(APIKey.name == name, APIKey.deleted_at.is_(None)).first()
        if existing:
            raise ConflictException(f"配置名称已存在: {name}")

        (
            db.query(APIKey)
            .filter(APIKey.deleted_at.is_(None))
            .update({"is_active": False}, synchronize_session=False)
        )

        key = APIKey(
            name=name,
            provider=provider,
            encrypted_key=EncryptionUtil.encrypt(api_key),
            is_active=True,
        )

        db.add(key)
        db.commit()
        db.refresh(key)

        logger.info(f"创建 API 配置: {name}, provider: {provider}")
        RAGNotifier.notify_config_reload()
        return key

    @staticmethod
    def update_key(
        db: Session,
        key_id: int,
        name: Optional[str] = None,
        api_key: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> APIKey:
        key = db.query(APIKey).filter(APIKey.id == key_id, APIKey.deleted_at.is_(None)).first()
        if not key:
            raise NotFoundException(f"API 配置不存在: {key_id}")

        if name is not None:
            existing = (
                db.query(APIKey)
                .filter(APIKey.name == name, APIKey.id != key_id, APIKey.deleted_at.is_(None))
                .first()
            )
            if existing:
                raise ConflictException(f"配置名称已存在: {name}")
            key.name = name

        if api_key is not None:
            key.encrypted_key = EncryptionUtil.encrypt(api_key)

        if is_active is not None:
            key.is_active = is_active
            if is_active:
                (
                    db.query(APIKey)
                    .filter(
                        APIKey.id != key_id,
                        APIKey.deleted_at.is_(None),
                    )
                    .update({"is_active": False}, synchronize_session=False)
                )

        db.commit()
        db.refresh(key)

        logger.info(f"更新 API 配置: {key_id}")
        RAGNotifier.notify_config_reload()
        return key

    @staticmethod
    def delete_key(db: Session, key_id: int) -> bool:
        key = db.query(APIKey).filter(APIKey.id == key_id, APIKey.deleted_at.is_(None)).first()
        if not key:
            raise NotFoundException(f"API 配置不存在: {key_id}")

        key.deleted_at = datetime.now()
        db.commit()

        logger.info(f"删除 API 配置: {key_id}")
        RAGNotifier.notify_config_reload()
        return True

    @staticmethod
    def test_key(db: Session, key_id: int, test_query: str = "你好") -> Dict:
        key = db.query(APIKey).filter(APIKey.id == key_id, APIKey.deleted_at.is_(None)).first()
        if not key:
            raise NotFoundException(f"API 配置不存在: {key_id}")

        if not key.is_active:
            raise ValidationException("API 配置已禁用，无法测试")

        provider = key.provider
        try:
            api_key = EncryptionUtil.decrypt(key.encrypted_key)
            start_time = time.time()

            if provider == "tongyi":
                result = APIKeyService._test_tongyi(api_key, test_query)
            else:
                result = APIKeyService._test_siliconflow(api_key, test_query)

            response_time = int((time.time() - start_time) * 1000)
            return {
                "success": True,
                "message": f"API 连接成功，响应: {result[:100]}...",
                "response_time_ms": response_time,
            }
        except Exception as exc:
            logger.error(f"API 测试失败: {exc}")
            raise AppException(
                message=f"API 连接失败: {str(exc)}",
                status_code=Code.SERVICE_UNAVAILABLE,
                details={"success": False, "provider": provider, "response_time_ms": None},
            )

    @staticmethod
    def _test_tongyi(api_key: str, query: str) -> str:
        try:
            import dashscope
            from dashscope import Generation

            dashscope.api_key = api_key
            response = Generation.call(model="qwen-turbo", prompt=query, max_tokens=50)
            if response.status_code == 200:
                return response.output.text
            raise Exception(f"通义千问 API 错误: {response.code} - {response.message}")
        except ImportError as exc:
            raise Exception("dashscope 未安装，请先安装相关依赖") from exc

    @staticmethod
    def _test_siliconflow(api_key: str, query: str) -> str:
        import requests

        response = requests.post(
            "https://api.siliconflow.cn/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": "Qwen/Qwen2.5-7B-Instruct",
                "messages": [{"role": "user", "content": query}],
                "max_tokens": 50,
            },
            timeout=30,
        )

        if response.status_code == 200:
            result = response.json()
            return result["choices"][0]["message"]["content"]
        raise Exception(f"SiliconFlow API 错误: {response.status_code} - {response.text}")

    @staticmethod
    def get_active_key(db: Session, provider: str) -> Optional[str]:
        key = (
            db.query(APIKey)
            .filter(APIKey.provider == provider, APIKey.is_active.is_(True), APIKey.deleted_at.is_(None))
            .first()
        )
        if key:
            return EncryptionUtil.decrypt(key.encrypted_key)
        return None
