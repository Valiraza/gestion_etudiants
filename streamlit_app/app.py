from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import streamlit as st
from pymongo.errors import DuplicateKeyError, ServerSelectionTimeoutError

from mongo import ensure_indexes, get_client, get_students_collection, normalize_student, oid


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def validate_student(payload: Dict[str, Any]) -> Tuple[bool, List[str]]:
    errors: List[str] = []

    nom = (payload.get("nom") or "").strip()
    prenom = (payload.get("prenom") or "").strip()
    email = (payload.get("email") or "").strip().lower()
    filiere = (payload.get("filiere") or "").strip()
    niveau = (payload.get("niveau") or "").strip()

    age = payload.get("age")
    moyenne = payload.get("moyenne")

    if not nom:
        errors.append("Nom est obligatoire.")
    if not prenom:
        errors.append("Prénom est obligatoire.")
    if not email or not EMAIL_RE.match(email):
        errors.append("Email invalide.")
    if not filiere:
        errors.append("Filière est obligatoire.")
    if not niveau:
        errors.append("Niveau est obligatoire.")

    try:
        age_i = int(age)
        if age_i < 10 or age_i > 120:
            errors.append("Âge doit être entre 10 et 120.")
    except Exception:
        errors.append("Âge doit être un entier.")

    try:
        moy_f = float(moyenne)
        if moy_f < 0 or moy_f > 20:
            errors.append("Moyenne doit être entre 0 et 20.")
    except Exception:
        errors.append("Moyenne doit être un nombre.")

    payload["nom"] = nom
    payload["prenom"] = prenom
    payload["email"] = email
    payload["filiere"] = filiere
    payload["niveau"] = niveau
    payload["age"] = int(age) if str(age).strip() != "" else age
    payload["moyenne"] = float(moyenne) if str(moyenne).strip() != "" else moyenne

    return (len(errors) == 0), errors


def ping_mongo() -> Optional[str]:
    try:
        client = get_client()
        client.admin.command("ping")
        return None
    except ServerSelectionTimeoutError as e:
        return str(e)


def page_ajouter() -> None:
    st.subheader("Ajouter un étudiant")
    col = get_students_collection()

    with st.form("create_student", clear_on_submit=False):
        c1, c2 = st.columns(2)
        with c1:
            nom = st.text_input("Nom")
            filiere = st.text_input("Filière")
            age = st.number_input("Âge", min_value=0, max_value=150, value=18, step=1)
        with c2:
            prenom = st.text_input("Prénom")
            niveau = st.selectbox("Niveau", ["L1", "L2", "L3", "M1", "M2", "Autre"])
            moyenne = st.number_input("Moyenne (/20)", min_value=0.0, max_value=20.0, value=10.0, step=0.25)

        email = st.text_input("Email")
        submitted = st.form_submit_button("Enregistrer")

    if not submitted:
        return

    payload: Dict[str, Any] = {
        "nom": nom,
        "prenom": prenom,
        "email": email,
        "filiere": filiere,
        "niveau": niveau,
        "age": age,
        "moyenne": moyenne,
    }

    ok, errors = validate_student(payload)
    if not ok:
        st.error(" | ".join(errors))
        return

    payload["created_at"] = now_utc()
    payload["updated_at"] = now_utc()

    try:
        col.insert_one(payload)
        st.success("Étudiant ajouté.")
    except DuplicateKeyError:
        st.error("Cet email existe déjà.")


def _load_students(
    q: str,
    filiere: str,
    niveau: str,
    sort_by: str,
    sort_dir: str,
) -> List[Dict[str, Any]]:
    col = get_students_collection()

    query: Dict[str, Any] = {}
    if q.strip():
        q2 = re.escape(q.strip())
        query["$or"] = [
            {"nom": {"$regex": q2, "$options": "i"}},
            {"prenom": {"$regex": q2, "$options": "i"}},
            {"email": {"$regex": q2, "$options": "i"}},
        ]
    if filiere != "Toutes":
        query["filiere"] = filiere
    if niveau != "Tous":
        query["niveau"] = niveau

    sort_field = {
        "Nom": "nom",
        "Prénom": "prenom",
        "Email": "email",
        "Filière": "filiere",
        "Niveau": "niveau",
        "Âge": "age",
        "Moyenne": "moyenne",
        "Modifié": "updated_at",
    }[sort_by]
    direction = 1 if sort_dir == "ASC" else -1

    docs = list(col.find(query).sort(sort_field, direction))
    return [normalize_student(d) for d in docs]


