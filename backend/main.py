import base64
import os
from copy import deepcopy
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel


BIODIGITAL_TOKEN_URL = "https://apis.biodigital.com/oauth2/v2/token"
BRAIN_MODEL_ID = "production/maleAdult/brain"
FEMALE_ANATOMY_MODEL_ID = "production/femaleAdult/female_anatomy_systemic"

DEFAULT_MODELS = [
    {
        "id": "production/femaleAdult/female_anatomy_systemic",
        "name": "Female Anatomy",
        "category": "Complete Anatomy",
        "widget_path": None,
        "highlights": [
            {
                "label": "Cerebellum & Biceps",
                "object_ids": [
                    "femaleAdult-Cerebellum",
                    "femaleAdult-Cerebellum_53194",
                    "femaleAdult-Cerebellum_53195",
                    "femaleAdult-Cerebellum_53196",
                    "femaleAdult-Cerebellum_53197",
                    "femaleAdult-Cerebellum_53198",
                    "femaleAdult-Cerebellum_53199",
                    "femaleAdult-Cerebellum_53200",
                    "femaleAdult-Biceps_brachii_L",
                    "femaleAdult-Biceps_brachii_R"
                ],
                "color": "#1eff38",
            }
        ],
    },
    {
        "id": "production/maleAdult/beating_heart_02",
        "name": "Beating Heart",
        "category": "Cardiovascular",
        "widget_path": None,
        "highlights": [
            {
                "label": "Left Ventricle",
                "object_ids": ["maleAdult-Left_ventricle"],
                "color": {"tint": [0.9, 0.15, 0.18], "opacity": 1, "brightness": 0, "saturation": 0, "contrast": 0},
            }
        ],
    },
    {
        "id": "production/maleAdult/brain",
        "name": "Brain",
        "category": "Nervous System",
        "widget_path": None,
        "highlights": [
            {
                "label": "Cerebellum",
                "object_ids": [
                    "maleAdult-Cerebellum",
                    "maleAdult-Cerebellum_53194",
                    "maleAdult-Cerebellum_53195",
                    "maleAdult-Cerebellum_53196",
                    "maleAdult-Cerebellum_53197",
                    "maleAdult-Cerebellum_53198",
                    "maleAdult-Cerebellum_53199",
                    "maleAdult-Cerebellum_53200",
                ],
                "color": {"tint": [0.12, 0.76, 0.22], "opacity": 1, "brightness": 0, "saturation": 0, "contrast": 0},
            }
        ],
    },
    {
        "id": "production/femaleAdult/skeletal_system",
        "name": "Skeletal System",
        "category": "Musculoskeletal",
        "widget_path": None,
        "highlights": [
            {
                "label": "Skull",
                "object_ids": [],
                "color": {"tint": [0.8, 0.8, 0.2], "opacity": 1, "brightness": 0, "saturation": 0, "contrast": 0},
            }
        ],
    },
    {
        "id": "production/maleAdult/respiratory_system",
        "name": "Respiratory System",
        "category": "Pulmonary",
        "widget_path": None,
        "highlights": [
            {
                "label": "Right Lung",
                "object_ids": [],
                "color": {"tint": [0.1, 0.7, 0.9], "opacity": 1, "brightness": 0, "saturation": 0, "contrast": 0},
            }
        ],
    },
]


class HighlightColor(BaseModel):
    tint: List[float]
    opacity: float = 1.0
    brightness: float = 0.0
    saturation: float = 0.0
    contrast: float = 0.0


class HighlightRule(BaseModel):
    label: str
    object_ids: List[str]
    color: HighlightColor


class Model(BaseModel):
    id: str
    name: str
    category: str
    widget_path: Optional[str] = None
    highlights: Optional[List[HighlightRule]] = []
    content_api_match: Optional[Any] = None


class ModelResponse(BaseModel):
    models: List[Model]
    content_api_authenticated: bool = False
    content_api_source: Optional[str] = None
    content_api_summary: Optional[Any] = None
    content_api_brain_match: Optional[Any] = None
    content_api_response: Optional[Any] = None


