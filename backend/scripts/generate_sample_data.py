"""
Genera datos de ejemplo para probar la plataforma: volúmenes, temperaturas, mermas, rutas.
"""
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta

OUT = Path(__file__).resolve().parent.parent / "data" / "uploads"
OUT.mkdir(parents=True, exist_ok=True)

def main():
    rng = pd.date_range("2022-01-01", "2024-12-31", freq="D")
    n = len(rng)

    # Volúmenes por corredor y sector (estacionalidad agrícola)
    sectors = ["frutas", "verduras", "flores"]
    corridors = ["Mexico", "Texas", "Florida"]
    rows = []
    for i, d in enumerate(rng):
        for corr in corridors:
            for sec in sectors:
                # Estacionalidad: más volumen en ciertos meses
                month = d.month
                base = 100 + (month % 6) * 20 + (hash(corr) % 50)
                noise = (i % 7) * 2
                rows.append({
                    "fecha": d,
                    "volumen": max(10, base + noise + (hash(sec) % 30)),
                    "corredor": corr,
                    "sector": sec,
                    "ruta": f"{corr}-{sec[:2]}-{month}",
                })
    df_vol = pd.DataFrame(rows)
    df_vol.to_csv(OUT / "volumenes_corredores.csv", index=False)
    print(f"Guardado volumenes_corredores.csv: {len(df_vol)} filas")

    # Temperaturas (con algunas desviaciones para alertas)
    rows_t = []
    for i, d in enumerate(rng[:500]):  # 500 días
        temp = 4.0 + (i % 30) * 0.3  # oscila
        if i % 50 == 10:
            temp += 10  # pico térmico
        if i % 40 == 5:
            temp -= 5  # desviación baja
        rows_t.append({"fecha": d, "temperatura_c": round(temp, 1), "ruta": f"R-{i % 5}"})
    pd.DataFrame(rows_t).to_csv(OUT / "temperaturas_rutas.csv", index=False)
    print("Guardado temperaturas_rutas.csv")

    # Mermas por sector/corredor (para Monte Carlo)
    rows_m = []
    for d in pd.date_range("2022-01-01", "2024-12-31", freq="MS"):
        for corr in corridors:
            for sec in sectors:
                # 2-8% merma típica
                merma = 3.0 + (hash(str(d) + corr + sec) % 50) / 10
                rows_m.append({
                    "fecha": d,
                    "merma_pct": round(merma, 2),
                    "sector": sec,
                    "corredor": corr,
                    "volumen": 1000 + hash(sec) % 500,
                })
    pd.DataFrame(rows_m).to_csv(OUT / "mermas_sector_corredor.csv", index=False)
    print("Guardado mermas_sector_corredor.csv")

    print("Datos de ejemplo listos en", OUT)

if __name__ == "__main__":
    main()
