#!/bin/bash
cd "$(dirname "$0")"
echo "Iniciando visualización en http://localhost:8501"
echo "Cierra esta ventana para detener el servidor."
.venv/bin/streamlit run series_base_buena/app_visualizar.py --server.port 8501
read -p "Presiona Enter para cerrar..."
