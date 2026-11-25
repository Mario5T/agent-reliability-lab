"""One place that turns a model string into a chat model.

Model strings are "<provider>:<model>", for example:
    google_genai:<gemini model>     key: GOOGLE_API_KEY      pip: langchain-google-genai
    groq:<model>                    key: GROQ_API_KEY        pip: langchain-groq
    openrouter:<vendor/model>       key: OPENROUTER_API_KEY  pip: langchain-openai
    openai:<model>                  key: OPENAI_API_KEY      pip: langchain-openai
    ollama:<model>                  no key (local)           pip: langchain-ollama
    fake:noisy[:seed]               no key (offline dry run)

Keys come from the environment or from a .env file in the project root (never committed,
never written to results). Results store only a short fingerprint of the key, so you can
check afterwards that swapping keys didn't change anything.

What changes results is the MODEL, never the key. Keep the model string identical when you
swap keys; the runner refuses to mix different models into one results file anyway.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PROVIDERS = {
    "google_genai": {"env": "GOOGLE_API_KEY", "pip": "langchain-google-genai"},
    "groq": {"env": "GROQ_API_KEY", "pip": "langchain-groq"},
    "openrouter": {"env": "OPENROUTER_API_KEY", "pip": "langchain-openai"},
    "openai": {"env": "OPENAI_API_KEY", "pip": "langchain-openai"},
    "ollama": {"env": None, "pip": "langchain-ollama"},
    "fake": {"env": None, "pip": None},
}

DEFAULT_RPM = 10  # conservative for free tiers; check your provider's limits and raise if allowed


class ConfigError(RuntimeError):
    """Bad model string, missing key or missing package. Fix and re-run."""


def load_dotenv(path: Path = ROOT / ".env") -> None:
    """Minimal .env reader: KEY=VALUE lines. Real environment variables win."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        v = v.strip().strip('"').strip("'")
        if v and k.strip() not in os.environ:
            os.environ[k.strip()] = v


def split_model(model: str) -> tuple[str, str]:
    if ":" not in model:
        raise ConfigError(f"model must look like '<provider>:<model>', got {model!r}. "
                          f"Providers: {', '.join(PROVIDERS)}")
    provider, name = model.split(":", 1)
    if provider not in PROVIDERS:
        raise ConfigError(f"unknown provider {provider!r}. Use one of: {', '.join(PROVIDERS)}")
    return provider, name


def key_fingerprint(model: str) -> str:
    """First 8 hex chars of sha256(key). Identifies which key ran, can't reveal the key."""
    load_dotenv()
    env = PROVIDERS[split_model(model)[0]]["env"]
    key = os.environ.get(env, "") if env else ""
    return hashlib.sha256(key.encode()).hexdigest()[:8] if key else "nokey"


def make_model(model: str, rpm: float | None = DEFAULT_RPM, timeout: float = 120):
    """Build the chat model at temperature 0 with a client-side rate limit.

    SDK-level retries are kept low: the runner does its own retrying so that a
    rate-limited run is re-run from scratch instead of being recorded as a failure.
    """
    provider, name = split_model(model)
    if provider == "fake":
        from lab.fake_models import make_fake
        return make_fake(model)

    load_dotenv()
    spec = PROVIDERS[provider]
    if spec["env"] and not os.environ.get(spec["env"]):
        raise ConfigError(f"{spec['env']} is not set. Put it in the .env file in the project "
                          f"folder (see .env.example) or set it in your terminal.")

    kwargs = {"temperature": 0, "max_retries": 1, "timeout": timeout}
    if rpm and provider != "ollama":
        from langchain_core.rate_limiters import InMemoryRateLimiter
        kwargs["rate_limiter"] = InMemoryRateLimiter(
            requests_per_second=rpm / 60, check_every_n_seconds=0.1, max_bucket_size=1)

    try:
        if provider == "openrouter":
            from langchain_openai import ChatOpenAI
            return ChatOpenAI(model=name, base_url="https://openrouter.ai/api/v1",
                              api_key=os.environ[spec["env"]], **kwargs)
        if provider == "ollama":
            kwargs.pop("timeout"), kwargs.pop("max_retries")
        from langchain.chat_models import init_chat_model
        return init_chat_model(f"{provider}:{name}", **kwargs)
    except ImportError as e:
        raise ConfigError(f"package missing for {provider}: pip install {spec['pip']}") from e
