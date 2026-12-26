"""Self-hosted language model access.

Runs llama.cpp's server as a child process on this machine, bound to localhost with a random key, and stops
it when idle so its memory is released. Set ASTRO_LLM_URL to use a llama.cpp server on your own GPU
machine instead. There is deliberately no fallback to any commercial AI service.
"""
from __future__ import annotations

import atexit
import logging
import math
import os
import re
import secrets
import subprocess
import threading
import time
from dataclasses import dataclass

import httpx

from ..core.config import get_settings
from ..core.resources import memory_mb
from .prompts import READY, Task

log = logging.getLogger("astro.llm")


MODELS = {"llm-qwen3.5-4b": "llm/Qwen3.5-4B-Q4_K_M.gguf", "llm-qwen3.5-2b": "llm/Qwen3.5-2B-Q4_K_M.gguf"}  # largest first
LARGE_FROM_MB = 12_000  # the 4B model needs about 4 GB beside the rest of the system


def standard() -> str:
    """The language model in use. "auto" takes the 4B model when the computer has enough memory, else the 2B model."""
    settings = get_settings()
    if settings.llm_model != "auto":
        return settings.llm_model
    large, small = MODELS
    wanted = large if settings.llm_url or memory_mb()[1] >= LARGE_FROM_MB else small
    here = [] if settings.llm_url else [name for name in MODELS if installed(name)]
    return wanted if wanted in here or not here else here[0]


def file_of(name: str) -> str:
    """Its file inside the models folder. A path is also accepted, to try another model."""
    return MODELS.get(name, name)


def name_of(model: str) -> str:
    return next((name for name, file in MODELS.items() if model in (name, file)), model)


def installed(name: str) -> bool:
    return (get_settings().models_dir / file_of(name)).is_file()


def compares(name: str | None = None) -> bool:
    """Whether the model is good enough to say that a statement agrees with an approved passage. Measured with
    datasets/comparisons.json: the 2B model says "supports" about nearly every passage, so it is not asked."""
    return name_of(name or standard()) != "llm-qwen3.5-2b"


class LlmError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = True):
        super().__init__(message)
        self.code, self.message, self.retryable = code, message, retryable


class LlamaServer:
    """Starts on first use, restarts after a crash, stops when idle."""

    def __init__(self) -> None:
        self._process: subprocess.Popen | None = None
        self._lock = threading.RLock()
        self._key = secrets.token_hex(16)
        self._model: str | None = None
        self._last_used = 0.0
        atexit.register(self.stop)

    def endpoint(self, model_file: str | None = None) -> tuple[str, dict[str, str]]:
        settings = get_settings()
        if settings.llm_url:
            key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else ""
            return settings.llm_url.rstrip("/"), {"Authorization": f"Bearer {key}"} if key else {}
        with self._lock:
            wanted = file_of(model_file or standard())
            if self._process is None or self._process.poll() is not None or self._model != wanted:
                self.stop()
                self._start(wanted)
            self._last_used = time.monotonic()
            return f"http://127.0.0.1:{settings.llm_port}", {"Authorization": f"Bearer {self._key}"}

    def _start(self, model_file: str) -> None:
        settings = get_settings()
        model = settings.models_dir / model_file
        if not model.is_file():
            raise LlmError("model_missing", f"The language model file {model_file} is not installed. Run scripts/setup/fetch_models.py.", retryable=False)
        if not settings.llama_server.is_file():
            raise LlmError("runtime_missing", "The llama.cpp server is not installed.", retryable=False)
        from .retrieval import embedder  # imported here to avoid loading numpy for callers that only need the model

        embedder.release()  # heavy models take turns, so the service fits on a small machine
        threads = settings.llm_threads or max(2, os.cpu_count() or 4)
        args = [str(settings.llama_server), "-m", str(model), "-c", str(settings.llm_context), "-np", "1", "-t", str(threads), "-ngl", str(settings.llm_gpu_layers),
                "--host", "127.0.0.1", "--port", str(settings.llm_port), "--jinja", "--reasoning-budget", "0", "--no-webui", "--no-warmup",
                "--cache-ram", str(settings.llm_memory_mb), "-b", "1024", "-ub", "256"]  # small working buffers
        available, _ = memory_mb()
        if available and available < 1.6 * (model.stat().st_size >> 20):
            # Reads the weights straight from the file. Slower, but the system can reclaim that memory at any time.
            args.append("--no-repack")
            log.warning("only %d MB of memory is free; starting the language model in low-memory mode", available)
        logs = settings.temp_dir.parent / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        flags = 0
        if os.name == "nt":  # below-normal priority keeps the computer usable while the model runs
            flags = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS
        env = {**os.environ, "LLAMA_API_KEY": self._key}
        with (logs / "llama-server.log").open("ab") as out:
            self._process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, creationflags=flags, env=env)
        self._model = model_file
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            if self._process.poll() is not None:
                raise LlmError("model_failed_to_start", "The language model stopped while starting. The computer may be short of memory.")
            try:
                if httpx.get(f"http://127.0.0.1:{settings.llm_port}/health", timeout=3).status_code == 200:
                    log.info("language model ready: %s", model_file)
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
        self.stop()
        raise LlmError("model_start_timeout", "The language model took too long to start.")

    def stop(self) -> None:
        with self._lock:
            process, self._process, self._model = self._process, None, None
        if process and process.poll() is None:
            process.terminate()
            try:
                process.wait(10)
            except subprocess.TimeoutExpired:
                process.kill()

    def stop_if_idle(self) -> None:
        if self._process and time.monotonic() - self._last_used > get_settings().llm_idle_seconds:
            log.info("language model idle; releasing memory")
            self.stop()

    @property
    def running(self) -> bool:
        return self._process is not None and self._process.poll() is None


