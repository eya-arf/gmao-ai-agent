import json
import sys
from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from src import config
from src.agent import run_agent
from src.tools import generate_alert_report
from src.utils import calculate_kpis_from_df, load_gmao_data


def _read_json(path: Path):
    try:
        with path.open("r", encoding="utf-8") as file_obj:
            return json.load(file_obj)
    except Exception:
        return None


def _load_history(alert_dir: Path) -> list[dict]:
    history = []
    for path in sorted(alert_dir.glob("alert_report_*.json"), reverse=True)[:5]:
        payload = _read_json(path)
        if not payload:
            continue
        history.append(
            {
                "file": path.name,
                "generated_at": payload.get("generated_at", "n/a"),
                "alerts": len(payload.get("alerts", [])),
                "equipments": payload.get("analyzed_equipments", 0),
            }
        )
    return history

st.set_page_config(page_title="Agent IA GMAO", layout="wide")
st.title("🤖 Agent Intelligent GMAO")
st.caption("Analyse automatique des indicateurs de maintenance (MTBF, MTTR, Disponibilité)")

alert_dir = config.get_alert_output_dir()
latest_alert_path = alert_dir / "latest_alert_report.json"

try:
    data_df = load_gmao_data()
except Exception as exc:
    data_df = None
    st.error(f"Impossible de charger les donnees GMAO: {exc}")

with st.sidebar:
    st.header("Filtres")

    selected_equipment = None
    selected_range = None
    if data_df is not None and not data_df.empty:
        equipments = sorted(data_df["equipment_id"].unique().tolist())
        selected_equipment = st.selectbox("Equipement", options=equipments)

        min_date = data_df["date"].min().date()
        max_date = data_df["date"].max().date()
        selected_range = st.date_input(
            "Periode",
            value=(min_date, max_date),
            min_value=min_date,
            max_value=max_date,
        )

        if st.button("Apercu KPI filtre"):
            if isinstance(selected_range, tuple) and len(selected_range) == 2:
                start_date, end_date = selected_range
                filtered = data_df[
                    (data_df["equipment_id"] == selected_equipment)
                    & (data_df["date"].dt.date >= start_date)
                    & (data_df["date"].dt.date <= end_date)
                ].copy()
                if filtered.empty:
                    st.warning("Aucune donnee sur la periode choisie.")
                else:
                    kpi = calculate_kpis_from_df(filtered)
                    st.metric("MTBF", "inf" if kpi.mtbf == float("inf") else f"{kpi.mtbf:.2f} h")
                    st.metric("MTTR", f"{kpi.mttr:.2f} h")
                    st.metric("Disponibilite", f"{kpi.availability:.1f}%")
                    st.metric("Interventions", str(kpi.interventions))

    st.divider()
    if st.button("Generer rapport d alertes"):
        with st.spinner("Generation du rapport en cours..."):
            report = generate_alert_report.invoke({})
        st.success("Rapport genere.")
        st.text(report)

if "messages" not in st.session_state:
    st.session_state.messages = []

left_col, right_col = st.columns([2, 1])

with right_col:
    st.subheader("Alertes courantes")
    latest_payload = _read_json(latest_alert_path)
    if latest_payload:
        alerts = latest_payload.get("alerts", [])
        st.write(f"Date: {latest_payload.get('generated_at', 'n/a')}")
        st.write(f"Alertes: {len(alerts)}")
        if alerts:
            for alert in alerts[:8]:
                st.write(
                    f"- [{alert.get('severity', '').upper()}] {alert.get('equipment', 'n/a')} | "
                    f"{alert.get('type', 'n/a')}"
                )
        else:
            st.info("Aucune alerte active.")
    else:
        st.info("Aucun rapport d alerte disponible.")

    st.subheader("Historique recent")
    history = _load_history(alert_dir)
    if history:
        st.dataframe(history, use_container_width=True)
    else:
        st.caption("Historique vide.")

with left_col:
    st.subheader("Assistant maintenance")
    for msg in st.session_state.messages:
        st.chat_message(msg["role"]).write(msg["content"])

    if prompt := st.chat_input("Posez une question sur la maintenance..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        st.chat_message("user").write(prompt)

        with st.spinner("Analyse en cours..."):
            response = run_agent(prompt)

        st.session_state.messages.append({"role": "assistant", "content": response})
        st.chat_message("assistant").write(response)