def load_local_env():
    env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    if not os.path.exists(env_path):
        return

    with open(env_path, "r", encoding="utf-8") as env_file:
        for raw_line in env_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue

            name, value = line.split("=", 1)
            os.environ.setdefault(name.strip(), value.strip())


load_local_env()


def get_content_api_token() -> str:
    key = os.getenv("BIODIGITAL_API_KEY")
    secret = os.getenv("BIODIGITAL_API_SECRET")

    if not key or not secret:
        raise HTTPException(
            status_code=500,
            detail="Missing BIODIGITAL_API_KEY or BIODIGITAL_API_SECRET environment variables.",
        )

    auth = base64.b64encode(f"{key}:{secret}".encode("utf-8")).decode("utf-8")

    try:
        response = requests.post(
            BIODIGITAL_TOKEN_URL,
            headers={
                "Content-Type": "application/json;charset=UTF-8",
                "Accept": "application/json",
                "Authorization": f"Basic {auth}",
            },
            json={"grant_type": "client_credentials", "scope": "contentapi"},
            timeout=20,
        )
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"BioDigital OAuth request failed: {exc}") from exc

    if not response.ok:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"BioDigital token request failed: {response.text}",
        )

    payload = response.json()
    token = payload.get("access_token")
    if not token:
        raise HTTPException(status_code=502, detail="No access token returned from BioDigital.")

    return token


def fetch_content_api_models(token: str):
    content_url = os.getenv("BIODIGITAL_CONTENT_API_URL")
    if not content_url:
        return None

    try:
        response = requests.get(
            content_url,
            headers={"Accept": "application/json", "Authorization": f"Bearer {token}"},
            timeout=20,
        )
    except requests.RequestException as exc:
        raise HTTPException(status_code=502, detail=f"BioDigital Content API request failed: {exc}") from exc

    if not response.ok:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"BioDigital Content API request failed: {response.text}",
        )

    return response.json()


def flatten_content_api_items(content_models: Any) -> List[Dict[str, Any]]:
    if not isinstance(content_models, dict):
        return []

    items: List[Dict[str, Any]] = []
    for key, value in content_models.items():
        if key == "service_version" or not isinstance(value, list):
            continue

        for item in value:
            if isinstance(item, dict):
                enriched_item = dict(item)
                enriched_item.setdefault("collection_name", key)
                items.append(enriched_item)

    return items


def summarize_content_item(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "collection_name": item.get("collection_name"),
        "content_id": item.get("content_id"),
        "content_title": item.get("content_title"),
        "content_type": item.get("content_type"),
        "content_accessibility": item.get("content_accessibility"),
        "content_authored_date": item.get("content_authored_date"),
        "content_flags": item.get("content_flags"),
        "content_teams": item.get("content_teams"),
        "content_thumbnail_url": item.get("content_thumbnail_url"),
        "content_url": item.get("content_url"),
    }


