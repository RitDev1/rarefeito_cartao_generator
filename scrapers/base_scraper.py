"""
Classe base para todos os scrapers de companhias aéreas.
Fornece lógica comum de inicialização do Playwright, navegação e cleanup.
"""
import os
import asyncio
from abc import ABC, abstractmethod
from datetime import datetime

from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from playwright_stealth import Stealth

import config
from models.flight_data import BookingInfo


class BaseScraper(ABC):
    """Classe base abstrata para scrapers de companhias aéreas."""

    def __init__(self):
        self.playwright = None
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None
        self.page: Page | None = None
        self.airline: str = ""
        self.url: str = ""

    async def initialize(self):
        """Inicializa o Playwright e abre o navegador."""
        self.playwright = await async_playwright().start()

        launch_args = {
            "headless": config.BROWSER_HEADLESS,
            "slow_mo": config.BROWSER_SLOW_MO,
            "args": [
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-infobars",
                "--disable-background-timer-throttling",
                "--disable-popup-blocking",
                "--disable-extensions",
                "--window-size=1366,768",
            ],
        }

        import os
        
        edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
        chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        
        if os.path.exists(edge_path):
            launch_args["executable_path"] = edge_path
            launch_args["channel"] = "msedge"
        elif os.path.exists(chrome_path):
            launch_args["executable_path"] = chrome_path
            launch_args["channel"] = "chrome"

        # Tenta Chrome real primeiro (menos detecção), fallback para Chromium
        try:
            self.browser = await self.playwright.chromium.launch(**launch_args)
            print(f"[{self.airline}] Navegador iniciado com executável real")
        except Exception as e:
            print(f"[{self.airline}] Falha ao usar executável real: {e}")
            if "executable_path" in launch_args:
                del launch_args["executable_path"]
            if "channel" in launch_args:
                del launch_args["channel"]
            self.browser = await self.playwright.chromium.launch(**launch_args)
            print(f"[{self.airline}] Usando Chromium embutido (fallback)")

        self.context = await self.browser.new_context(
            viewport=config.VIEWPORT,
            locale="pt-BR",
            timezone_id="America/Sao_Paulo",
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/151.0.0.0 Safari/537.36"
            ),
            java_script_enabled=True,
            bypass_csp=True,
            extra_http_headers={
                "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                "Sec-Ch-Ua": '"Google Chrome";v="151", "Chromium";v="151", "Not?A_Brand";v="99"',
                "Sec-Ch-Ua-Mobile": "?0",
                "Sec-Ch-Ua-Platform": '"Windows"',
            },
        )
        
        # Aplica stealth para evitar detecção
        stealth = Stealth()
        await stealth.apply_stealth_async(self.context)

        self.page = await self.context.new_page()

        # Define timeouts padrão
        self.page.set_default_timeout(config.DEFAULT_TIMEOUT)
        self.page.set_default_navigation_timeout(config.NAVIGATION_TIMEOUT)

    async def close(self):
        """Fecha o navegador e libera recursos."""
        try:
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if self.playwright:
                await self.playwright.stop()
        except Exception:
            pass

    async def navigate(self, url: str | None = None):
        """Navega para a URL especificada ou para a URL padrão."""
        target = url or self.url
        print(f"[{self.airline}] Navegando para: {target}")
        await self.page.goto(target, wait_until="domcontentloaded")
        await self.page.wait_for_load_state("domcontentloaded")

    async def take_screenshot(self, name: str = "screenshot") -> str:
        """Tira um screenshot da página atual (útil para debug)."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.airline}_{name}_{timestamp}.png"
        filepath = os.path.join(config.SCREENSHOTS_DIR, filename)
        await self.page.screenshot(path=filepath, full_page=True)
        print(f"[{self.airline}] Screenshot salvo: {filepath}")
        return filepath

    async def dismiss_cookies(self):
        """Tenta fechar banners de cookies comuns."""
        cookie_selectors = [
            'button:has-text("Aceitar todos os cookies")',
            'button:has-text("Aceitar todos")',
            'button:has-text("Aceitar")',
            'button:has-text("Accept")',
            'button:has-text("OK")',
            'button:has-text("Concordo")',
            '#onetrust-accept-btn-handler',
            '[data-testid="cookie-accept"]',
            '.cookie-banner button',
        ]

        for selector in cookie_selectors:
            try:
                btn = self.page.locator(selector).first
                if await btn.is_visible(timeout=2000):
                    await btn.click()
                    print(f"[{self.airline}] Cookie banner fechado com: {selector}")
                    await self.page.wait_for_timeout(1000)
                    return
            except Exception:
                continue

    async def safe_fill(self, selector: str, value: str, clear_first: bool = True):
        """Preenche um campo de forma segura, aguardando visibilidade."""
        element = self.page.locator(selector)
        await element.wait_for(state="visible", timeout=config.DEFAULT_TIMEOUT)

        if clear_first:
            await element.click()
            await element.fill("")

        await element.fill(value)
        await self.page.wait_for_timeout(300)

    async def safe_click(self, selector: str):
        """Clica em um elemento de forma segura."""
        element = self.page.locator(selector)
        await element.wait_for(state="visible", timeout=config.DEFAULT_TIMEOUT)
        await element.click()
        await self.page.wait_for_timeout(500)

    async def wait_for_any(self, selectors: list[str], timeout: int = 30000) -> str | None:
        """Aguarda qualquer um dos seletores aparecer. Retorna o que apareceu primeiro."""
        for _ in range(timeout // 500):
            for selector in selectors:
                try:
                    if await self.page.locator(selector).first.is_visible(timeout=100):
                        return selector
                except Exception:
                    continue
            await self.page.wait_for_timeout(500)
        return None

    async def get_text(self, selector: str, default: str = "") -> str:
        """Extrai texto de um elemento, retorna default se não encontrar."""
        try:
            element = self.page.locator(selector).first
            if await element.is_visible(timeout=3000):
                text = await element.inner_text()
                return text.strip()
        except Exception:
            pass
        return default

    async def get_all_texts(self, selector: str) -> list[str]:
        """Extrai texto de todos os elementos que correspondem ao seletor."""
        try:
            elements = self.page.locator(selector)
            count = await elements.count()
            texts = []
            for i in range(count):
                text = await elements.nth(i).inner_text()
                texts.append(text.strip())
            return texts
        except Exception:
            return []

    @abstractmethod
    async def search_booking(self, booking_code: str, last_name: str, origin: str = "") -> None:
        """Busca uma reserva no site da companhia. Deve ser implementado por cada scraper."""
        pass

    @abstractmethod
    async def extract_data(self, booking_code: str, last_name: str = "") -> BookingInfo:
        """Extrai os dados da reserva da página. Deve ser implementado por cada scraper."""
        pass

    async def run(self, booking_code: str, last_name: str, origin: str = "") -> BookingInfo:
        """
        Fluxo completo: inicializa, busca, extrai e fecha.
        Retorna BookingInfo com os dados extraídos.
        """
        try:
            await self.initialize()
            await self.navigate()
            await self.page.wait_for_timeout(2000)
            await self.dismiss_cookies()
            await self.search_booking(booking_code, last_name, origin)
            booking_info = await self.extract_data(booking_code, last_name)

            if config.DEBUG_MODE:
                booking_info.screenshot_path = await self.take_screenshot("result")
                try:
                    html_content = await self.page.content()
                    html_path = os.path.join(config.SCREENSHOTS_DIR, f"{self.airline}_debug_{booking_code}.html")
                    with open(html_path, "w", encoding="utf-8") as f:
                        f.write(html_content)
                except Exception as ex:
                    print(f"[{self.airline}] Erro ao salvar HTML: {ex}")

            return booking_info
        except Exception as e:
            # Tira screenshot do erro para debug
            try:
                await self.take_screenshot("error")
                if config.DEBUG_MODE:
                    html_content = await self.page.content()
                    html_path = os.path.join(config.SCREENSHOTS_DIR, f"{self.airline}_error_{booking_code}.html")
                    with open(html_path, "w", encoding="utf-8") as f:
                        f.write(html_content)
            except Exception:
                pass
            raise RuntimeError(f"Erro ao buscar reserva no site da {self.airline}: {str(e)}") from e
        finally:
            await self.close()
