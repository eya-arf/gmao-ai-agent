# Agent IA GMAO (MVP)

Agent conversationnel base sur des regles simples pour analyser des indicateurs de maintenance GMAO et detecter automatiquement des derives de performance, avec Groq comme fournisseur LLM.

## Objectif

Le projet aide un responsable maintenance a piloter ses equipements via:

- Calcul des KPI: MTBF, MTTR, disponibilite, interventions.
- Detection de derives a partir de fenetres temporelles.
- Generation d'un rapport d'alertes exploitable.
- Historisation des alertes dans des fichiers JSON.

## Structure du projet

- `src/agent.py`: orchestration LangChain + LLM.
- `src/tools.py`: outils metier exposes a l'agent (KPI, liste equipements, alertes).
- `src/utils.py`: validation de donnees, calculs KPI, persistance des alertes.
- `src/config.py`: configuration des seuils et chemins.
- `app/streamlit_app.py`: interface web.
- `main.py`: interface CLI.
- `data/gmao_data.csv`: source de donnees GMAO (CSV).
- `outputs/alerts/`: rapports d'alertes JSON generes.
- `tests/test_tools.py`: tests unitaires du MVP.

## Regles d'alerte implementees

Comparaison entre:

- baseline: `30` jours precedant la fenetre recente.
- recent: `7` derniers jours.

Alertes declenchees si:

- Baisse MTBF >= `20%`.
- Hausse MTTR >= `30%`.
- Disponibilite recente < `90%` (critique si < `85%`).
- Hausse interventions/jour >= `40%`.

Les seuils sont centralises dans `src/config.py`.

## Installation

```bash
python -m pip install -r requirements.txt
```

Variables d'environnement:

- `GROQ_API_KEY`: cle API Groq (necessaire pour l'agent conversationnel).
- `GROQ_MODEL`: nom du modele Groq a utiliser (optionnel, valeur par defaut: `llama-3.1-70b-versatile`).
- `GMAO_DATA_PATH`: chemin CSV alternatif.
- `GMAO_ALERTS_DIR`: dossier de sortie des alertes.

## Execution

### CLI

```bash
python main.py
```

Exemples de questions:

- `Donne les KPI de Pompe_01`
- `Liste les equipements disponibles`
- `Genere un rapport d alertes`

### Streamlit

```bash
streamlit run app/streamlit_app.py
```

## Tests

```bash
python -m pytest -q
```

## Limites actuelles (MVP)

- Logique basee sur des regles fixes (pas de modele predictif).
- Source de donnees CSV uniquement.
- Pas de gestion multi-utilisateur.

## Prochaine etape recommandee

Ajouter un panneau Streamlit de supervision (filtres equipement/periode + historique des alertes en lecture directe depuis `outputs/alerts/latest_alert_report.json`).
