# Sistema de Clonación y Migración E-Commerce
## Origen: `dermashop.pe` → Destino: `dermadoc.pe`

Este proyecto implementa la arquitectura modular del pipeline por fases definido en el plan maestro:

- **Fase 1**: Análisis y Scraping (Mapeo de catálogo, extracción de productos, categorías y metadatos).
- **Fase 2**: Extracción y Transformación de Assets (Imágenes, hojas de estilo, scripts y reemplazo de URLs por `dermadoc.pe`).
- **Fase 3**: Automatización con n8n (Webhooks, sincronización e importación masiva).
- **Fase 4**: Despliegue y Configuración de Dominio.
- **Fase 5**: Validación y Pruebas E2E.

### Estructura del Proyecto
```
PROYECTO_DERMATO_MINGO/
│
├── config/
│   └── settings.py          # Configuración global y parámetros de conexión
├── core/
│   └── logger.py            # Logging centralizado
├── subroutines/
│   ├── fase1_scraping/      # Subrutinas de inspección, scraping y extracción
│   │   └── site_analyzer.py
│   ├── fase2_assets/        # Descarga y reescritura de assets/rutas
│   └── fase3_n8n/           # Scripts y payloads de integración n8n
├── data/                    # Archivos generados (JSON, CSV, catálogos)
├── output/                  # Páginas y templates listos para el destino
├── assets/                  # Imágenes, CSS, JS descargados
├── main.py                  # Orquestador del sistema
└── requirements.txt         # Dependencias Python
```

### Ejecución
```bash
# Ejecutar Fase 1 (Análisis y scraping)
python main.py --phase 1
```

