from langchain.tools import tool

from src import config
from src.utils import (
    calculate_kpis_from_df,
    filter_equipment,
    load_gmao_data,
    persist_alert_payload,
    split_baseline_recent,
)


def _format_number(value: float, decimals: int = 2) -> str:
    if value == float("inf"):
        return "inf"
    return f"{value:.{decimals}f}"


def _safe_ratio(num: float, den: float) -> float | None:
    if den <= 0:
        return None
    return num / den


def _build_equipment_alerts(equipment: str, baseline, recent) -> list[dict]:
    alerts: list[dict] = []

    mtbf_drop = None
    if baseline.mtbf == float("inf") and recent.failures > 0:
        mtbf_drop = 1.0
    elif baseline.mtbf != float("inf") and recent.mtbf != float("inf") and baseline.mtbf > 0:
        mtbf_drop = (baseline.mtbf - recent.mtbf) / baseline.mtbf

    if mtbf_drop is not None and mtbf_drop >= config.MTBF_DROP_THRESHOLD:
        severity = "critique" if mtbf_drop >= 0.35 else "warning"
        alerts.append(
            {
                "equipment": equipment,
                "type": "MTBF",
                "severity": severity,
                "message": (
                    f"Derive MTBF: baisse de {mtbf_drop * 100:.1f}% "
                    f"(baseline={_format_number(baseline.mtbf)}h, recent={_format_number(recent.mtbf)}h)."
                ),
            }
        )

    mttr_rise = None
    if baseline.mttr == 0 and recent.mttr > 0:
        mttr_rise = 1.0
    else:
        mttr_rise = _safe_ratio(recent.mttr - baseline.mttr, baseline.mttr)

    if mttr_rise is not None and mttr_rise >= config.MTTR_RISE_THRESHOLD:
        severity = "critique" if mttr_rise >= 0.50 else "warning"
        alerts.append(
            {
                "equipment": equipment,
                "type": "MTTR",
                "severity": severity,
                "message": (
                    f"Derive MTTR: hausse de {mttr_rise * 100:.1f}% "
                    f"(baseline={_format_number(baseline.mttr)}h, recent={_format_number(recent.mttr)}h)."
                ),
            }
        )

    if recent.availability < config.AVAILABILITY_WARNING_THRESHOLD:
        severity = "critique" if recent.availability < config.AVAILABILITY_CRITICAL_THRESHOLD else "warning"
        alerts.append(
            {
                "equipment": equipment,
                "type": "Disponibilite",
                "severity": severity,
                "message": (
                    f"Disponibilite basse: {_format_number(recent.availability, 1)}% "
                    f"(seuil warning={config.AVAILABILITY_WARNING_THRESHOLD}%)."
                ),
            }
        )

    baseline_daily_interventions = baseline.interventions / max(1, config.BASELINE_WINDOW_DAYS)
    recent_daily_interventions = recent.interventions / max(1, config.RECENT_WINDOW_DAYS)
    interventions_rise = _safe_ratio(
        recent_daily_interventions - baseline_daily_interventions,
        baseline_daily_interventions,
    )

    if interventions_rise is not None and interventions_rise >= config.INTERVENTION_RISE_THRESHOLD:
        severity = "warning"
        if interventions_rise >= 0.80:
            severity = "critique"
        alerts.append(
            {
                "equipment": equipment,
                "type": "Interventions",
                "severity": severity,
                "message": (
                    f"Interventions en hausse: {interventions_rise * 100:.1f}% "
                    f"(baseline={baseline_daily_interventions:.2f}/j, recent={recent_daily_interventions:.2f}/j)."
                ),
            }
        )

    return alerts

@tool
def calculate_kpis(equipment: str) -> str:
    """Calcule MTBF, MTTR et disponibilité pour un équipement spécifique"""
    try:
        df = load_gmao_data()
        eq_df = filter_equipment(df, equipment)
        kpi = calculate_kpis_from_df(eq_df)
    except Exception as exc:
        return f"Erreur lors du calcul des KPI: {exc}"

    return (
        f"MTBF: {_format_number(kpi.mtbf)}h | "
        f"MTTR: {_format_number(kpi.mttr)}h | "
        f"Disponibilite: {_format_number(kpi.availability, 1)}% | "
        f"Interventions: {kpi.interventions}"
    )

@tool
def list_equipments() -> str:
    """Liste tous les équipements disponibles"""
    try:
        df = load_gmao_data()
    except Exception as exc:
        return f"Erreur lors du chargement des equipements: {exc}"

    equipments = sorted(df["equipment_id"].unique().tolist())
    return str(equipments)

@tool
def generate_alert_report() -> str:
    """Analyse complète et génère un rapport d'alertes"""
    try:
        df = load_gmao_data()
    except Exception as exc:
        return f"Erreur lors de la generation du rapport d'alertes: {exc}"

    all_alerts: list[dict] = []
    analyzed_equipments = 0
    skipped_equipments: list[str] = []

    for equipment in sorted(df["equipment_id"].unique().tolist()):
        eq_df = df[df["equipment_id"] == equipment].copy()
        baseline_df, recent_df = split_baseline_recent(eq_df)
        if baseline_df.empty or recent_df.empty:
            skipped_equipments.append(equipment)
            continue

        baseline_kpi = calculate_kpis_from_df(baseline_df)
        recent_kpi = calculate_kpis_from_df(recent_df)
        analyzed_equipments += 1

        alerts = _build_equipment_alerts(equipment, baseline_kpi, recent_kpi)
        all_alerts.extend(alerts)

    severity_rank = {"critique": 0, "warning": 1}
    all_alerts = sorted(all_alerts, key=lambda x: severity_rank.get(x["severity"], 99))

    payload = {
        "generated_at": df["date"].max().strftime("%Y-%m-%d"),
        "window_days": {
            "baseline": config.BASELINE_WINDOW_DAYS,
            "recent": config.RECENT_WINDOW_DAYS,
        },
        "analyzed_equipments": analyzed_equipments,
        "skipped_equipments": skipped_equipments,
        "alerts": all_alerts,
    }

    output_path = persist_alert_payload(payload)

    report_lines = [
        "Rapport d'Alertes GMAO",
        f"Equipements analyses: {analyzed_equipments}",
        f"Alertes detectees: {len(all_alerts)}",
    ]

    if skipped_equipments:
        report_lines.append("Equipements ignores (donnees insuffisantes): " + ", ".join(skipped_equipments))

    if not all_alerts:
        report_lines.append("Aucune derive significative detectee sur la fenetre analysee.")
    else:
        report_lines.append("Details:")
        for alert in all_alerts:
            report_lines.append(f"- [{alert['severity'].upper()}] {alert['equipment']} | {alert['type']} | {alert['message']}")

    report_lines.append(f"Historique enregistre: {output_path}")
    return "\n".join(report_lines)
