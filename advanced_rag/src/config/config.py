import os
import torch
import hashlib
import logging

from main.env_loader import load_local_env
from main.runtime_env import validate_runtime_environment

load_local_env()

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

_sqlalchemy_available = True
try:
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
except ImportError:
    _sqlalchemy_available = False


logger = logging.getLogger(__name__)


def _build_database_url() -> str:
    explicit_url = os.getenv("DATABASE_URL")
    if explicit_url:
        return explicit_url

    mysql_host = os.getenv("MYSQL_HOST", "192.168.10.150")
    mysql_port = os.getenv("MYSQL_PORT", "3306")
    mysql_user = os.getenv("MYSQL_USER", "root")
    mysql_password = os.getenv("MYSQL_PASSWORD", "123456")
    mysql_database = os.getenv("MYSQL_DATABASE", "GS_database")
    return f"mysql+pymysql://{mysql_user}:{mysql_password}@{mysql_host}:{mysql_port}/{mysql_database}"


def _get_encryption_secrets() -> list[str]:
    candidates = [
        os.getenv("ENCRYPTION_KEY"),
        os.getenv("ENCRYPTION_SECRET"),
        "tea_bot_secret_key_2024",
        "tea-encryption-key-32-characters!!",
    ]
    ordered: list[str] = []
    for item in candidates:
        if item and item not in ordered:
            ordered.append(item)
    return ordered


def _normalize_encrypted_key_bytes(encrypted_key: str | bytes) -> bytes:
    if isinstance(encrypted_key, bytes):
        return encrypted_key
    return encrypted_key.encode("utf-8")


def _is_plausible_api_key(provider: str, value: str) -> bool:
    candidate = (value or "").strip()
    if not candidate:
        return False
    if any(ch.isspace() for ch in candidate):
        return False
    if not candidate.isascii():
        return False
    if len(candidate) < 16:
        return False

    normalized_provider = (provider or "").strip().lower()
    if normalized_provider == "tongyi":
        return candidate.startswith("sk-")

    return True


