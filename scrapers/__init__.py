from .gol_scraper import GolScraper
from .latam_scraper import LatamScraper
from .azul_scraper import AzulScraper


def get_scraper(airline: str):
    """Retorna o scraper correto para a companhia aérea."""
    scrapers = {
        "gol": GolScraper,
        "latam": LatamScraper,
        "azul": AzulScraper,
    }
    scraper_class = scrapers.get(airline.lower())
    if not scraper_class:
        raise ValueError(f"Companhia aérea '{airline}' não suportada. Use: {', '.join(scrapers.keys())}")
    return scraper_class()
