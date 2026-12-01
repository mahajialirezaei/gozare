"""Django settings for Gozare (گزاره), driven by environment variables and external JSON configs."""

import json
import os
from pathlib import Path

import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


def _read_json(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


GOZARE_CONFIG_DIR = BASE_DIR / "config"
GOZARE_THEMES_DIR = BASE_DIR / "themes"

GOZARE_RAG_CONFIG = _read_json(GOZARE_CONFIG_DIR / "rag.json")
GOZARE_PROMPTS_PATH = GOZARE_CONFIG_DIR / "prompts.json"
GOZARE_LANGUAGES_CONFIG = _read_json(GOZARE_CONFIG_DIR / "languages.json")

SECRET_KEY = os.getenv("SECRET_KEY", "dev-insecure-fallback-key-replace-in-env")
DEBUG = _env_bool("DEBUG", default=False)
ALLOWED_HOSTS = _env_list("ALLOWED_HOSTS", ["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = _env_list(
    "CSRF_TRUSTED_ORIGINS",
    ["http://localhost:8000", "http://127.0.0.1:8000"],
)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "drf_spectacular",
    "core",
    "documents",
    "qa",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "core.middleware.GozareLanguageMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "gozare.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.gozare_theme_and_i18n",
            ],
        },
    },
]

WSGI_APPLICATION = "gozare.wsgi.application"
ASGI_APPLICATION = "gozare.asgi.application"

# Database: PostgreSQL via DATABASE_URL (Docker / CI / production), SQLite fallback locally
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if DATABASE_URL:
    DATABASES = {
        "default": dj_database_url.parse(
            DATABASE_URL,
            conn_max_age=int(os.getenv("DB_CONN_MAX_AGE") or "60"),
            conn_health_checks=True,
        )
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = os.getenv("GOZARE_DEFAULT_LANGUAGE") or GOZARE_LANGUAGES_CONFIG.get("default", "fa")
LANGUAGES = [
    (item["code"], item.get("native_name", item["name"]))
    for item in GOZARE_LANGUAGES_CONFIG.get("languages", [])
]
TIME_ZONE = os.getenv("TIME_ZONE") or "UTC"
USE_I18N = True
USE_TZ = True
LOCALE_PATHS = [BASE_DIR / "locale"]

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [path for path in (BASE_DIR / "static", BASE_DIR / "assets") if path.exists()]

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedStaticFilesStorage",
    },
}

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "core.exceptions.gozare_exception_handler",
    "DEFAULT_PAGINATION_CLASS": "core.pagination.GozarePageNumberPagination",
    "PAGE_SIZE": GOZARE_RAG_CONFIG["api"]["page_size"],
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Gozare (گزاره) Document Q&A API",
    "DESCRIPTION": (
        "Bilingual (Persian/English) grounded document Q&A REST API powered by "
        "Django, Django REST Framework, and LangChain."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # Disambiguate the `language` ChoiceField that appears on both Document and
    # Question so drf-spectacular does not generate a collision name like
    # "LanguageC63Enum". Each model gets its own named enum.
    "ENUM_NAME_OVERRIDES": {
        "DocumentLanguageEnum": "documents.models.Document.Language",
        "QuestionLanguageEnum": [
            ("fa", "fa"),
            ("en", "en"),
            ("auto", "auto"),
        ],
    },
}

# Externalized application defaults & pluggable service registries
GOZARE_DEFAULT_THEME = os.getenv("GOZARE_DEFAULT_THEME") or "night"
GOZARE_ACTIVE_LLM_PROVIDER = (
    os.getenv("GOZARE_LLM_PROVIDER") or GOZARE_RAG_CONFIG["llm"]["provider"]
)
GOZARE_ACTIVE_RETRIEVER = os.getenv("GOZARE_RETRIEVER") or "hybrid"
GOZARE_ACTIVE_EMBEDDING_PROVIDER = os.getenv("GOZARE_EMBEDDING_PROVIDER", "").strip()
GOZARE_ACTIVE_RERANKER = os.getenv("GOZARE_RERANKER") or GOZARE_RAG_CONFIG["retrieval"].get(
    "reranker", "heuristic"
)

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_BASE_URL = os.getenv("OPENROUTER_BASE_URL") or GOZARE_RAG_CONFIG["llm"]["base_url"]
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL") or GOZARE_RAG_CONFIG["llm"]["default_model"]
OPENROUTER_SITE_URL = os.getenv("OPENROUTER_SITE_URL") or "http://localhost:8000"
OPENROUTER_APP_NAME = os.getenv("OPENROUTER_APP_NAME") or "Gozare"

GOZARE_SERVICES = {
    "parsers": {
        "docx": "documents.parsers.docx_parser.DocxDocumentParser",
        "txt": "documents.parsers.text_parser.PlainTextDocumentParser",
    },
    "retrievers": {
        "hybrid": "qa.retrieval.hybrid.HybridRetriever",
    },
    "rerankers": {
        "heuristic": "qa.retrieval.reranker.HeuristicReranker",
        "cross_encoder": "qa.retrieval.reranker.CrossEncoderReranker",
    },
    "embeddings": {},
    "llms": {
        "openrouter": "qa.llm.openrouter.OpenRouterLLMProvider",
    },
}
