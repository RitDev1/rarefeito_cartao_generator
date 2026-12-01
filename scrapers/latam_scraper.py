"""
Scraper para o site da LATAM Airlines.
URL: https://www.latamairlines.com/br/pt/minhas-viagens

Formulário requer:
- Número de compra ou código de reserva
- Sobrenome do passageiro

NOTA: A LATAM usa Akamai Bot Manager. Estratégia:
1. Navega primeiro para a home da LATAM para acumular cookies
2. Depois redireciona para a página de "minhas viagens"
3. Usa typing lento (human-like) para preencher campos
"""
import re
import random

import config
from models.flight_data import BookingInfo, FlightLeg, Passenger, BaggageInfo
from scrapers.base_scraper import BaseScraper


class LatamScraper(BaseScraper):

    def __init__(self):
        super().__init__()
        self.airline = "LATAM"
        self.url = config.URLS["latam"]
        self.api_data = []
        self._current_code = ""

    async def _handle_response(self, response):
        if "json" in response.headers.get("content-type", "").lower():
            try:
                text = await response.text()
                if self._current_code and self._current_code.upper() in text.upper():
                    import json
                    self.api_data.append(json.loads(text))
            except:
                pass

    async def _human_type(self, selector: str, text: str):
        """Digita texto de forma humana, caractere por caractere com delay aleatório."""
        element = self.page.locator(selector).first
        await element.click()
        await self.page.wait_for_timeout(300)

        for char in text:
            await element.press(char if len(char) == 1 else char)
            await self.page.wait_for_timeout(random.randint(50, 150))

        await self.page.wait_for_timeout(300)

    async def navigate(self, url: str | None = None):
        """
        Override da navegação para a LATAM.
        Primeiro acessa a home para acumular cookies do Akamai,
        depois navega para a página de minhas viagens.
        """
        self.page.on("response", self._handle_response)
        # Etapa 1: Acessa a home da LATAM para pegar cookies
        home_url = "https://www.latamairlines.com/br/pt"
        print(f"[LATAM] Navegando para home primeiro: {home_url}")
        try:
            await self.page.goto(home_url, wait_until="domcontentloaded", timeout=45000)
            await self.page.wait_for_timeout(5000)  # Aguarda scripts carregarem
            print("[LATAM] Home carregada, cookies acumulados")
        except Exception as e:
            print(f"[LATAM] Aviso ao carregar home: {e}")

        if config.DEBUG_MODE:
            await self.take_screenshot("home_loaded")

        # Etapa 2: Agora navega para minhas viagens
        target = url or self.url
        print(f"[LATAM] Navegando para: {target}")
        try:
            await self.page.goto(target, wait_until="domcontentloaded", timeout=45000)
            await self.page.wait_for_timeout(5000)
        except Exception as e:
            print(f"[LATAM] Aviso ao navegar: {e}")

        # Verifica se foi bloqueado
        page_text = await self.page.inner_text("body")
        if "security reasons" in page_text.lower() or "motivos de seguridad" in page_text.lower():
            print("[LATAM] ALERTA: Bloqueado pelo anti-bot! Tentando approach alternativo...")
            # Tenta via link direto no menu da home
            await self.page.goto(home_url, wait_until="domcontentloaded", timeout=45000)
            await self.page.wait_for_timeout(5000)

            # Tenta encontrar link "Minhas Viagens" no menu
            viagens_selectors = [
                'a:has-text("Minhas viagens")',
                'a:has-text("Minhas Viagens")',
                'a:has-text("Minha viagem")',
                'a[href*="minhas-viagens"]',
                'a[href*="my-trips"]',
            ]
            for sel in viagens_selectors:
                try:
                    link = self.page.locator(sel).first
                    if await link.is_visible(timeout=3000):
                        await link.click()
                        print(f"[LATAM] Navegou via link do menu: {sel}")
                        await self.page.wait_for_timeout(5000)
                        break
                except Exception:
                    continue

    async def search_booking(self, booking_code: str, last_name: str, origin: str = "") -> None:
        """Preenche o formulário de busca da LATAM e submete."""
        print(f"[LATAM] Buscando reserva: {booking_code}")
        self._current_code = booking_code

        if config.DEBUG_MODE:
            await self.take_screenshot("before_search")

        # Verificar se a página tem o formulário
        page_text = await self.page.inner_text("body")
        if "security reasons" in page_text.lower() or "motivos de seguridad" in page_text.lower():
            raise RuntimeError(
                "A LATAM bloqueou o acesso (anti-bot). Tente novamente em alguns minutos, "
                "ou use o modo 'Inserir Manual' na interface web."
            )

        await self.page.wait_for_timeout(2000)

        # --- Preencher código de reserva ---
        code_selectors = [
            'input[id*="booking"]',
            'input[id*="reservation"]',
            'input[id*="pnr"]',
            'input[name*="booking"]',
            'input[name*="reservation"]',
            'input[placeholder*="compra"]',
            'input[placeholder*="reserva"]',
            'input[placeholder*="código"]',
            'input[aria-label*="reserva"]',
            'input[aria-label*="compra"]',
            'input[data-testid*="booking"]',
            'input[data-testid*="reservation"]',
            '#bookingCode',
            '#reservationCode',
        ]

        code_filled = False
        for sel in code_selectors:
            try:
                el = self.page.locator(sel).first
                if await el.is_visible(timeout=2000):
                    await self._human_type(sel, booking_code)
                    code_filled = True
                    print(f"[LATAM] Código preenchido via: {sel}")
                    break
            except Exception:
                continue

        if not code_filled:
            # Fallback: tenta todos os inputs de texto visíveis
            try:
                inputs = self.page.locator("input[type='text'], input:not([type]), input[type='search']")
                count = await inputs.count()
                print(f"[LATAM] Tentando fallback - {count} inputs encontrados")
                for i in range(count):
                    inp = inputs.nth(i)
                    if await inp.is_visible(timeout=500):
                        await inp.click()
                        await inp.fill(booking_code)
                        code_filled = True
                        print(f"[LATAM] Código preenchido no input #{i}")
                        break
            except Exception:
                pass

        if not code_filled:
            if config.DEBUG_MODE:
                await self.take_screenshot("no_code_field")
            raise RuntimeError("Não foi possível encontrar o campo de código da reserva")

        await self.page.wait_for_timeout(800)

        # --- Preencher sobrenome ---
        surname_selectors = [
            'input[id*="lastName"]',
            'input[id*="surname"]',
            'input[name*="lastName"]',
            'input[name*="surname"]',
            'input[placeholder*="Sobrenome"]',
            'input[placeholder*="sobrenome"]',
            'input[aria-label*="Sobrenome"]',
            'input[aria-label*="sobrenome"]',
            'input[data-testid*="lastName"]',
            'input[data-testid*="surname"]',
            '#lastName',
        ]

        surname_filled = False
        for sel in surname_selectors:
            try:
                el = self.page.locator(sel).first
                if await el.is_visible(timeout=2000):
                    await self._human_type(sel, last_name)
                    surname_filled = True
                    print(f"[LATAM] Sobrenome preenchido via: {sel}")
                    break
            except Exception:
                continue

        if not surname_filled:
            try:
                inputs = self.page.locator("input[type='text'], input:not([type]), input[type='search']")
                count = await inputs.count()
                for i in range(count):
                    inp = inputs.nth(i)
                    if await inp.is_visible(timeout=500):
                        current_val = await inp.input_value()
                        if current_val == booking_code:
                            continue  # Pula o campo que já tem o código
                        await inp.click()
                        await inp.fill(last_name)
                        surname_filled = True
                        print(f"[LATAM] Sobrenome preenchido no input #{i}")
                        break
            except Exception:
                pass

        if not surname_filled:
            raise RuntimeError("Não foi possível encontrar o campo de sobrenome")

        await self.page.wait_for_timeout(800)

        if config.DEBUG_MODE:
            await self.take_screenshot("form_filled")

        # --- Clicar em Procurar ---
        submit_selectors = [
            'button:has-text("Procurar")',
            'button:has-text("Buscar")',
            'button:has-text("Pesquisar")',
            'button:has-text("Encontrar")',
            'button:has-text("Search")',
            'button[type="submit"]',
            'input[type="submit"]',
            'button[data-testid*="submit"]',
            'button[data-testid*="search"]',
        ]

        submitted = False
        for sel in submit_selectors:
            try:
                btn = self.page.locator(sel).first
                if await btn.is_visible(timeout=2000):
                    await btn.click()
                    submitted = True
                    print(f"[LATAM] Botão clicado: {sel}")
                    break
            except Exception:
                continue

        if not submitted:
            # Tenta Enter no último campo preenchido
            await self.page.keyboard.press("Enter")
            print("[LATAM] Submetido via Enter")

        # Aguarda resultado ou tela de email
        print("[LATAM] Aguardando carregamento da página de resultados ou tela de administrador...")
        
        # Tenta interceptar a tela de email (Atribua um administrador)
        try:
            email_header = self.page.locator('text="Atribua um administrador"').first
            if await email_header.is_visible(timeout=8000):
                print("[LATAM] Tela de administrador detectada pelo texto. Preenchendo email...")
                email_input = self.page.locator('input[type="email"], input[name*="mail"], input[id*="email"]').first
                if await email_input.is_visible():
                    await email_input.fill("r.tavares.s.filho@gmail.com")
                    await self.page.wait_for_timeout(500)
                    btn = self.page.locator('button:has-text("Continuar")').first
                    if await btn.is_visible():
                        await btn.click()
                        print("[LATAM] Email preenchido e formulário continuado.")
        except Exception as e:
            print(f"[LATAM] Erro ao tentar bypass do email: {e}")
            pass

        try:
            # Espera um elemento que indique que a página de resultados carregou
            await self.page.wait_for_selector('text="Itinerário"', timeout=15000)
            print("[LATAM] Página de resultados carregada!")
        except Exception:
            try:
                # Fallback para outro texto possível
                await self.page.wait_for_selector('text="Sua viagem"', timeout=10000)
            except:
                print("[LATAM] Timeout esperando Itinerário. Prosseguindo...")
                try:
                    html = await self.page.content()
                    with open("latam_error_dump.html", "w", encoding="utf-8") as f:
                        f.write(html)
                    print("[LATAM] HTML salvo em latam_error_dump.html para debug.")
                except:
                    pass
        
        # Dar mais um tempinho para renderizar o DOM completo
        await self.page.wait_for_timeout(3000)



    async def extract_data(self, booking_code: str, last_name: str = "") -> BookingInfo:
        """Extrai dados da reserva da página de resultados da LATAM."""
        print("[LATAM] Extraindo dados da reserva...")
        
        self._current_code = booking_code

        if config.DEBUG_MODE:
            await self.take_screenshot("before_extract")

        booking = BookingInfo(locator=booking_code, airline="latam")
        html_content = await self.page.content()
        booking.raw_html = html_content

        page_text = await self.page.inner_text("body")

        # --- Extrair trechos ---
        await self._extract_flight_legs(booking, page_text)

        # --- Extrair passageiros ---
        await self._extract_passengers(booking, page_text, last_name)

        # Obter HTML e URL atualizados após todas as interações e expansões
        if hasattr(self, 'page') and self.page:
            try:
                html_content = await self.page.content()
                page_text = await self.page.inner_text("body")
            except Exception:
                pass

        # Atualizar locator interno / número de compra da LATAM dinamicamente
        # 1. Da URL atual da página
        if hasattr(self, 'page') and self.page:
            url_match = re.search(r'orderId=([A-Za-z0-9]+)', self.page.url, re.IGNORECASE)
            if url_match:
                val = url_match.group(1).upper()
                if val.startswith('LA') and val != 'LA1234567ABCD':
                    booking.internal_locator = val

        # 2. Dos dados embutidos do Next.js (__NEXT_DATA__)
        if not booking.internal_locator:
            nd_match = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html_content, re.DOTALL)
            if nd_match:
                try:
                    import json
                    nd_data = json.loads(nd_match.group(1))
                    query = nd_data.get('query', {})
                    order_id = query.get('orderId')
                    if order_id and order_id.upper().startswith('LA') and order_id.upper() != 'LA1234567ABCD':
                        booking.internal_locator = order_id.upper()
                except Exception:
                    pass

        # 3. Do texto do cabeçalho / banner: "Número de compra: LA..."
        if not booking.internal_locator:
            compra_matches = re.findall(r'(?:número\s+de\s+compra|numero\s+de\s+compra|order\s+id)[\s\:\<\>\"\'\/A-Za-z0-9_-]{0,50}(LA[A-Z0-9]{11})', html_content, re.IGNORECASE)
            valid_compra = [x.upper() for x in compra_matches if x.upper() != 'LA1234567ABCD']
            if valid_compra:
                booking.internal_locator = valid_compra[0]

        # 4. Da API JSON interceptada
        if not booking.internal_locator and hasattr(self, 'api_data') and self.api_data:
            for item in self.api_data:
                if isinstance(item, dict):
                    order_id = item.get('data', {}).get('order', {}).get('id')
                    if order_id and order_id.upper().startswith('LA') and order_id.upper() != 'LA1234567ABCD':
                        booking.internal_locator = order_id.upper()
                        break
                    order_id2 = item.get('orderId') or item.get('data', {}).get('orderId')
                    if order_id2 and str(order_id2).upper().startswith('LA') and str(order_id2).upper() != 'LA1234567ABCD':
                        booking.internal_locator = str(order_id2).upper()
                        break

        # 5. Padrão estrito no HTML e no texto (LA + 7 dígitos + 4 caracteres)
        if not booking.internal_locator:
            locs = [x.upper() for x in re.findall(r'\b(LA\d{7}[A-Z0-9]{4})\b', html_content) if x.upper() != 'LA1234567ABCD']
            if not locs:
                locs = [x.upper() for x in re.findall(r'\b(LA[A-Z0-9]{11})\b', page_text) if x.upper() != 'LA1234567ABCD']
            if locs:
                booking.internal_locator = locs[0]

        if booking.internal_locator:
            print(f"[LATAM] Localizador interno / Número de compra extraído dinamicamente: {booking.internal_locator}")

        print(f"[LATAM] Dados extraídos: {len(booking.legs)} trechos, {len(booking.passengers)} passageiros")
        
        if len(booking.legs) == 0:
            raise RuntimeError(f"Reserva {booking_code} não encontrada na LATAM. Verifique se o localizador e o sobrenome estão corretos.")
            
        return booking

    async def _extract_flight_legs(self, booking: BookingInfo, page_text: str):
        """Extrai trechos de voo da LATAM."""
        # 1. Tentar extrair da API interceptada primeiro (mais confiável e completa)
        if self.api_data:
            try:
                if self._extract_flight_legs_from_api(booking):
                    print(f"[LATAM] {len(booking.legs)} trechos extraídos com sucesso via API interceptada")
                    return
            except Exception as e:
                print(f"[LATAM] Aviso ao tentar extrair voos da API: {e}")

        # 2. Expandir todos os detalhes e sanfonas de voos na página (garantir que trechos de volta apareçam)
        try:
            btns = self.page.locator('button, a')
            count = await btns.count()
            for i in range(count):
                btn = btns.nth(i)
                if await btn.is_visible():
                    txt = await btn.inner_text()
                    txt_lower = txt.lower() if txt else ""
                    if any(skip in txt_lower for skip in ['voltar', 'menu', 'login', 'upgrade', 'remarca', 'reembolso', 'cancelar']):
                        continue

                    is_detail = any(w in txt_lower for w in ['detalhe', 'mostrar', 'expandir', 'ver mais', 'trecho', 'parada'])
                    is_trip_header = (' a ' in txt_lower or ' para ' in txt_lower) and any(m in txt_lower for m in [
                        'janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho',
                        'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro',
                        '2025', '2026', '2027', '2028'
                    ])
                    is_collapsed = await btn.get_attribute("aria-expanded") == "false"

                    if is_collapsed or is_detail or is_trip_header:
                        try:
                            await btn.click()
                            await self.page.wait_for_timeout(300)
                        except Exception:
                            pass
        except Exception:
            pass

        # 3. Atualiza o texto da página após expandir e parseia via parser inteligente
        page_text = await self.page.inner_text("body")
        self._parse_full_text(page_text, booking)
        print(f"[LATAM] {len(booking.legs)} trechos extraídos via DOM")

    def _extract_flight_legs_from_api(self, booking: BookingInfo) -> bool:
        """Extrai trechos a partir dos payloads JSON da API interceptada."""
        month_names = {
            1: "janeiro", 2: "fevereiro", 3: "março", 4: "abril", 5: "maio", 6: "junho",
            7: "julho", 8: "agosto", 9: "setembro", 10: "outubro", 11: "novembro", 12: "dezembro"
        }
        legs = []
        for payload in self.api_data:
            if not isinstance(payload, dict):
                continue
            order = payload.get("data", {}).get("order", {}) if "data" in payload else payload.get("order", {})
            if not order:
                continue

            travel = order.get("travel", {})
            items = travel.get("items", [])

            for item_idx, item in enumerate(items):
                if item.get("type") != "FLIGHT_ITINERARY":
                    continue
                direction = "IDA" if item_idx == 0 else "VOLTA"

                segments = item.get("segments", [])
                for seg in segments:
                    flight = seg.get("flight", {})
                    fnum_raw = flight.get("flightNumber", "")
                    airline_code = flight.get("airlineCode", "LA")
                    flight_num = f"{airline_code}{fnum_raw}" if fnum_raw else ""

                    orig_airport = flight.get("originAirport", {})
                    dest_airport = flight.get("destinationAirport", {})
                    orig_code = orig_airport.get("iata", "")
                    orig_city = orig_airport.get("city", "")
                    dest_code = dest_airport.get("iata", "")
                    dest_city = dest_airport.get("city", "")

                    dep_dt = flight.get("departureDate", "")
                    arr_dt = flight.get("arrivalDate", "")
                    dep_time = flight.get("departureTime", "")
                    arr_time = flight.get("arrivalTime", "")

                    dep_date_str = ""
                    if dep_dt and "T" in dep_dt:
                        try:
                            dpart = dep_dt.split("T")[0]
                            y, m, d = dpart.split("-")
                            dep_date_str = f"{int(d):02d} de {month_names.get(int(m), '')} de {y}"
                        except:
                            pass
                    if not dep_date_str:
                        dep_date_str = flight.get("shortDate", "")

                    arr_date_str = ""
                    if arr_dt and "T" in arr_dt:
                        try:
                            dpart = arr_dt.split("T")[0]
                            y, m, d = dpart.split("-")
                            arr_date_str = f"{int(d):02d} de {month_names.get(int(m), '')} de {y}"
                        except:
                            pass

                    cabin = seg.get("cabinClass", "Economy")
                    flight_class = "Executiva" if any(w in cabin.lower() for w in ["business", "executiva"]) else "Econômica"

                    leg = FlightLeg(
                        direction=direction,
                        flight_number=flight_num,
                        origin_code=orig_code,
                        origin_city=orig_city,
                        destination_code=dest_code,
                        destination_city=dest_city,
                        departure_date=dep_date_str,
                        departure_time=dep_time,
                        arrival_date=arr_date_str or dep_date_str,
                        arrival_time=arr_time,
                        flight_class=flight_class
                    )
                    legs.append(leg)

        if legs:
            booking.legs.extend(legs)
            return True
        return False

    def _parse_full_text(self, text: str, booking: BookingInfo):
        """Parse inteligente do texto da página para extrair trechos de voo."""
        lines = [l.strip() for l in text.split('\n') if l.strip()]

        date_regex = re.compile(
            r'(\d{1,2}\s+de\s+(?:janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro)\s+de\s+\d{4})',
            re.IGNORECASE
        )
        flight_regex = re.compile(r'\b(LA\d{3,4})\b')
        time_regex = re.compile(r'(\d{1,2}:\d{2})')
        airport_regex = re.compile(r'\(([A-Z]{3})\)')

        flight_indices = []
        for idx, l in enumerate(lines):
            # Garante que pega apenas voos (LA + 3 ou 4 dígitos), ignorando localizadores como LA9575725HXTA
            m = flight_regex.search(l)
            if m:
                flight_indices.append((idx, m.group(1)))

        if not flight_indices:
            return

        raw_legs = []
        for idx, fnum in flight_indices:
            dep_time = ""
            dep_code = ""
            dep_city = ""
            trip_date = ""
            trip_route = ""

            back_lines = lines[max(0, idx - 30):idx]
            for j in range(len(back_lines) - 1, -1, -1):
                line = back_lines[j]
                am = airport_regex.search(line)
                if am and not dep_code:
                    dep_code = am.group(1)
                    if j > 0:
                        prev = back_lines[j - 1]
                        tm_prev = time_regex.search(prev)
                        if tm_prev:
                            if not dep_time:
                                dep_time = tm_prev.group(1)
                            dep_city = prev.replace(tm_prev.group(1), '').strip()
                        else:
                            dep_city = prev

                if not dep_time:
                    tm = time_regex.search(line)
                    if tm:
                        dep_time = tm.group(1)
                dm = date_regex.search(line)
                if dm and not trip_date:
                    trip_date = dm.group(1)
                if ' a ' in line or ' para ' in line:
                    if not trip_route and any(c.isupper() for c in line):
                        trip_route = line

            arr_time = ""
            arr_code = ""
            arr_city = ""

            forward_lines = lines[idx + 1:min(len(lines), idx + 25)]
            for j, line in enumerate(forward_lines):
                if flight_regex.search(line) or date_regex.search(line):
                    break
                am = airport_regex.search(line)
                if am and not arr_code:
                    arr_code = am.group(1)
                    if j > 0:
                        prev = forward_lines[j - 1]
                        tm_prev = time_regex.search(prev)
                        if tm_prev:
                            if not arr_time:
                                arr_time = tm_prev.group(1)
                            arr_city = prev.replace(tm_prev.group(1), '').strip()
                        else:
                            arr_city = prev

                if not arr_time:
                    tm = time_regex.search(line)
                    if tm:
                        arr_time = tm.group(1)

            raw_legs.append({
                'flight_number': fnum,
                'origin_code': dep_code,
                'origin_city': dep_city,
                'destination_code': arr_code,
                'destination_city': arr_city,
                'departure_date': trip_date,
                'departure_time': dep_time,
                'arrival_date': trip_date,
                'arrival_time': arr_time,
                'trip_route': trip_route,
            })

        current_direction = "IDA"
        initial_origin = raw_legs[0]['origin_code'] if raw_legs else ""
        initial_date = raw_legs[0]['departure_date'] if raw_legs else ""

        for i, leg in enumerate(raw_legs):
            if i > 0:
                # Transição para VOLTA se a data mudar ou a rota não for conexão
                if (leg['departure_date'] and initial_date and leg['departure_date'] != initial_date) or \
                   (leg['origin_code'] and leg['origin_code'] != raw_legs[i-1]['destination_code'] and leg['origin_code'] != initial_origin):
                    current_direction = "VOLTA"

            leg_obj = FlightLeg(
                direction=current_direction,
                flight_number=leg['flight_number'],
                origin_code=leg['origin_code'],
                origin_city=leg['origin_city'],
                destination_code=leg['destination_code'],
                destination_city=leg['destination_city'],
                departure_date=leg['departure_date'],
                departure_time=leg['departure_time'],
                arrival_date=leg['arrival_date'],
                arrival_time=leg['arrival_time'],
                flight_class="Econômica"
            )
            booking.legs.append(leg_obj)

    def _find_names_in_json(self, data, names=None):
        if names is None:
            names = []
        if isinstance(data, dict):
            first = data.get("firstName") or data.get("givenName") or data.get("firstname")
            middle = data.get("middleName") or data.get("middlename") or ""
            last = data.get("lastName") or data.get("surname") or data.get("lastname")
            if first and last and isinstance(first, str) and isinstance(last, str):
                full_name = f"{first} {middle} {last}".replace("  ", " ").strip().upper()
                if full_name not in names:
                    names.append(full_name)
            for k, v in data.items():
                self._find_names_in_json(v, names)
        elif isinstance(data, list):
            for item in data:
                self._find_names_in_json(item, names)
        return names

    async def _extract_passengers(self, booking: BookingInfo, page_text: str, last_name: str = ""):
        """Extrai dados de passageiros da LATAM usando API interceptada e fallback para DOM."""
        etickets = re.findall(r'(?:e-ticket|eticket|bilhete)[:\s]*(\d{13})', page_text, re.IGNORECASE)
        
        passenger_names = []
        # Tenta pegar da API JSON interceptada primeiro
        if self.api_data:
            for payload in self.api_data:
                names = self._find_names_in_json(payload)
                for n in names:
                    if len(n) > 5 and "*" not in n and n not in passenger_names:
                        passenger_names.append(n)
        
        # Fallback para o last_name fornecido na busca
        if not passenger_names and last_name:
            passenger_names.append(last_name.title())

        seats = re.findall(r'(?:Assento|Seat)[:\s]*([A-Z]?\d{1,2}[A-Z]?)', page_text, re.IGNORECASE)
        
        # O site da LATAM pode exibir "Sem bagagem despachada de 15 kilos" e "1 Bagagem despachada 23 kilos"
        # Portanto, não podemos abortar só por encontrar "sem bagagem". Vamos buscar por dígitos.
        bag_count = 0
        bags = re.findall(r'(\d+)\s*(?:Mala\s*despachada|Bagagem\s*despachada|bag|Piece)', page_text, re.IGNORECASE)
        # Filtra '0' das ocorrências e pega o máximo, ou a soma dependendo da estrutura.
        # LATAM às vezes repete a bagagem por trecho, então podemos pegar o maior número.
        valid_bags = [int(b) for b in bags if int(b) > 0]
        if valid_bags:
            bag_count = max(valid_bags)

        if passenger_names:
            for idx, name in enumerate(passenger_names[:5]):
                passenger = Passenger(
                    full_name=name.title(),
                    e_ticket=etickets[idx] if idx < len(etickets) else "",
                    seat_outbound=seats[idx * 2] if idx * 2 < len(seats) else "",
                    seat_return=seats[idx * 2 + 1] if idx * 2 + 1 < len(seats) else "",
                )
                passenger.baggage_outbound = BaggageInfo(checked_bags=bag_count, direction="IDA")
                passenger.baggage_return = BaggageInfo(checked_bags=bag_count, direction="VOLTA")
                booking.passengers.append(passenger)
        else:
            # Fallback for name if regex failed
            fallback_name = last_name.title() if last_name else "Passageiro"
            booking.passengers.append(Passenger(
                full_name=fallback_name,
                e_ticket=etickets[0] if etickets else "",
            ))
