"""
Punto de entrada principal (Orquestador Base) del sistema de clonación.
Permite ejecutar fases y subrutinas del pipeline.
"""

import argparse
import sys
from config.settings import Config, init_directories
from core.logger import setup_logger

logger = setup_logger("Orchestrator")

def run_phase_1():
    """Ejecuta la Fase 1: Análisis y descubrimiento de URLs/estructura y catálogo."""
    logger.info("=== Iniciando Fase 1: Análisis y Scraping Inicial ===")
    from subroutines.fase1_scraping.site_analyzer import analyze_target_site
    from subroutines.fase1_scraping.shopify_scraper import scrape_shopify_products
    
    analyze_target_site(Config.SOURCE_URL)
    scrape_shopify_products(Config.SOURCE_URL)

def run_phase_2(max_assets_test: int = 50):
    """Ejecuta la Fase 2: Descarga de assets y reescritura de contenidos para dermadoc.pe."""
    logger.info("=== Iniciando Fase 2: Extracción y Transformación de Assets ===")
    from subroutines.fase2_assets.asset_downloader import download_catalog_assets
    from subroutines.fase2_assets.url_transformer import ContentTransformer

    logger.info("Paso 2.1: Descargando imágenes y assets multimedia...")
    download_catalog_assets(max_products=max_assets_test)

    logger.info("Paso 2.2: Reescribiendo URLs, menciones y rutas para dermadoc.pe...")
    transformer = ContentTransformer()
    transformer.transform_catalog()
    logger.info("Fase 2 completada exitosamente.")

def run_phase_3(batch_size: int = 50):
    """Ejecuta la Fase 3: Integración y automatización con n8n."""
    logger.info("=== Iniciando Fase 3: Automatización con n8n ===")
    from subroutines.fase3_n8n.n8n_dispatcher import trigger_n8n_sync
    trigger_n8n_sync(batch_size=batch_size)

def run_phase_4():
    """Ejecuta la Fase 4: Preparación de despliegue, SEO técnico y verificación de dominio."""
    logger.info("=== Iniciando Fase 4: Despliegue y Configuración de Dominio ===")
    from subroutines.fase4_deploy.domain_checker import run_domain_checks
    from subroutines.fase4_deploy.seo_generator import generate_seo_files

    generate_seo_files(Config.TARGET_DOMAIN)
    run_domain_checks(Config.TARGET_DOMAIN)
    logger.info("Fase 4 completada. Archivos listos en output/ y templates/.")

def run_phase_5():
    """Ejecuta la Fase 5: Validación de integridad y testing del sistema."""
    logger.info("=== Iniciando Fase 5: Validación y Testing ===")
    from subroutines.fase5_testing.validator import run_validation_suite
    run_validation_suite()

def main():
    init_directories()
    parser = argparse.ArgumentParser(
        description="Sistema de Clonación y Migración: dermashop.pe -> dermadoc.pe"
    )
    parser.add_argument(
        "--phase", 
        choices=["1", "2", "3", "4", "5", "all"], 
        default="1", 
        help="Fase del pipeline a ejecutar (1: Scraping, 2: Assets, 3: n8n, 4: Deploy, 5: Testing)"
    )
    args = parser.parse_args()

    logger.info(f"Iniciando sistema. Origen: {Config.SOURCE_URL} -> Destino: {Config.TARGET_DOMAIN}")

    if args.phase in ["1", "all"]:
        run_phase_1()
    if args.phase in ["2", "all"]:
        run_phase_2()
    if args.phase in ["3", "all"]:
        run_phase_3()
    if args.phase in ["4", "all"]:
        run_phase_4()
    if args.phase in ["5", "all"]:
        run_phase_5()

if __name__ == "__main__":
    main()
