# generate_data.py
import pandas as pd
import numpy as np
from datetime import datetime

np.random.seed(42)
dates = pd.date_range(start="2026-01-01", periods=90, freq="D")
equipments = ["Pompe_01", "Convoyeur_02", "CNC_03", "Compresseur_04"]

data = []
for eq in equipments:
    for d in dates:
        op_hours = np.random.randint(18, 24)
        failures = np.random.poisson(0.08)
        repair_hours = failures * np.random.uniform(2, 12)
        interventions = np.random.randint(0, 4)
        data.append([eq, d.date(), op_hours, failures, repair_hours, interventions])

df = pd.DataFrame(data, columns=["equipment_id", "date", "operating_hours", "failures", "repair_time_hours", "interventions"])
df.to_csv("data/gmao_data.csv", index=False)
print("✅ Sample data successfully created in data/gmao_data.csv !")
