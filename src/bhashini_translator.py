"""
Bhashini (MeitY Dhruva) Translation Module for Geo-Smart BESS.
Supports English + all 22 Scheduled Indian Languages with in-memory caching,
batched pipeline inference, and graceful English fallback when BHASHINI_API_KEY
is not configured or the upstream gateway is unavailable.
"""
import os
from typing import Optional
import requests
from pydantic import BaseModel, Field

DHRUVA_PIPELINE_URL = os.getenv(
    "BHASHINI_PIPELINE_URL",
    "https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
)
DEFAULT_SERVICE_ID = os.getenv(
    "BHASHINI_SERVICE_ID",
    "ai4bharat/indictrans-v2-all-gpu--t4",
)

SUPPORTED_LANGUAGES = [
    {"code": "en",  "name": "English",   "native": "English"},
    {"code": "hi",  "name": "Hindi",     "native": "हिन्दी"},
    {"code": "bn",  "name": "Bengali",   "native": "বাংলা"},
    {"code": "te",  "name": "Telugu",    "native": "తెలుగు"},
    {"code": "mr",  "name": "Marathi",   "native": "मराठी"},
    {"code": "ta",  "name": "Tamil",     "native": "தமிழ்"},
    {"code": "ur",  "name": "Urdu",      "native": "اردو"},
    {"code": "gu",  "name": "Gujarati",  "native": "ગુજરાતી"},
    {"code": "kn",  "name": "Kannada",   "native": "ಕನ್ನಡ"},
    {"code": "ml",  "name": "Malayalam", "native": "മലയാളം"},
    {"code": "or",  "name": "Odia",      "native": "ଓଡ଼ିଆ"},
    {"code": "pa",  "name": "Punjabi",   "native": "ਪੰਜਾਬੀ"},
    {"code": "as",  "name": "Assamese",  "native": "অসমীয়া"},
    {"code": "mai", "name": "Maithili",  "native": "मैथिली"},
    {"code": "sat", "name": "Santali",   "native": "ᱥᱟᱱᱛᱟᱲᱤ"},
    {"code": "ks",  "name": "Kashmiri",  "native": "कॉशुर / کٲشُر"},
    {"code": "ne",  "name": "Nepali",    "native": "नेपाली"},
    {"code": "sd",  "name": "Sindhi",    "native": "سنڌي / सिन्धी"},
    {"code": "doi", "name": "Dogri",     "native": "डोगरी"},
    {"code": "kok", "name": "Konkani",   "native": "कोंकणी"},
    {"code": "mni", "name": "Manipuri",  "native": "মৈতৈলোন্"},
    {"code": "brx", "name": "Bodo",      "native": "बड़ो"},
    {"code": "sa",  "name": "Sanskrit",  "native": "संस्कृतम्"},
]
VALID_LANG_CODES = {item["code"] for item in SUPPORTED_LANGUAGES}

# Bounded in-memory translation cache: (source_lang, target_lang, text) -> translated
_CACHE: dict[tuple[str, str, str], str] = {}
_MAX_CACHE_ENTRIES = 10000


class TranslateRequest(BaseModel):
    target_lang: str = Field("hi", description="ISO-639 code from /languages")
    texts: list[str] = Field(..., min_length=1, max_length=40)
    source_lang: str = Field("en")


def translate_batch(req: TranslateRequest) -> dict:
    src = req.source_lang.strip().lower()
    tgt = req.target_lang.strip().lower()

    if tgt not in VALID_LANG_CODES:
        return {
            "source_lang": src,
            "target_lang": tgt,
            "translations": req.texts,
            "fallback": True,
            "status": f"unsupported_language:{tgt}",
            "cache_hits": 0,
        }

    if tgt == src:
        return {
            "source_lang": src,
            "target_lang": tgt,
            "translations": req.texts,
            "fallback": False,
            "status": "passthrough",
            "cache_hits": len(req.texts),
        }

    results: list[Optional[str]] = [None] * len(req.texts)
    missing_indices: list[int] = []
    missing_texts: list[str] = []
    cache_hits = 0

    for idx, txt in enumerate(req.texts):
        cleaned = (txt or "").strip()
        if not cleaned:
            results[idx] = txt
            cache_hits += 1
            continue
        key = (src, tgt, cleaned)
        if key in _CACHE:
            results[idx] = _CACHE[key]
            cache_hits += 1
        else:
            missing_indices.append(idx)
            missing_texts.append(cleaned)

    if not missing_texts:
        return {
            "source_lang": src,
            "target_lang": tgt,
            "translations": [r if r is not None else "" for r in results],
            "fallback": False,
            "status": "cache_hit",
            "cache_hits": cache_hits,
        }

    api_key = os.getenv("BHASHINI_API_KEY", "").strip()
    if not api_key:
        for idx, txt in zip(missing_indices, missing_texts):
            results[idx] = txt
        return {
            "source_lang": src,
            "target_lang": tgt,
            "translations": [r if r is not None else "" for r in results],
            "fallback": True,
            "status": "missing_api_key",
            "cache_hits": cache_hits,
        }

    payload = {
        "pipelineTasks": [
            {
                "taskType": "translation",
                "config": {
                    "language": {
                        "sourceLanguage": src,
                        "targetLanguage": tgt,
                    },
                    "serviceId": DEFAULT_SERVICE_ID,
                },
            }
        ],
        "inputData": {
            "input": [{"source": t} for t in missing_texts]
        },
    }
    # Bhashini Dhruva requires the raw inference key in Authorization (no "Bearer " prefix)
    headers = {
        "Authorization": api_key,
        "Content-Type": "application/json",
    }

    try:
        resp = requests.post(DHRUVA_PIPELINE_URL, json=payload, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        outputs = data.get("pipelineResponse", [{}])[0].get("output", [])
        if len(outputs) != len(missing_texts):
            raise ValueError("Mismatched Bhashini output length")

        if len(_CACHE) + len(missing_texts) > _MAX_CACHE_ENTRIES:
            _CACHE.clear()

        for idx, src_txt, out_item in zip(missing_indices, missing_texts, outputs):
            translated = out_item.get("target") or src_txt
            results[idx] = translated
            _CACHE[(src, tgt, src_txt)] = translated

        return {
            "source_lang": src,
            "target_lang": tgt,
            "translations": [r if r is not None else "" for r in results],
            "fallback": False,
            "status": "bhashini_ok",
            "cache_hits": cache_hits,
        }
    except Exception as exc:
        for idx, txt in zip(missing_indices, missing_texts):
            results[idx] = txt
        return {
            "source_lang": src,
            "target_lang": tgt,
            "translations": [r if r is not None else "" for r in results],
            "fallback": True,
            "status": f"api_error:{type(exc).__name__}",
            "cache_hits": cache_hits,
        }