def build_content_api_summary(content_models: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(content_models, dict):
        return None

    items = flatten_content_api_items(content_models)
    collections = {
        key: len(value)
        for key, value in content_models.items()
        if key != "service_version" and isinstance(value, list)
    }

    return {
        "service_version": content_models.get("service_version"),
        "collection_counts": collections,
        "total_items": len(items),
        "items": [summarize_content_item(item) for item in items],
        "anatomy_object_ids_available": False,
        "note": "This configured Content API collection endpoint returns content metadata and bookmark URLs, not anatomy object IDs.",
    }


def find_female_anatomy_content_item(content_models: Any) -> Optional[Dict[str, Any]]:
    items = flatten_content_api_items(content_models)

    # Search for female complete anatomy or human model
    for item in items:
        title = str(item.get("content_title") or "").strip().lower()
        if "female" in title and ("anatomy" in title or "human" in title or "complete" in title):
            return item

    # Fallback to any female model in library
    for item in items:
        title = str(item.get("content_title") or "").strip().lower()
        if "female" in title:
            return item

    return None


def find_brain_content_item(content_models: Any) -> Optional[Dict[str, Any]]:
    items = flatten_content_api_items(content_models)

    for item in items:
        title = str(item.get("content_title") or "").strip().lower()
        if title == "brain":
            return item

    for item in items:
        title = str(item.get("content_title") or "").strip().lower()
        if "brain" in title:
            return item

    return None


def extract_bookmark_id(content_url: Optional[str]) -> Optional[str]:
    if not content_url:
        return None

    parsed_url = urlparse(content_url)
    bookmark_ids = parse_qs(parsed_url.query).get("be", [])
    return bookmark_ids[0] if bookmark_ids else None


def enrich_models_with_content_api(content_models: Any) -> Dict[str, Any]:
    models = deepcopy(DEFAULT_MODELS)

    # Match Brain from library
    brain_item = find_brain_content_item(content_models)
    brain_match_summary = summarize_content_item(brain_item) if brain_item else None

    if brain_match_summary:
        brain_match_summary["bookmark_id"] = extract_bookmark_id(brain_match_summary.get("content_url"))

        for model in models:
            if model["id"] == BRAIN_MODEL_ID:
                model["content_api_match"] = {
                    "bookmark_id": brain_match_summary["bookmark_id"],
                    "content_id": brain_match_summary.get("content_id"),
                    "content_title": brain_match_summary.get("content_title"),
                    "content_type": brain_match_summary.get("content_type"),
                    "content_url": brain_match_summary.get("content_url"),
                }
                break

    # Match Female Anatomy from library
    female_item = find_female_anatomy_content_item(content_models)
    female_match_summary = summarize_content_item(female_item) if female_item else None

    if female_match_summary:
        female_match_summary["bookmark_id"] = extract_bookmark_id(female_match_summary.get("content_url"))

        for model in models:
            if model["id"] == FEMALE_ANATOMY_MODEL_ID:
                model["content_api_match"] = {
                    "bookmark_id": female_match_summary["bookmark_id"],
                    "content_id": female_match_summary.get("content_id"),
                    "content_title": female_match_summary.get("content_title"),
                    "content_type": female_match_summary.get("content_type"),
                    "content_url": female_match_summary.get("content_url"),
                }
                break

    return {
        "models": models,
        "brain_match": brain_match_summary,
        "female_match": female_match_summary,
        "summary": build_content_api_summary(content_models),
    }

app = FastAPI(title="BioDigital Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}


@app.get("/api/models", response_model=ModelResponse)
def get_models():
    token = None
    content_models = None
    models = deepcopy(DEFAULT_MODELS)
    content_api_summary = None
    brain_match = None

    try:
        if os.getenv("BIODIGITAL_API_KEY") and os.getenv("BIODIGITAL_API_SECRET"):
            token = get_content_api_token()
            content_models = fetch_content_api_models(token)
    except HTTPException as exc:
        print(f"BioDigital Content API fallback: {exc.detail}")

    if content_models is not None:
        enriched = enrich_models_with_content_api(content_models)
        models = enriched["models"]
        content_api_summary = enriched["summary"]
        brain_match = enriched["brain_match"]

        print("BioDigital Content API summary:", content_api_summary)
        if brain_match:
            print("BioDigital matched brain content:", brain_match)

    response = {"models": models}
    if token:
        response["content_api_authenticated"] = True
    if content_models is not None:
        response["content_api_summary"] = content_api_summary
        response["content_api_brain_match"] = brain_match
        response["content_api_response"] = content_models
        response["content_api_source"] = os.getenv("BIODIGITAL_CONTENT_API_URL")

    return response


@app.get("/api/viewer-token")
def get_viewer_token():
    return {"access_token": get_content_api_token()}


@app.get("/api/viewer-config")
def get_viewer_config():
    developer_key = os.getenv("BIODIGITAL_DEVELOPER_KEY") or os.getenv("BIODIGITAL_API_KEY")

    if not developer_key:
        raise HTTPException(
            status_code=500,
            detail="Missing BIODIGITAL_DEVELOPER_KEY or BIODIGITAL_API_KEY environment variable.",
        )

    return {"developer_key": developer_key}
