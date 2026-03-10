# Explicación técnica — Plataforma CL Circular

Documento para explicar a grandes rasgos la arquitectura, los modelos y cuándo los resultados son buenos o malos.

---

## 1. Arquitectura general

```
[Usuario] → [Frontend React] → HTTP → [API FastAPI] → [Motor de pronóstico] → [Datos subidos]
                ↓                              ↓
           Vite (puerto 5173)           Python: pandas, statsmodels, sklearn
           Recharts (gráficos)           Datos en backend/data/uploads/
```

- **Frontend**: React + Vite. Solo muestra formularios, llama a la API y dibuja gráficos (Recharts). No hace cálculos.
- **Backend**: FastAPI. Recibe archivos (CSV/Excel), los guarda, y cuando pides un pronóstico lee el archivo, agrega por tiempo (p. ej. mensual), y llama al motor.
- **Motor de pronóstico**: módulo Python (`app/forecast/engine.py`) con cuatro piezas: ARIMA/SARIMA, regresión multivariada, Monte Carlo y alertas térmicas.

---

## 2. Modelos: para qué sirve cada uno y cómo funciona

### 2.1 Proyección de demanda logística — ARIMA / SARIMA

**Para qué:** Estimar demanda futura (volumen, viajes, etc.) a partir del historial, con posible estacionalidad (p. ej. agrícola por meses).

**Cómo está hecho:**
- Se toma la serie histórica (ej. volumen mensual).
- Si hay **suficientes datos y estacionalidad clara** (p. ej. 24+ meses con periodo 12): se usa **SARIMAX** (SARIMA) con orden estacional `(1,0,1,12)`.
- Si no: se usa **ARIMA** simple con orden `(1,0,1)`.
- Se obtiene pronóstico a N meses y **intervalo de confianza al 90%** (límite inferior y superior).

**Librería:** `statsmodels` (ARIMA, SARIMAX).

**Cuándo el resultado es bueno:**
- Muchos puntos (idealmente ≥ 24 meses si quieres estacionalidad).
- Serie relativamente estable (sin cambios de régimen bruscos).
- Datos mensuales (o agregados a mes) y sin muchos huecos.

**Cuándo el resultado es malo / “tempo es mala”:**
- **Pocos datos** (p. ej. &lt; 10–12 meses): el modelo no tiene de dónde aprender; se usa un **fallback** que es básicamente “media + ligera tendencia” y no es fiable.
- **Mucha variabilidad o saltos** (covid, cambio de operación): ARIMA asume patrones más suaves; puede dar pronósticos raros.
- **Fechas mal parseadas o muchas faltantes**: la agregación mensual queda mal y el modelo ve una serie errática.
- Si **statsmodels falla** (no converge, error numérico), el sistema devuelve ese fallback simple y opcionalmente un mensaje de error; el “pronóstico” en ese caso es débil.

En resumen: **el modelo es bueno cuando hay historial largo y estable; si el historial es corto o muy ruidoso, el resultado es malo** y conviene no confiar solo en ese número.

---

### 2.2 Riesgo de merma — Monte Carlo

**Para qué:** Dar una **estimación probabilística** del riesgo de merma (p. ej. % de pérdida) y un rango de incertidumbre (intervalo de confianza, percentiles).

**Cómo está hecho:**
- Se toma el historial de **merma_pct** (o columna equivalente).
- Se asume que la merma se puede modelar como **normal**: media y desviación estándar calculadas de los datos.
- Se hacen **N simulaciones** (p. ej. 5 000) de 12 períodos cada una, muestreando de esa normal.
- Se recorta entre 0 y 100% (merma no negativa ni &gt;100%).
- Del resultado se calculan: **mediana (P50)**, **intervalo 90% (P5–P95)** y percentiles (P5, P25, P50, P75, P95).

**Librería:** solo `numpy` (aleatorio normal, percentiles).

**Cuándo el resultado es bueno:**
- Historial de merma con varios puntos (cuantos más, mejor).
- La merma no tiene saltos extremos; la normal es una aproximación razonable.

**Cuándo el resultado es malo:**
- **Muy pocos datos** (p. ej. &lt; 3 puntos): se devuelve riesgo 0 y sin intervalos; no hay información para estimar.
- **Distribución muy asimétrica o con colas pesadas**: asumir normal puede subestimar o sobreestimar el riesgo; el modelo no corrige eso.
- **Datos con muchos outliers**: la media y la desviación se distorsionan; el “riesgo esperado” puede no representar la realidad.

Es decir: **Monte Carlo es simple y útil cuando la merma se comporta “más o menos normal”; si los datos son raros o muy escasos, el resultado es malo o poco fiable.**

---

### 2.3 Alertas por desviaciones térmicas

**Para qué:** Detectar **días (o períodos) donde la temperatura se desvía mucho** de un objetivo (p. ej. cadena de frío 5 °C) y clasificarlas en severidad (media/alta).

**Cómo está hecho:**
- No es un modelo predictivo; es **regla de negocio**.
- Se toma la serie de temperatura (por fecha).
- Para cada punto: desviación = temperatura − temperatura_objetivo.
- Si |desviación| ≥ umbral_alto → alerta **alta**; si ≥ umbral_bajo → **media**; si no, no se alerta.
- Se devuelven como mucho las últimas 30 alertas.

**Librería:** solo pandas/numpy (restas y comparaciones).

**Cuándo el resultado es bueno:**
- Archivo con **fecha** y **temperatura** (p. ej. `temperatura_c`) bien rellenados.
- Umbrales elegidos con criterio (p. ej. 2 °C y 8 °C según normativa o operación).

