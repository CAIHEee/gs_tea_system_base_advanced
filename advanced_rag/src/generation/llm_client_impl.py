import hashlib
import json
import logging
import os
import sys
from typing import Any, Dict, Iterator, List, Optional

import requests
from langchain_core.documents import Document
from langchain_core.language_models.llms import LLM

_current_file = os.path.abspath(__file__)
_src_dir = os.path.dirname(os.path.dirname(os.path.dirname(_current_file)))
_advanced_rag_dir = os.path.dirname(_src_dir)

for path in (_src_dir, _advanced_rag_dir):
    if path not in sys.path:
        sys.path.insert(0, path)

from src.config import config as config_module

logger = logging.getLogger(__name__)


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return float(raw)
    except ValueError:
        return default


CONNECT_TIMEOUT_SECONDS = _env_float("CONNECT_TIMEOUT", 5.0)
LLM_TIMEOUT_SECONDS = _env_float("LLM_TIMEOUT", 120.0)


def mask_key_fingerprint(value: str) -> str:
    if not value:
        return "empty"
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()
    return f"{digest[:8]}...{digest[-8:]}"


_PROVIDER_DEFAULTS: Dict[str, Dict[str, Any]] = {
    "tongyi": {
        "default_model": "qwen-turbo",
        "default_base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    },
    "siliconflow": {
        "default_model": "Qwen/Qwen2.5-7B-Instruct",
        "default_base_url": "https://api.siliconflow.cn/v1",
    },
}


def _normalize_base_url(base_url: str, default_base_url: str) -> str:
    value = str(base_url or default_base_url or "").strip()
    if not value:
        return default_base_url.rstrip("/")

    # Some legacy config values may already contain the completions endpoint.
    if "/chat/completions" in value:
        value = value.split("/chat/completions", 1)[0]

    # Guard against malformed duplicated absolute URLs.
    http_index = value.find("https://", 8)
    if http_index == -1:
        http_index = value.find("http://", 7)
    if http_index != -1:
        value = value[:http_index]

    return value.rstrip("/")


class OpenAICompatibleLLM(LLM):
    model_config = {"arbitrary_types_allowed": True}

    provider: str = "tongyi"
    model: str = "qwen-turbo"
    api_key: str = ""
    base_url: str = ""
    temperature: float = 0.3
    max_tokens: int = 8192
    chat_url: str = ""

    def __init__(self, **kwargs):
        runtime_config = dict(config_module.LLM_CONFIG)
        runtime_provider = config_module.LLM_PROVIDER
        config = dict(runtime_config)
        config.update(kwargs)

        provider = str(config.get("provider") or runtime_provider or "tongyi").lower()
        provider_defaults = _PROVIDER_DEFAULTS.get(provider, _PROVIDER_DEFAULTS["tongyi"])

        config["provider"] = provider
        config["model"] = config.get("model") or provider_defaults["default_model"]
        config["base_url"] = _normalize_base_url(
            str(config.get("base_url") or provider_defaults["default_base_url"]),
            provider_defaults["default_base_url"],
        )
        config["temperature"] = config.get("temperature", 0.3)
        config["max_tokens"] = config.get("max_tokens", 8192)
        config["api_key"] = config.get("api_key") or ""

        super().__init__(**config)

        self.provider = config["provider"]
        self.model = config["model"]
        self.api_key = config["api_key"]
        self.base_url = _normalize_base_url(config["base_url"], provider_defaults["default_base_url"])
        self.temperature = float(config["temperature"])
        self.max_tokens = int(config["max_tokens"])
        self.chat_url = f"{self.base_url}/chat/completions"

        if not self.api_key:
            raise ValueError("API key is not configured")

        logger.info(
            "Initialized LLM provider=%s model=%s pid=%s key_fp=%s",
            self.provider,
            self.model,
            os.getpid(),
            mask_key_fingerprint(self.api_key),
        )

    @property
    def _llm_type(self) -> str:
        return self.provider

    def _build_payload(
        self,
        messages: List[Dict[str, str]],
        *,
        stop=None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature if temperature is None else temperature,
            "max_tokens": self.max_tokens if max_tokens is None else max_tokens,
            "stream": stream,
        }
        if stop:
            payload["stop"] = stop
        return payload

    def _request(
        self,
        messages: List[Dict[str, str]],
        stop=None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> str:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = self._build_payload(
            messages,
            stop=stop,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=False,
        )

        try:
            logger.info(
                "LLM request provider=%s pid=%s key_fp=%s message_count=%s",
                self.provider,
                os.getpid(),
                mask_key_fingerprint(self.api_key),
                len(messages),
            )
            response = requests.post(
                self.chat_url,
                headers=headers,
                json=payload,
                timeout=(CONNECT_TIMEOUT_SECONDS, LLM_TIMEOUT_SECONDS),
            )
            if response.status_code != 200:
                logger.error("LLM API error provider=%s status=%s body=%s", self.provider, response.status_code, response.text)
                response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
        except requests.exceptions.RequestException as exc:
            logger.error("LLM request failed provider=%s error=%s", self.provider, exc)
            raise
        except Exception as exc:
            logger.error("Failed to parse LLM response provider=%s error=%s", self.provider, exc)
            raise

    def _extract_stream_delta(self, payload: Dict[str, Any]) -> str:
        choices = payload.get("choices") or []
        if not choices:
            return ""

        choice = choices[0] or {}
        delta = choice.get("delta") or {}
        if isinstance(delta, dict):
            content = delta.get("content")
            if isinstance(content, str):
                return content

        message = choice.get("message") or {}
        content = message.get("content")
        if isinstance(content, str):
            return content

        text = choice.get("text")
        if isinstance(text, str):
            return text
        return ""

    def stream_chat(
        self,
        messages: List[Dict[str, str]],
        stop=None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
    ) -> Iterator[str]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = self._build_payload(
            messages,
            stop=stop,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True,
        )

        with requests.post(
            self.chat_url,
            headers=headers,
            json=payload,
            timeout=(CONNECT_TIMEOUT_SECONDS, LLM_TIMEOUT_SECONDS),
            stream=True,
        ) as response:
            if response.status_code != 200:
                logger.error("LLM stream API error provider=%s status=%s body=%s", self.provider, response.status_code, response.text)
                response.raise_for_status()

            for raw_line in response.iter_lines(decode_unicode=True):
                if not raw_line:
                    continue

                line = raw_line.strip()
                if not line.startswith("data:"):
                    continue

                data = line[5:].strip()
                if not data or data == "[DONE]":
                    break

                try:
                    payload = json.loads(data)
                except json.JSONDecodeError:
                    logger.debug("Skip non-json stream chunk provider=%s chunk=%s", self.provider, data)
                    continue

                chunk = self._extract_stream_delta(payload)
                if chunk:
                    yield chunk

    def _call(self, prompt: str, stop=None, run_manager=None, **kwargs) -> str:
        del run_manager, kwargs
        return self._request([{"role": "user", "content": prompt}], stop=stop)

    def chat(self, messages: List[Dict[str, str]], temperature: Optional[float] = None, max_tokens: Optional[int] = None) -> str:
        return self._request(messages, temperature=temperature, max_tokens=max_tokens)


class ResponseGenerator:
    def __init__(self, llm: Optional[OpenAICompatibleLLM] = None):
        self.llm = llm or OpenAICompatibleLLM()
        logger.info("Initialized response generator")

    def build_messages(
        self,
        query: str,
        context: str,
        history: Optional[List[Dict[str, str]]] = None,
        system_prompt: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        history = history or []
        system_prompt = system_prompt or (
            "你是茶叶客服知识问答助手，专门解答茶叶相关问题。"
            "请优先依据提供的背景资料回答；如果背景资料不足，就明确说明不知道；"
            "语气专业、友好、简洁。"
        )
        messages = [{"role": "system", "content": system_prompt}, *history]
        messages.append(
            {
                "role": "user",
                "content": f"背景资料:\n{context}\n\n问题:\n{query}\n\n请基于背景资料作答。",
            }
        )
        return messages

    def generate(
        self,
        query: str,
        context: str,
        history: Optional[List[Dict[str, str]]] = None,
        system_prompt: Optional[str] = None,
    ) -> str:
        messages = self.build_messages(query, context, history, system_prompt)
        try:
            return self.llm.chat(messages)
        except Exception as exc:
            logger.error("Failed to generate answer: %s", exc)
            return "抱歉，我无法生成回答，请稍后再试。"

    def stream_generate(
        self,
        query: str,
        context: str,
        history: Optional[List[Dict[str, str]]] = None,
        system_prompt: Optional[str] = None,
    ) -> Iterator[str]:
        messages = self.build_messages(query, context, history, system_prompt)
        return self.llm.stream_chat(messages)

    def generate_with_citations(
        self,
        query: str,
        documents: List[Document],
        history: Optional[List[Dict[str, str]]] = None,
    ) -> Dict[str, Any]:
        context_parts: List[str] = []
        references: List[Dict[str, Any]] = []
        for index, doc in enumerate(documents, start=1):
            source = doc.metadata.get("source", "未知来源")
            snippet = doc.page_content.strip()
            context_parts.append(f"[来源 {index}: {source}]\n{snippet}")
            references.append(
                {
                    "index": index,
                    "source": source,
                    "snippet": snippet[:400],
                    "created_at": doc.metadata.get("created_at", ""),
                }
            )

        answer = self.generate(
            query,
            "\n\n".join(context_parts),
            history,
            system_prompt=(
                "你是茶叶知识问答助手。回答时请严格基于给定资料，"
                "如果资料不足请直接说明；不要编造。"
            ),
        )
        return {
            "answer": answer,
            "sources": [item["source"] for item in references],
            "references": references,
            "context": "\n\n".join(context_parts),
        }

    def format_context(self, documents: List[Document]) -> str:
        context_parts: List[str] = []
        for index, doc in enumerate(documents, start=1):
            source = doc.metadata.get("source", "未知来源")
            context_parts.append(f"[来源 {index}: {source}]\n{doc.page_content}")
        return "\n\n".join(context_parts)

    def generate_with_prompt(self, prompt: Any, variables: Dict[str, str]) -> str:
        formatted_prompt = prompt.format(**variables)
        return self.llm.chat([{"role": "user", "content": formatted_prompt}])


class LLMManager:
    _instance = None
    _llm = None
    _generator = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._llm is None:
            self._llm = OpenAICompatibleLLM(provider=config_module.LLM_PROVIDER, **config_module.LLM_CONFIG)
        if self._generator is None:
            self._generator = ResponseGenerator(self._llm)

    @classmethod
    def get_llm(cls):
        if cls._llm is None:
            cls._llm = OpenAICompatibleLLM(provider=config_module.LLM_PROVIDER, **config_module.LLM_CONFIG)
        return cls._llm

    @classmethod
    def get_generator(cls) -> ResponseGenerator:
        if cls._generator is None:
            cls._generator = ResponseGenerator(cls.get_llm())
        return cls._generator

    @classmethod
    def reset(cls):
        cls._instance = None
        cls._llm = None
        cls._generator = None
