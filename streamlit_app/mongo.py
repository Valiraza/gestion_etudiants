from __future__ import annotations

import os
from typing import Any, Dict, Optional

import streamlit as st
from bson import ObjectId
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database


def _get_mongo_uri() -> str:
    uri = None
    try:
        uri = st.secrets.get("MONGODB_URI")  # type: ignore[attr-defined]
    except Exception:
        uri = None

    uri = uri or os.getenv("MONGODB_URI") or "mongodb://localhost:27017"
    return uri


@st.cache_resource(show_spinner=False)
def get_client() -> MongoClient:
    uri = _get_mongo_uri()
    return MongoClient(uri, serverSelectionTimeoutMS=4000)


def get_db() -> Database:
    client = get_client()
    try:
        name = st.secrets.get("MONGODB_DB")  # type: ignore[attr-defined]
    except Exception:
        name = None
    db_name = name or os.getenv("MONGODB_DB") or "gestion_etudiants"
    return client[db_name]


def get_students_collection() -> Collection:
    db = get_db()
    return db["etudiants"]


def oid(value: str) -> ObjectId:
    return ObjectId(value)


def normalize_student(doc: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(doc)
    if "_id" in out:
        out["_id"] = str(out["_id"])
    return out


def ensure_indexes() -> None:
    col = get_students_collection()
    # Unique email to avoid duplicates
    col.create_index("email", unique=True)