**Cuándo el resultado es malo:**
- **Columnas mal nombradas** o sin temperatura: no hay alertas o no se usa el archivo correcto.
- **Temperatura en otra unidad** (Fahrenheit, Kelvin) sin convertir: las desviaciones en °C son erróneas.
- **Muchos missing**: se pierden fechas; puede parecer que “no hay alertas” cuando sí las hubo.
- **Umbrales mal puestos** (muy altos/bajos): todo o nada se marca como alerta; la regla es simple y no “aprende”, solo compara.

Resumen: **la lógica es correcta si los datos y unidades son correctos; si los datos o umbrales son malos, el resultado es malo.**

---

### 2.4 Escenarios por corredor (México–Texas–Florida)

**Para qué:** Ver **proyección de demanda por corredor** y un **% de crecimiento** entre el primer y el último mes del horizonte.

**Cómo está hecho:**
- Se filtra el archivo por cada corredor (Mexico, Texas, Florida).
- Por corredor se agrega la variable (p. ej. volumen) a **mensual** y se llama al **mismo ARIMA/SARIMA** que en “Demanda logística”.
- Del pronóstico se toma el primer y último valor para calcular **crecimiento %** y se usa el último intervalo (inferior/superior) como “intervalo” del escenario.

**Mismas bondades y problemas que ARIMA:** si hay pocos datos o serie muy ruidosa por corredor, **el crecimiento y la proyección pueden ser malos**. Si un corredor tiene muy pocos registros, se devuelve 0% y lista vacía.

---

### 2.5 Regresión multivariada (volumen vs temperatura, etc.)

**Para qué:** En el código está implementada una **Ridge** (regresión lineal regularizada) para predecir una variable (p. ej. volumen) a partir de otras (temperatura, retrasos, tipo de cliente, etc.).

**Cómo está hecho:**
- Se toman solo columnas numéricas; una es el target (p. ej. volumen), el resto son features (hasta 8).
- Se rellenan faltantes con la mediana por columna, se estandariza (StandardScaler) y se ajusta **Ridge(alpha=1)**.
- Si hubiera “futuro” de las variables explicativas, se podría predecir volumen a futuro; si no, en la implementación actual se devuelve la media del target para N pasos.

**Librería:** `scikit-learn` (Ridge, StandardScaler).

**Nota:** En la API actual **no hay un endpoint que exponga directamente esta regresión**; está en el motor por si se quiere usar más adelante (p. ej. “volumen explicado por temperatura y retrasos”).

**Cuándo sería buena:** Muchas filas, relaciones más o menos lineales, pocos outliers.  
**Cuándo sería mala:** Pocas observaciones, relaciones no lineales fuertes, multicolinealidad fuerte; sin endpoint, hoy no se usa en el dashboard.

---

## 3. Flujo de datos (a grandes rasgos)

1. **Carga:** El usuario sube CSV/Excel. El backend lo guarda en `data/uploads/`, normaliza nombres de columnas (minúsculas, sin espacios) e infiere la columna de fecha (`fecha`, `date`, etc.).
2. **Resumen:** `GET /api/data/summary?filename=...` lee el archivo con pandas y devuelve: número de filas, columnas, rango de fechas, sectores y corredores detectados (si existen esas columnas).
3. **Pronóstico:**
   - **Demanda:** Se filtra por corredor/sector si se indica, se agrega la serie a **mensual (MS)**, se llama a `forecast_arima` (o fallback) y se devuelven puntos + intervalo.
   - **Merma:** Se filtra por sector/corredor, se toma la columna de merma %, se llama a `monte_carlo_shrinkage_risk` y se devuelven riesgo esperado, IC 90% y percentiles.
   - **Térmicas:** Se toma la columna de temperatura, se compara con objetivo y umbrales y se devuelve la lista de alertas.
   - **Corredores:** Por cada corredor se agrega a mensual, se hace ARIMA y se devuelve crecimiento % y proyección.

Si el **archivo no tiene la columna esperada** (p. ej. `volumen`, `merma_pct`, `temperatura_c`), el endpoint devuelve vacío o error; no se “inventan” columnas.

---

## 4. Resumen: qué modelo para qué y cuándo es malo

| Componente            | Modelo / lógica        | Para qué                          | Cuándo el resultado es malo |
|-----------------------|------------------------|------------------------------------|------------------------------|
| Demanda logística     | ARIMA / SARIMA         | Proyección de volumen/demanda     | Pocos datos, serie muy ruidosa, fechas malas; fallback = tendencia simple |
| Riesgo de merma       | Monte Carlo (normal)   | Riesgo esperado e incertidumbre    | Pocos datos, distribución no normal, muchos outliers |
| Alertas térmicas      | Reglas (umbrales)      | Desviaciones vs temperatura objetivo | Columnas/ unidades mal, umbrales mal elegidos |
| Escenarios corredor  | ARIMA / SARIMA por corredor | Crecimiento y proyección por ruta | Igual que demanda; además, poco dato por corredor |
| Regresión multivariada| Ridge                  | Volumen vs otras variables        | No expuesta en API; si se usara: pocos datos, no linealidad |

---

## 5. Stack técnico (resumen)

- **Backend:** Python 3.10+, FastAPI, pandas, numpy, scikit-learn, statsmodels (ARIMA/SARIMAX).
- **Frontend:** React 18, Vite, Recharts, Lucide icons.
- **Datos:** CSV/Excel; guardados en disco; sin base de datos (por diseño actual).
- **CORS:** Abierto para que el front en localhost pueda llamar a la API.

Si quieres, en el mismo repo se puede añadir una sección “Recomendaciones de uso” (tamaño mínimo de datos, nombres de columnas recomendados, etc.) o un diagrama de flujo en texto/mermaid.