def _decrypt_key(encrypted_key: str | bytes, provider: str) -> str:
    import base64
    import hashlib

    raw_bytes = _normalize_encrypted_key_bytes(encrypted_key)
    encrypted = base64.b64decode(raw_bytes, validate=False)

    for secret in _get_encryption_secrets():
        key = hashlib.sha256(secret.encode()).digest()
        decrypted = bytes(a ^ b for a, b in zip(encrypted, key[: len(encrypted)] * (len(encrypted) // len(key) + 1)))
        for encoding in ("utf-8", "utf-8-sig", "gbk"):
            try:
                decoded = decrypted.decode(encoding).strip()
            except UnicodeDecodeError:
                continue
            if _is_plausible_api_key(provider, decoded):
                return decoded

    raise ValueError(f"unable to decrypt valid api key for provider={provider}")


def _get_api_key_from_db(provider: str) -> str:
    if not _sqlalchemy_available:
        return ""

    try:
        db_url = _build_database_url()
        engine = create_engine(db_url, pool_pre_ping=True)
        Session = sessionmaker(bind=engine)
        session = Session()
        try:
            result = session.execute(
                text(
                    "SELECT encrypted_key FROM api_keys "
                    "WHERE provider = :provider AND is_active = 1 AND deleted_at IS NULL "
                    "ORDER BY id DESC LIMIT 1"
                ),
                {"provider": provider}
            ).fetchone()
        finally:
            session.close()
            engine.dispose()

        if result:
            encrypted_key = result[0]
            if encrypted_key in (None, "", b""):
                return ""
            if isinstance(encrypted_key, str) and _is_plausible_api_key(provider, encrypted_key):
                return encrypted_key.strip()
            return _decrypt_key(encrypted_key, provider)
        return ""
    except Exception as exc:
        logger.warning("Failed to load API key from database provider=%s error=%s", provider, exc)
        return ""


_db_tongyi_key = _get_api_key_from_db("tongyi")
_db_siliconflow_key = _get_api_key_from_db("siliconflow")
validate_runtime_environment(
    db_backed_llm_keys_available=bool(_db_tongyi_key or _db_siliconflow_key)
)

SILICONFLOW_API_KEY = _db_siliconflow_key if _db_siliconflow_key else os.getenv("SILICONFLOW_API_KEY", "")
TONGYI_API_KEY = _db_tongyi_key if _db_tongyi_key else (os.getenv("TONGYI_API_KEY", "") or os.getenv("DASHSCOPE_API_KEY", ""))

EMBEDDING_PROVIDER = os.getenv("EMBEDDING_PROVIDER", "local").strip().lower()
RERANKER_PROVIDER = os.getenv("RERANKER_PROVIDER", "local").strip().lower()

LOCAL_EMBEDDING_MODEL_PATH = os.path.join(BASE_DIR, "models", "bge-base-zh-v1.5")
LOCAL_RERANKER_MODEL_PATH = os.path.join(BASE_DIR, "models", "bge-reranker-base")


def _get_device():
    return "cuda" if torch.cuda.is_available() else "cpu"


DEVICE = _get_device()
SILICONFLOW_BASE_URL = "https://api.siliconflow.cn/v1"

EMBEDDING_CONFIG = {
    "model": "Qwen/Qwen3-Embedding-0.6B",
    "api_key": SILICONFLOW_API_KEY,
    "base_url": SILICONFLOW_BASE_URL
}

RERANKER_CONFIG = {
    "model": "Qwen/Qwen3-Reranker-0.6B",
    "api_key": SILICONFLOW_API_KEY,
    "base_url": SILICONFLOW_BASE_URL
}
LOCAL_RERANKER_BATCH_SIZE = int(os.getenv("LOCAL_RERANKER_BATCH_SIZE", "16"))


def _resolve_llm_runtime() -> tuple[str, dict]:
    if TONGYI_API_KEY:
        return "tongyi", {
            "model": "qwen-turbo",
            "api_key": TONGYI_API_KEY,
            "base_url": None,
            "temperature": 0.3,
            "max_tokens": 8192
        }

    if SILICONFLOW_API_KEY:
        return "siliconflow", {
            "model": "Qwen/Qwen2.5-7B-Instruct",
            "api_key": SILICONFLOW_API_KEY,
            "base_url": SILICONFLOW_BASE_URL,
            "temperature": 0.3,
            "max_tokens": 8192
        }

    return "tongyi", {
        "model": "qwen-turbo",
        "api_key": "",
        "base_url": None,
        "temperature": 0.3,
        "max_tokens": 8192
    }


LLM_PROVIDER, LLM_CONFIG = _resolve_llm_runtime()

DATA_DIR = os.path.join(BASE_DIR, "data")
FAQ_DATA_PATH = os.path.join(DATA_DIR, "FAQ_data", "changjian.json")
RAW_DATA_DIR = os.path.join(DATA_DIR, "raw_data")
FAQ_VECTORSTORE_PATH = os.path.join(BASE_DIR, "database", "FAQ_vectorstore")
DOC_VECTORSTORE_PATH = os.path.join(BASE_DIR, "database", "RAG_vectorstore")
VECTORSTORE_KEEP_VERSIONS = int(os.getenv("VECTORSTORE_KEEP_VERSIONS", "3"))
LOG_DIR = os.path.join(BASE_DIR, "logs")

CHUNK_SIZE = 300
CHUNK_OVERLAP = 30

VECTOR_K = 8
FINAL_K = 5

FAQ_EXACT_MATCH_THRESHOLD = 0.80
FAQ_FUZZY_MATCH_THRESHOLD = 0.70

RERANK_TOP_K = 5
RERANK_SCORE_THRESHOLD = 0.30

BM25_K1 = 1.5
BM25_B = 0.75
BM25_TOP_K = 10
RRF_K = 60

HYBRID_VECTOR_WEIGHT = 0.5
HYBRID_BM25_WEIGHT = 0.5

LOG_LEVEL = "INFO"
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"


def _mask_key_fingerprint(value: str) -> str:
    if not value:
        return "empty"
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
    return f"{digest[:8]}...{digest[-8:]}"


def reload_api_keys():
    global SILICONFLOW_API_KEY, TONGYI_API_KEY, EMBEDDING_CONFIG, RERANKER_CONFIG, LLM_PROVIDER, LLM_CONFIG

    db_tongyi_key = _get_api_key_from_db("tongyi")
    db_siliconflow_key = _get_api_key_from_db("siliconflow")

    TONGYI_API_KEY = db_tongyi_key if db_tongyi_key else (os.getenv("TONGYI_API_KEY", "") or os.getenv("DASHSCOPE_API_KEY", ""))
    SILICONFLOW_API_KEY = db_siliconflow_key if db_siliconflow_key else os.getenv("SILICONFLOW_API_KEY", "")

    EMBEDDING_CONFIG["api_key"] = SILICONFLOW_API_KEY
    RERANKER_CONFIG["api_key"] = SILICONFLOW_API_KEY

    LLM_PROVIDER, llm_config = _resolve_llm_runtime()
    LLM_CONFIG.clear()
    LLM_CONFIG.update(llm_config)

    print(
        f"API 密钥已重新加载: TONGYI={'已设置' if TONGYI_API_KEY else '未设置'}, "
        f"SILICONFLOW={'已设置' if SILICONFLOW_API_KEY else '未设置'}, "
        f"LLM_PROVIDER={LLM_PROVIDER}"
    )
