from __future__ import annotations

from pathlib import Path

import pandas as pd

from src import config
from src.tools import calculate_kpis, generate_alert_report, list_equipments
from src.utils import calculate_kpis_from_df, load_gmao_data


def _write_csv(path: Path, rows: list[dict]) -> None:
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False)


def test_calculate_kpis_zero_failures_returns_100_availability(tmp_path, monkeypatch):
    csv_path = tmp_path / "gmao_data.csv"
    _write_csv(
        csv_path,
        [
            {
                "equipment_id": "Pump_A",
                "date": "2026-01-01",
                "operating_hours": 24,
                "failures": 0,
                "repair_time_hours": 0,
                "interventions": 1,
            },
            {
                "equipment_id": "Pump_A",
                "date": "2026-01-02",
                "operating_hours": 24,
                "failures": 0,
                "repair_time_hours": 0,
                "interventions": 0,
            },
        ],
    )

    monkeypatch.setenv("GMAO_DATA_PATH", str(csv_path))
    result = calculate_kpis.invoke({"equipment": "Pump_A"})

    assert "MTBF: infh" in result
    assert "Disponibilite: 100.0%" in result


def test_list_equipments_returns_sorted_values(tmp_path, monkeypatch):
    csv_path = tmp_path / "gmao_data.csv"
    _write_csv(
        csv_path,
        [
            {
                "equipment_id": "Zeta",
                "date": "2026-01-01",
                "operating_hours": 20,
                "failures": 1,
                "repair_time_hours": 2,
                "interventions": 1,
            },
            {
                "equipment_id": "Alpha",
                "date": "2026-01-01",
                "operating_hours": 22,
                "failures": 0,
                "repair_time_hours": 0,
                "interventions": 0,
            },
        ],
    )

    monkeypatch.setenv("GMAO_DATA_PATH", str(csv_path))
    result = list_equipments.invoke({})

    assert result == "['Alpha', 'Zeta']"


def test_generate_alert_report_detects_mtbf_and_availability_drift(tmp_path, monkeypatch):
    csv_path = tmp_path / "gmao_data.csv"
    alerts_dir = tmp_path / "alerts"

    rows = []
    start = pd.Timestamp("2026-01-01")

    for i in range(0, 30):
        day = (start + pd.Timedelta(days=i)).strftime("%Y-%m-%d")
        rows.append(
            {
                "equipment_id": "Pump_01",
                "date": day,
                "operating_hours": 24,
                "failures": 0,
                "repair_time_hours": 0,
                "interventions": 1,
            }
        )

    for i in range(30, 37):
        day = (start + pd.Timedelta(days=i)).strftime("%Y-%m-%d")
        rows.append(
            {
                "equipment_id": "Pump_01",
                "date": day,
                "operating_hours": 24,
                "failures": 2,
                "repair_time_hours": 20,
                "interventions": 4,
            }
        )

    _write_csv(csv_path, rows)
    monkeypatch.setenv("GMAO_DATA_PATH", str(csv_path))
    monkeypatch.setenv("GMAO_ALERTS_DIR", str(alerts_dir))

    report = generate_alert_report.invoke({})

    assert "Alertes detectees" in report
    assert "[CRITIQUE]" in report or "[WARNING]" in report
    assert "Pump_01" in report
    assert (alerts_dir / "latest_alert_report.json").exists()


def test_invalid_schema_raises_meaningful_error(tmp_path, monkeypatch):
    csv_path = tmp_path / "invalid.csv"
    pd.DataFrame(
        [
            {
                "equipment_id": "Pump_A",
                "date": "2026-01-01",
                "operating_hours": 24,
            }
        ]
    ).to_csv(csv_path, index=False)

    monkeypatch.setenv("GMAO_DATA_PATH", str(csv_path))

    try:
        load_gmao_data()
        assert False, "Expected ValueError to be raised"
    except ValueError as exc:
        assert "Colonnes obligatoires manquantes" in str(exc)


def test_calculate_kpis_from_df_handles_regular_case():
    df = pd.DataFrame(
        [
            {
                "equipment_id": "EQ_1",
                "date": "2026-01-01",
                "operating_hours": 20,
                "failures": 1,
                "repair_time_hours": 5,
                "interventions": 1,
            },
            {
                "equipment_id": "EQ_1",
                "date": "2026-01-02",
                "operating_hours": 20,
                "failures": 1,
                "repair_time_hours": 3,
                "interventions": 2,
            },
        ]
    )
    df["date"] = pd.to_datetime(df["date"])

    kpis = calculate_kpis_from_df(df)

    assert round(kpis.mtbf, 2) == 20.0
    assert round(kpis.mttr, 2) == 4.0
    assert round(kpis.availability, 1) == 83.3
    assert kpis.interventions == 3
