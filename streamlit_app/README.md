# Gestion des étudiants (Streamlit + MongoDB)

## Champs gérés
- Nom
- Prénom
- Email (unique)
- Filière
- Niveau
- Âge
- Moyenne (/20)

## Installation
Depuis `d:\gestion_etudiant\streamlit_app` :

```bash
python -m pip install -r requirements.txt
```

## Configuration MongoDB
L’application lit:
- `MONGODB_URI` (obligatoire si Mongo n’est pas sur `localhost`)
- `MONGODB_DB` (optionnel, défaut: `gestion_etudiants`)

### Option A — Variables d’environnement (PowerShell)
```powershell
$env:MONGODB_URI="mongodb://localhost:27017"
$env:MONGODB_DB="gestion_etudiants"
```

### Option B — Streamlit secrets
Copie `streamlit_app/.streamlit/secrets.toml.example` vers `streamlit_app/.streamlit/secrets.toml` puis renseigne les valeurs.

## Lancer l’application
Depuis `streamlit_app` :

```bash
streamlit run app.py
```

