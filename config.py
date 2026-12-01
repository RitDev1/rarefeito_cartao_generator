"""
Configurações globais do projeto.
"""
import os

# --- Modo de operação ---
# Se True, o navegador fica visível (útil para debug/teste)
# Pode ser overridden pela variável de ambiente PDF_GEN_DEBUG
DEBUG_MODE = os.environ.get("PDF_GEN_DEBUG", os.environ.get("FLASK_ENV") != "production")
if isinstance(DEBUG_MODE, str):
    DEBUG_MODE = DEBUG_MODE.lower() in ("true", "1", "yes")

# --- Playwright ---
# Força headless se estiver em produção ou se HEADLESS for true
BROWSER_HEADLESS = os.environ.get("FLASK_ENV") == "production" or os.environ.get("HEADLESS", "true").lower() in ("true", "1", "yes")
BROWSER_SLOW_MO = 500 if DEBUG_MODE else 0  # ms entre ações (debug)
DEFAULT_TIMEOUT = 60000  # 60 segundos (aumentado para produção)
NAVIGATION_TIMEOUT = 60000  # 60 segundos
VIEWPORT = {"width": 1366, "height": 768}

# --- URLs das companhias ---
URLS = {
    "gol": "https://b2c.voegol.com.br/minhas-viagens/encontrar-viagem",
    "latam": "https://www.latamairlines.com/br/pt/minhas-viagens",
    "azul": "https://www.voeazul.com.br/br/pt/home",
}

# --- Diretórios ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
SCREENSHOTS_DIR = os.path.join(BASE_DIR, "screenshots")

# Cria diretórios se não existem
for d in [OUTPUT_DIR, ASSETS_DIR, SCREENSHOTS_DIR]:
    os.makedirs(d, exist_ok=True)

# --- PDF ---
PDF_PAGE_WIDTH = 595.27  # A4 em pontos
PDF_PAGE_HEIGHT = 841.89

# Cores das companhias (RGB 0-1)
AIRLINE_COLORS = {
    "gol": {
        "primary": (0.96, 0.51, 0.0),       # Laranja GOL #F58200
        "secondary": (0.16, 0.24, 0.44),     # Azul escuro #283C71
        "accent": (1.0, 1.0, 1.0),
        "text": (0.13, 0.13, 0.13),
        "name": "GOL",
    },
    "latam": {
        "primary": (0.14, 0.0, 0.42),        # Roxo LATAM #24006B
        "secondary": (0.89, 0.0, 0.31),      # Rosa/Magenta #E3004F
        "accent": (1.0, 1.0, 1.0),
        "text": (0.13, 0.13, 0.13),
        "name": "LATAM",
    },
    "azul": {
        "primary": (0.0, 0.25, 0.53),        # Azul #003F87
        "secondary": (0.0, 0.47, 0.84),      # Azul claro #0078D6
        "accent": (1.0, 1.0, 1.0),
        "text": (0.13, 0.13, 0.13),
        "name": "Azul",
    },
}

# --- Flask ---
FLASK_HOST = "0.0.0.0"
FLASK_PORT = 5000
FLASK_SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "pdf-generator-secret-key-2024")
