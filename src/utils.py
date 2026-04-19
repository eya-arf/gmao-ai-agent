from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from src import config


REQUIRED_COLUMNS = {
	"equipment_id",
	"date",
	"operating_hours",
	"failures",
	"repair_time_hours",
	"interventions",
}


@dataclass
class KpiSnapshot:
	mtbf: float
	mttr: float
	availability: float
	interventions: int
	failures: int
	operating_hours: float


def load_gmao_data(data_path: Path | None = None) -> pd.DataFrame:
	path = data_path or config.get_data_path()
	if not path.exists():
		raise FileNotFoundError(f"Fichier de donnees introuvable: {path}")

	df = pd.read_csv(path)
	return validate_data_schema(df)


def validate_data_schema(df: pd.DataFrame) -> pd.DataFrame:
	missing_columns = REQUIRED_COLUMNS - set(df.columns)
	if missing_columns:
		missing = ", ".join(sorted(missing_columns))
		raise ValueError(f"Colonnes obligatoires manquantes: {missing}")

	validated = df.copy()
	validated["date"] = pd.to_datetime(validated["date"], errors="coerce")
	if validated["date"].isna().any():
		raise ValueError("La colonne 'date' contient des valeurs invalides.")

	numeric_columns = ["operating_hours", "failures", "repair_time_hours", "interventions"]
	for column in numeric_columns:
		validated[column] = pd.to_numeric(validated[column], errors="coerce")
		if validated[column].isna().any():
			raise ValueError(f"La colonne '{column}' contient des valeurs non numeriques.")

	if (validated[numeric_columns] < 0).any().any():
		raise ValueError("Les indicateurs numeriques ne peuvent pas etre negatifs.")

	validated["equipment_id"] = validated["equipment_id"].astype(str)
	validated["failures"] = validated["failures"].astype(int)
	validated["interventions"] = validated["interventions"].astype(int)
	validated = validated.sort_values(["equipment_id", "date"]).reset_index(drop=True)

	return validated


def filter_equipment(df: pd.DataFrame, equipment: str) -> pd.DataFrame:
	eq_df = df[df["equipment_id"] == equipment].copy()
	if eq_df.empty:
		raise ValueError(f"Equipement inconnu: {equipment}")
	return eq_df


def calculate_kpis_from_df(eq_df: pd.DataFrame) -> KpiSnapshot:
	total_uptime = float(eq_df["operating_hours"].sum())
	total_failures = int(eq_df["failures"].sum())
	total_repair = float(eq_df["repair_time_hours"].sum())
	total_interventions = int(eq_df["interventions"].sum())

	if total_failures > 0:
		mtbf = total_uptime / total_failures
		mttr = total_repair / total_failures
	else:
		mtbf = float("inf")
		mttr = 0.0

	if mtbf == float("inf"):
		availability = 100.0
	elif mtbf + mttr > 0:
		availability = (mtbf / (mtbf + mttr)) * 100
	else:
		availability = 100.0

	# Availability should stay in [0, 100] even with noisy inputs.
	availability = max(0.0, min(100.0, availability))

	return KpiSnapshot(
		mtbf=mtbf,
		mttr=mttr,
		availability=availability,
		interventions=total_interventions,
		failures=total_failures,
		operating_hours=total_uptime,
	)


def split_baseline_recent(eq_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
	if eq_df.empty:
		return eq_df.copy(), eq_df.copy()

	latest_date = eq_df["date"].max()
	recent_start = latest_date - pd.Timedelta(days=config.RECENT_WINDOW_DAYS - 1)
	baseline_start = recent_start - pd.Timedelta(days=config.BASELINE_WINDOW_DAYS)

	recent_df = eq_df[eq_df["date"] >= recent_start].copy()
	baseline_df = eq_df[(eq_df["date"] >= baseline_start) & (eq_df["date"] < recent_start)].copy()
	return baseline_df, recent_df


def persist_alert_payload(payload: dict[str, Any]) -> Path:
	output_dir = config.get_alert_output_dir()
	output_dir.mkdir(parents=True, exist_ok=True)

	timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
	output_path = output_dir / f"alert_report_{timestamp}.json"

	with output_path.open("w", encoding="utf-8") as file_obj:
		json.dump(payload, file_obj, ensure_ascii=True, indent=2, default=str)

	latest_path = output_dir / "latest_alert_report.json"
	with latest_path.open("w", encoding="utf-8") as file_obj:
		json.dump(payload, file_obj, ensure_ascii=True, indent=2, default=str)

	return output_path