def page_liste_modifier_supprimer() -> None:
    st.subheader("Liste / Modifier / Supprimer")

    col = get_students_collection()

    with st.expander("Filtres", expanded=True):
        f1, f2, f3, f4 = st.columns([2, 2, 2, 2])
        with f1:
            q = st.text_input("Recherche (nom/prénom/email)", value="")
        with f2:
            filieres = sorted({d.get("filiere", "") for d in col.find({}, {"filiere": 1}) if d.get("filiere")})
            filiere = st.selectbox("Filière", ["Toutes", *filieres])
        with f3:
            niveaux = ["Tous", "L1", "L2", "L3", "M1", "M2", "Autre"]
            niveau = st.selectbox("Niveau", niveaux)
        with f4:
            sort_by = st.selectbox("Trier par", ["Nom", "Prénom", "Moyenne", "Âge", "Modifié"])
            sort_dir = st.selectbox("Sens", ["ASC", "DESC"])

    docs = _load_students(q=q, filiere=filiere, niveau=niveau, sort_by=sort_by, sort_dir=sort_dir)
    if not docs:
        st.info("Aucun étudiant trouvé.")
        return

    df = pd.DataFrame(docs)
    if "_id" in df.columns:
        df = df.rename(columns={"_id": "id"})
    show_cols = [c for c in ["id", "nom", "prenom", "email", "filiere", "niveau", "age", "moyenne"] if c in df.columns]
    st.dataframe(df[show_cols], use_container_width=True, hide_index=True)

    st.divider()
    st.markdown("### Sélection")
    options = [{"id": d.get("_id"), "label": f"{d.get('nom','')} {d.get('prenom','')} — {d.get('email','')}"} for d in docs]
    selected = st.selectbox("Étudiant", options=options, format_func=lambda x: x["label"])
    selected_id = selected["id"]
    if not selected_id:
        return

    current = col.find_one({"_id": oid(selected_id)})
    if not current:
        st.warning("Étudiant introuvable (peut-être supprimé).")
        return

    c = normalize_student(current)

    with st.form("update_student"):
        c1, c2 = st.columns(2)
        with c1:
            nom = st.text_input("Nom", value=c.get("nom", ""))
            filiere2 = st.text_input("Filière", value=c.get("filiere", ""))
            age = st.number_input("Âge", min_value=0, max_value=150, value=int(c.get("age", 18)), step=1)
        with c2:
            prenom = st.text_input("Prénom", value=c.get("prenom", ""))
            niveau2 = st.selectbox("Niveau", ["L1", "L2", "L3", "M1", "M2", "Autre"], index=max(0, ["L1", "L2", "L3", "M1", "M2", "Autre"].index(c.get("niveau", "L1")) if c.get("niveau", "L1") in ["L1", "L2", "L3", "M1", "M2", "Autre"] else 0))
            moyenne = st.number_input("Moyenne (/20)", min_value=0.0, max_value=20.0, value=float(c.get("moyenne", 10.0)), step=0.25)

        email = st.text_input("Email", value=c.get("email", ""))
        submitted = st.form_submit_button("Mettre à jour")

    if submitted:
        payload: Dict[str, Any] = {
            "nom": nom,
            "prenom": prenom,
            "email": email,
            "filiere": filiere2,
            "niveau": niveau2,
            "age": age,
            "moyenne": moyenne,
        }
        ok, errors = validate_student(payload)
        if not ok:
            st.error(" | ".join(errors))
        else:
            payload["updated_at"] = now_utc()
            try:
                col.update_one({"_id": oid(selected_id)}, {"$set": payload})
                st.success("Mise à jour effectuée.")
                st.rerun()
            except DuplicateKeyError:
                st.error("Cet email existe déjà.")

    st.divider()
    st.markdown("### Suppression")
    confirm = st.checkbox("Je confirme la suppression définitive", value=False)
    if st.button("Supprimer", type="primary", disabled=not confirm):
        col.delete_one({"_id": oid(selected_id)})
        st.success("Étudiant supprimé.")
        st.rerun()


def main() -> None:
    st.set_page_config(page_title="Gestion des étudiants", layout="wide")
    st.title("Gestion des étudiants")

    err = ping_mongo()
    if err:
        st.error(
            "Connexion MongoDB impossible. "
            "Configure `MONGODB_URI` (env) ou `.streamlit/secrets.toml`.\n\n"
            f"Détail: {err}"
        )
        st.stop()

    ensure_indexes()

    with st.sidebar:
        st.markdown("## Menu")
        page = st.radio("Navigation", ["Ajouter", "Liste / Modifier / Supprimer"])

    if page == "Ajouter":
        page_ajouter()
    else:
        page_liste_modifier_supprimer()


if __name__ == "__main__":
    main()