server = LlamaServer()


@dataclass
class Reply:
    data: dict
    raw: str
    odds: dict[str, float]  # for multiple-choice answers: how the model weighed each option, adding up to 1
    usage: dict

    def confidence(self, option: str) -> float:
        return self.odds.get(option, 0.5)


class Chat:
    """Many short questions about one conversation.

    The conversation is read once. Each question then starts again from that point, so answers do not influence
    each other and the order of questions does not matter. The same holds for an explanation that several questions
    in a row share.
    """

    def __init__(self, system: str, opening: str, model_file: str | None = None):
        self.system, self.opening, self.model_file = system, opening, model_file
        self.usage = {"prompt_tokens": 0, "output_tokens": 0, "seconds": 0.0, "calls": 0}
        self._read = False

    def ask(self, task: Task) -> Reply:
        base = [{"role": "system", "content": self.system}, {"role": "user", "content": self.opening}]
        if not self._read and not get_settings().llm_url:
            self._send(base, {"max_tokens": 1})  # leaves a reusable checkpoint right after the conversation
            self._read = True
        messages = base + [turn for text in (task.intro, task.prompt) if text for turn in ({"role": "assistant", "content": READY}, {"role": "user", "content": text})]
        last: LlmError | None = None
        for attempt in range(3):
            try:
                return self._answer(messages, task, 0.0 if attempt == 0 else 0.3)
            except LlmError as exc:
                last = exc
                if not exc.retryable:
                    raise
                log.warning("language model attempt %d at %s failed: %s", attempt + 1, task.name, exc.code)
                if exc.code == "model_unreachable":
                    server.stop()
        raise last or LlmError("model_failed", "The language model did not return a usable answer.")

    def _answer(self, messages: list[dict], task: Task, temperature: float) -> Reply:
        extra = {"grammar": task.grammar, "max_tokens": task.max_tokens, "temperature": temperature}
        if task.options:
            extra |= {"logprobs": True, "top_logprobs": 12}
        choice, usage = self._send(messages, extra)
        raw = (choice["message"].get("content") or "").strip()
        if choice.get("finish_reason") == "length" and "\n" in raw:
            raw = raw.rsplit("\n", 1)[0]  # keep the complete lines
        if task.options:  # one word out of a few: only its odds matter
            odds = _odds(choice, task.options)
            if not odds:
                raise LlmError("invalid_answer", "The language model returned an unreadable answer.")
            best = max(odds, key=odds.get)
            return Reply({"answer": best}, best, odds, usage)
        data = task.parse(raw)
        if not data:
            raise LlmError("invalid_answer", "The language model returned an unreadable answer.")
        return Reply(data, raw, {}, usage)

    def _send(self, messages: list[dict], extra: dict) -> tuple[dict, dict]:
        base, headers = server.endpoint(self.model_file)
        body = {"model": "local", "messages": messages, "temperature": 0.0, "seed": 7, "cache_prompt": True, "chat_template_kwargs": {"enable_thinking": False}, **extra}
        started = time.monotonic()
        try:
            response = httpx.post(f"{base}/v1/chat/completions", json=body, headers=headers, timeout=httpx.Timeout(get_settings().llm_timeout_seconds, connect=10))
        except httpx.TimeoutException as exc:
            raise LlmError("model_timeout", "The language model took too long to answer.") from exc
        except httpx.HTTPError as exc:
            raise LlmError("model_unreachable", "The language model could not be reached.") from exc
        if response.status_code != 200:
            detail = response.text[:300]
            too_long = "context" in detail.lower() and ("exceed" in detail.lower() or "size" in detail.lower())
            raise LlmError("too_long" if too_long else "model_error", "This conversation is too long for the model in one pass." if too_long else f"The language model returned an error ({response.status_code}): {detail}", retryable=not too_long)
        payload = response.json()
        usage, timings = payload.get("usage", {}), payload.get("timings", {})
        self.usage["prompt_tokens"] += timings.get("prompt_n", usage.get("prompt_tokens", 0))
        self.usage["output_tokens"] += usage.get("completion_tokens", 0)
        self.usage["seconds"] = round(self.usage["seconds"] + time.monotonic() - started, 1)
        self.usage["calls"] += 1
        return payload["choices"][0], {**usage, **{k: timings.get(k) for k in ("prompt_n", "prompt_per_second", "predicted_per_second", "cache_n")}}


def _odds(choice: dict, options: tuple[str, ...]) -> dict[str, float]:
    """Probability of each option, read from the model's first token and rescaled to the options allowed."""
    content = (choice.get("logprobs") or {}).get("content") or []
    if not options or not content:
        return {}
    found = dict.fromkeys(options, 0.0)
    for entry in content[0].get("top_logprobs") or []:
        token = entry.get("token", "").strip().lower()
        fits = [o for o in options if token and (o.startswith(token) or token.startswith(o))]
        exact = [o for o in fits if o == token or o.split(" ")[0] == token]
        for option in (exact or fits)[:1] if len(exact or fits) == 1 or exact else []:
            found[option] += math.exp(min(0.0, entry.get("logprob", -99.0)))
    total = sum(found.values())
    return {o: round(p / total, 3) for o, p in found.items()} if total > 0 else {}


def count_tokens(text: str) -> int:
    """Safe estimate without loading the model. Hindi script needs roughly one token per character pair."""
    hindi = len(re.findall(r"[\u0900-\u097f]", text))
    return int(hindi * 0.75 + (len(text) - hindi) / 3.3) + 1
