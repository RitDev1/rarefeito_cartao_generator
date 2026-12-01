"""
Scraper para o site da GOL Linhas Aéreas.
URL: https://b2c.voegol.com.br/minhas-viagens/encontrar-viagem

Formulário requer:
- Código da reserva ou número do bilhete
- Origem (código do aeroporto ou cidade)
- Sobrenome do passageiro
"""
import re

import config
from models.flight_data import BookingInfo, FlightLeg, Passenger, BaggageInfo
from scrapers.base_scraper import BaseScraper


class GolScraper(BaseScraper):

    def __init__(self):
        super().__init__()
        self.airline = "GOL"
        self.url = config.URLS["gol"]
        self.api_data = []
        self._current_code = ""

    async def _handle_response(self, response):
        if "json" in response.headers.get("content-type", "").lower():
            try:
                text = await response.text()
                text_upper = text.upper()
                if self._current_code and (self._current_code.upper() in text_upper or "PASSENGER" in text_upper or "FLIGHT" in text_upper or "ITINERARY" in text_upper):
                    import json
                    self.api_data.append(json.loads(text))
            except:
                pass

    async def navigate(self, url: str | None = None):
        self.page.on("response", self._handle_response)
        await super().navigate(url)

    async def search_booking(self, booking_code: str, last_name: str, origin: str = "") -> None:
        """Preenche o formulário de busca de reserva da GOL e submete."""
        print(f"[GOL] Buscando reserva: {booking_code}")
        self._current_code = booking_code

        # O SPA da GOL (Angular) pode demorar alguns segundos para renderizar o formulário
        pnr_selector = '#input-reservation-ticket, input[id*="reserva"], input[formcontrolname="searchByTicket"]'

        # 1. Aguardar o campo PNR renderizar, lidando com cookies e modais no processo
        pnr_input = None
        for attempt in range(4):
            # Fecha modal de sessão expirada se presente
            try:
                session_btn = self.page.locator('#btn_yes_sessionExpired, button:has-text("Ainda estou aqui"), button:has-text("Sim")').first
                if await session_btn.is_visible(timeout=500):
                    await session_btn.click()
                    await self.page.wait_for_timeout(1000)
            except Exception:
                pass

            # Fecha banner de cookies se presente
            try:
                cookie_btn = self.page.locator('#onetrust-accept-btn-handler, button:has-text("Accept All Cookies"), button:has-text("Aceitar todos os cookies"), button:has-text("Aceitar todos"), button:has-text("Aceitar")').first
                if await cookie_btn.is_visible(timeout=500):
                    await cookie_btn.click()
                    await self.page.wait_for_timeout(500)
            except Exception:
                pass

            try:
                el = self.page.locator(pnr_selector).first
                await el.wait_for(state="visible", timeout=8000)
                pnr_input = el
                break
            except Exception:
                print(f"[GOL] Aguardando campo PNR renderizar (tentativa {attempt + 1})...")
                await self.page.wait_for_timeout(1500)

        if not pnr_input:
            raise RuntimeError("Não foi possível encontrar o campo de PNR/Reserva no site da GOL (site demorou para carregar ou bloqueou)")

        # Preencher código da reserva
        await pnr_input.click()
        await self.page.wait_for_timeout(300)
        await pnr_input.fill("")
        await pnr_input.press_sequentially(booking_code.strip(), delay=50)
        await self.page.keyboard.press("Tab")
        print(f"[GOL] Código preenchido: {booking_code}")

        await self.page.wait_for_timeout(800)

        # 2. Origem
        origin_selectors = [
            'input#input-departure',
            'input[formcontrolname="departure"]',
            'input[placeholder*="origem"]'
        ]
        origin_input = None
        for sel in origin_selectors:
            try:
                el = self.page.locator(sel).first
                if await el.is_visible(timeout=3000):
                    origin_input = el
                    break
            except Exception:
                continue

        if not origin_input:
            origin_input = self.page.locator('input#input-departure').first
            await origin_input.wait_for(state="visible", timeout=10000)

        await origin_input.click()
        await self.page.wait_for_timeout(400)
        await origin_input.fill("")
        await origin_input.press_sequentially(origin.strip(), delay=100)
        await self.page.wait_for_timeout(1500)

        try:
            suggestions = self.page.locator('button.m-list-cta-v2__item-btn, ul.m-list-cta-v2 button, div.m-form-input-autocomplete button, button[class*="item-btn"]')
            await suggestions.first.wait_for(state='visible', timeout=4000)
            count = await suggestions.count()
            print(f"[GOL] Sugestões de aeroporto encontradas: {count}")
            
            origin_clean = origin.strip().upper()
            target_btn = None
            
            # 1. Busca exata por código IATA (ex: "- FOR" ou item split por '-' sendo exatamente 'FOR')
            for i in range(count):
                btn = suggestions.nth(i)
                txt = (await btn.inner_text()).strip().upper()
                parts = [p.strip() for p in txt.split("-")]
                if any(p == origin_clean for p in parts) or txt.endswith(f"- {origin_clean}") or txt.endswith(f" {origin_clean}"):
                    target_btn = btn
                    print(f"[GOL] Sugestão exata selecionada por IATA: '{txt}'")
                    break
                    
            # 2. Busca por início da cidade (ex: se digitou 'Fortaleza')
            if not target_btn:
                for i in range(count):
                    btn = suggestions.nth(i)
                    txt = (await btn.inner_text()).strip().upper()
                    city_part = txt.split("-")[0].strip()
                    if city_part.startswith(origin_clean) or txt.startswith(origin_clean):
                        target_btn = btn
                        print(f"[GOL] Sugestão selecionada por início da cidade: '{txt}'")
                        break
                        
            # 3. Fallback: regex palavra inteira (\bFOR\b)
            if not target_btn:
                import re
                for i in range(count):
                    btn = suggestions.nth(i)
                    txt = (await btn.inner_text()).strip().upper()
                    if re.search(rf'\b{re.escape(origin_clean)}\b', txt):
                        target_btn = btn
                        print(f"[GOL] Sugestão selecionada por palavra inteira: '{txt}'")
                        break
                        
            if target_btn:
                try:
                    await target_btn.click(timeout=2000)
                except Exception:
                    await target_btn.evaluate("node => node.click()")
                print("[GOL] Sugestão de origem selecionada via clique")
            else:
                await suggestions.first.evaluate("node => node.click()")
                print("[GOL] Fallback para a primeira sugestão")
                
            await self.page.wait_for_timeout(500)
            val = await origin_input.input_value()
            print(f"[GOL] Valor confirmado no campo de origem: '{val}'")
        except Exception as e:
            print(f"[GOL] Fallback: Pressionando Enter para origem ({e})")
            await origin_input.press("Enter")

        await self.page.wait_for_timeout(800)

        # 3. Sobrenome
        surname_selectors = [
            'input#input-last-name',
            'input[formcontrolname="lastName"]',
            'input[placeholder*="sobrenome"]'
        ]
        surname_input = None
        for sel in surname_selectors:
            try:
                el = self.page.locator(sel).first
                if await el.is_visible(timeout=3000):
                    surname_input = el
                    break
            except Exception:
                continue

        if not surname_input:
            surname_input = self.page.locator('input#input-last-name').first
            await surname_input.wait_for(state="visible", timeout=10000)

        await surname_input.click()
        await self.page.wait_for_timeout(300)
        await surname_input.fill("")
        await surname_input.press_sequentially(last_name.strip(), delay=50)
        await self.page.keyboard.press("Tab")
        print(f"[GOL] Sobrenome preenchido: {last_name}")

        await self.page.wait_for_timeout(1000)
        
        # Salva screenshot após preencher
        if config.DEBUG_MODE:
            await self.take_screenshot("form_filled")

        submit_selectors = [
            'button:has-text("Continuar")',
            'button:has-text("Buscar")',
            'button:has-text("Pesquisar")',
            'button[type="submit"]:not(:has-text("Login"))',
        ]
        submit_btn = None
        for sel in submit_selectors:
            try:
                btn = self.page.locator(sel).first
                if await btn.is_visible(timeout=3000):
                    submit_btn = btn
                    break
            except Exception:
                continue

        if submit_btn:
            try:
                from playwright.async_api import expect
                await expect(submit_btn).to_be_enabled(timeout=10000)
                await submit_btn.click()
                print(f"[GOL] Botão clicado naturalmente")
            except Exception as e:
                print(f"[GOL] Botão não habilitou naturalmente, fallback bypass... ({e})")
                await submit_btn.evaluate("node => node.removeAttribute('disabled')")
                await submit_btn.click(force=True)
                print(f"[GOL] Botão clicado via bypass")

        # Aguarda resultado carregar
        print("[GOL] Aguardando resultado...")
        try:
            success = self.page.locator('xpath=//div[contains(@class, "flight")] | //div[contains(@class, "segment")] | //div[contains(@class, "itinerary-container")] | //div[contains(@class, "passenger-card")] | //h1[contains(text(), "viagem")] | //span[contains(text(), "Código da reserva")] | //p[contains(text(), "Código da reserva")]').first
            # Detectores de erro do GOL (OR correto no Playwright: locator separado por vírgula não funciona, usar :is())
            error_selectors = [
                ':text("Não foi possível encontrar a reserva")',
                ':text("Não encontramos sua reserva")',
                ':text("Dados incorretos")',
                ':text("Reserva cancelada")',
                ':text("Localizador inválido")',
                ':text("não encontrada")',
            ]
            
            # Race condition para ver qual aparece primeiro
            for _ in range(25):
                # Verifica erros
                for err_sel in error_selectors:
                    try:
                        err_el = self.page.locator(err_sel).first
                        if await err_el.is_visible(timeout=200):
                            error_text = await err_el.inner_text()
                            raise RuntimeError(f"GOL retornou erro: {error_text.strip()}")
                    except RuntimeError:
                        raise
                    except Exception:
                        pass
                if await success.is_visible():
                    print("[GOL] Página de resultados carregada!")
                    break
                # Se apareceu modal de assento, fecha ou clica em escolher mais tarde
                try:
                    seat_later = self.page.locator('button:has-text("Escolher mais tarde"), button:has-text("Agora não")').first
                    if await seat_later.is_visible(timeout=300):
                        await seat_later.click()
                except Exception:
                    pass
                await self.page.wait_for_timeout(1000)
        except RuntimeError as re:
            raise re
        except Exception:
            print("[GOL] Timeout esperando carregamento. Prosseguindo...")
        await self.page.wait_for_timeout(2500)

    async def extract_data(self, booking_code: str, last_name: str = "") -> BookingInfo:
        """Extrai dados da reserva da página de resultados da GOL."""
        print("[GOL] Extraindo dados da reserva...")

        if config.DEBUG_MODE:
            await self.take_screenshot("before_extract")

        booking = BookingInfo(locator=booking_code, airline="gol")

        # Tenta pegar o HTML da página para parsing
        html_content = await self.page.content()
        booking.raw_html = html_content
        page_text = await self.page.inner_text("body")
        with open("gol_page_text_dump.txt", "w", encoding="utf-8") as f:
            f.write(page_text)
        with open("gol_html_dump.html", "w", encoding="utf-8") as f:
            f.write(html_content)

        # --- Extrair informações dos voos ---
        # A GOL mostra seções IDA e VOLTA com detalhes
        await self._extract_flight_legs(booking)

        # --- Extrair passageiros ---
        await self._extract_passengers(booking, page_text, last_name)

        print(f"[GOL] Dados extraídos: {len(booking.legs)} trechos, {len(booking.passengers)} passageiros")
        
        if len(booking.legs) == 0:
            # Verificar se a página mostrou mensagem de erro
            error_phrases = [
                "não foi possível encontrar", "não encontramos", "reserva não encontrada",
                "dados incorretos", "localizador inválido", "reserva cancelada",
                "not found", "booking not found", "não encontrada"
            ]
            page_lower = page_text.lower()
            for phrase in error_phrases:
                if phrase in page_lower:
                    raise RuntimeError(
                        f"GOL não encontrou a reserva '{booking_code}'. "
                        f"Verifique se o localizador, sobrenome e aeroporto de origem estão corretos."
                    )
            raise RuntimeError(
                f"Reserva {booking_code} não encontrada na GOL. "
                f"Verifique se o localizador e o sobrenome estão corretos. "
                f"Se a reserva for antiga, pode ter expirado no portal da GOL."
            )
            
        return booking

    async def _extract_flight_legs(self, booking: BookingInfo):
        """Extrai trechos de voo (IDA e VOLTA) da página ou API."""
        import json
        with open("gol_api_dump.json", "w", encoding="utf-8") as f:
            json.dump(self.api_data, f, indent=2, ensure_ascii=False)
            
        if self.api_data:
            for payload in self.api_data:
                self._extract_flights_from_json(payload, booking)
            
            # Remove duplicados
            unique_legs = []
            seen = set()
            for leg in booking.legs:
                k = f"{leg.flight_number}-{leg.departure_date}-{leg.departure_time}-{leg.origin_code}-{leg.destination_code}"
                if k not in seen:
                    seen.add(k)
                    unique_legs.append(leg)
            booking.legs = unique_legs
            
            if booking.legs:
                print(f"[GOL] Voos extraídos da API: {len(booking.legs)}")
                return

        # Tenta múltiplas estratégias para encontrar os dados no HTML
        page_text = await self.page.inner_text("body")

        # Tentar extrair via elementos estruturados
        flight_sections = self.page.locator('[class*="flight"], [class*="segment"], [class*="itinerary"], [class*="trip"]')
        section_count = await flight_sections.count()

        if section_count > 0:
            current_dir = "IDA"
            last_dest = None
            
            for i in range(section_count):
                section = flight_sections.nth(i)
                section_text = await section.inner_text()
                leg = self._parse_flight_text(section_text, "IDA")
                if leg:
                    if last_dest and leg.origin_code and last_dest != leg.origin_code:
                        current_dir = "VOLTA"
                    
                    leg.direction = current_dir
                    booking.legs.append(leg)
                    last_dest = leg.destination_code
        else:
            # Estratégia 2: Parse do texto completo da página
            self._parse_full_page_text(page_text, booking)

    def _extract_flights_from_json(self, data, booking: BookingInfo, current_direction="IDA"):
        if isinstance(data, dict):
            if "itineraryParts" in data and isinstance(data["itineraryParts"], list):
                for i, part in enumerate(data["itineraryParts"]):
                    dir = "IDA" if i == 0 else "VOLTA"
                    self._extract_flights_from_json(part, booking, current_direction=dir)
                # Opcional: não retornar ainda pois pode ter info extra, mas iteramos com as direções certas.

            # Look for flight segment patterns
            flight_num = str(data.get("flightNumber") or data.get("operatingFlightNumber") or "")
            if not flight_num and "flight" in data and isinstance(data["flight"], dict):
                flight_num = str(data["flight"].get("flightNumber") or data["flight"].get("operatingFlightNumber") or "")
                
            if flight_num and (data.get("departure") or data.get("departureDate") or data.get("departureTime") or data.get("origin")):
                origin = str(data.get("origin") or data.get("departureAirport") or "")
                dest = str(data.get("destination") or data.get("arrivalAirport") or "")
                
                # Check nested departure/arrival objects
                dep = data.get("departure")
                arr = data.get("arrival")
                if isinstance(dep, dict):
                    origin = origin or str(dep.get("airportCode") or dep.get("locationCode") or "")
                if isinstance(arr, dict):
                    dest = dest or str(arr.get("airportCode") or arr.get("locationCode") or "")

                if flight_num and origin and dest:
                    from datetime import datetime

                    def _parse_iso(val):
                        if isinstance(val, str) and "T" in val:
                            try:
                                d, t = val.split("T")
                                date_fmt = datetime.strptime(d[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
                                return date_fmt, t[:5]
                            except Exception:
                                pass
                        return "", ""

                    dep_date_str = str(data.get("departureDate") or data.get("date") or "")
                    dep_time_str = str(data.get("departureTime") or "")
                    arr_date_str = dep_date_str
                    arr_time_str = str(data.get("arrivalTime") or "")

                    if isinstance(dep, str):
                        d_d, d_t = _parse_iso(dep)
                        dep_date_str = dep_date_str or d_d
                        dep_time_str = dep_time_str or d_t
                    if isinstance(arr, str):
                        a_d, a_t = _parse_iso(arr)
                        arr_date_str = a_d or dep_date_str
                        arr_time_str = arr_time_str or a_t

                    flight_dict = data.get("flight") if isinstance(data.get("flight"), dict) else {}
                    stop_airports = flight_dict.get("stopAirports") or data.get("stopAirports") or []
                    clean_flight_num = "G3 " + flight_num.replace("G3", "").strip()

                    if stop_airports and isinstance(stop_airports, list):
                        curr_origin = origin
                        curr_dep_date = dep_date_str
                        curr_dep_time = dep_time_str
                        for stop in stop_airports:
                            if isinstance(stop, dict) and (stop.get("airport") or stop.get("airportCode")):
                                stop_code = str(stop.get("airport") or stop.get("airportCode"))
                                stop_arr = stop.get("arrival", "")
                                stop_dep = stop.get("departure", "")
                                s_arr_date, s_arr_time = _parse_iso(stop_arr) if isinstance(stop_arr, str) else ("", "")
                                s_dep_date, s_dep_time = _parse_iso(stop_dep) if isinstance(stop_dep, str) else ("", "")

                                leg = FlightLeg(
                                    flight_number=clean_flight_num,
                                    origin_code=curr_origin,
                                    origin_city="",
                                    destination_code=stop_code,
                                    destination_city="",
                                    departure_date=curr_dep_date,
                                    departure_time=curr_dep_time,
                                    arrival_date=s_arr_date or curr_dep_date,
                                    arrival_time=s_arr_time,
                                    direction=current_direction
                                )
                                booking.legs.append(leg)
                                curr_origin = stop_code
                                curr_dep_date = s_dep_date or curr_dep_date
                                curr_dep_time = s_dep_time

                        # Last sub-leg to final dest
                        leg = FlightLeg(
                            flight_number=clean_flight_num,
                            origin_code=curr_origin,
                            origin_city="",
                            destination_code=dest,
                            destination_city="",
                            departure_date=curr_dep_date,
                            departure_time=curr_dep_time,
                            arrival_date=arr_date_str or curr_dep_date,
                            arrival_time=arr_time_str,
                            direction=current_direction
                        )
                        booking.legs.append(leg)
                    else:
                        leg = FlightLeg(
                            flight_number=clean_flight_num,
                            origin_code=origin,
                            origin_city="",
                            destination_code=dest,
                            destination_city="",
                            departure_date=dep_date_str,
                            departure_time=dep_time_str,
                            arrival_date=arr_date_str or dep_date_str,
                            arrival_time=arr_time_str,
                            direction=current_direction
                        )
                        booking.legs.append(leg)
            for k, v in data.items():
                if k != "itineraryParts":
                    self._extract_flights_from_json(v, booking, current_direction)
        elif isinstance(data, list):
            for item in data:
                self._extract_flights_from_json(item, booking, current_direction)

    def _parse_flight_text(self, text: str, direction: str) -> FlightLeg | None:
        """Tenta parsear texto de um trecho de voo."""
        try:
            # Padrões comuns
            # Horário: HH:MM
            times = re.findall(r'(\d{2}:\d{2})', text)
            # Códigos de aeroporto: 3 letras maiúsculas entre parênteses
            airports = re.findall(r'\(([A-Z]{3})\)', text)
            # Número do voo: G3/GL + números ou "Voo GLO/G3" + números
            flight_num = re.findall(r'(?:Voo\s+)?([A-Z]{2}\d{3,5})', text)
            # Classe
            flight_class = "Econômica"
            if "executiva" in text.lower() or "business" in text.lower():
                flight_class = "Executiva"
            # Data
            dates = re.findall(r'(\d{2}/\d{2}/\d{4})', text)

            if len(times) >= 2 and len(airports) >= 2:
                return FlightLeg(
                    direction=direction,
                    flight_number=flight_num[0] if flight_num else "",
                    origin_code=airports[0],
                    origin_city="",
                    destination_code=airports[1],
                    destination_city="",
                    departure_date=dates[0] if dates else "",
                    departure_time=times[0],
                    arrival_date=dates[-1] if dates else dates[0] if dates else "",
                    arrival_time=times[1],
                    flight_class=flight_class,
                )
        except Exception as e:
            print(f"[GOL] Erro ao parsear trecho: {e}")

        return None

    def _parse_full_page_text(self, text: str, booking: BookingInfo):
        """Parse de todo o texto da página para extrair dados de voo."""
        lines = text.split('\n')
        lines = [l.strip() for l in lines if l.strip()]

        current_direction = "IDA"
        times_found = []
        airports_found = []
        flight_nums = []
        dates_found = []

        for line in lines:
            upper = line.strip().upper()

            # Detectar direção
            if upper in ["VOLTA", "VÔO DE VOLTA", "RETORNO", "RETURN"]:
                self._create_legs_from_lists(booking, current_direction, times_found, airports_found, flight_nums, dates_found)
                current_direction = "VOLTA"
                times_found.clear()
                airports_found.clear()
                flight_nums.clear()
                dates_found.clear()

            # Extrair horários
            times = re.findall(r'(\d{2}:\d{2})', line)
            times_found.extend(times)

            # Extrair aeroportos
            airports = re.findall(r'\(([A-Z]{3})\)', line)
            airports_found.extend(airports)

            # Extrair número de voo
            fnum = re.findall(r'(?:Voo\s+)?([A-Z]{2}\d{3,5})', line)
            flight_nums.extend(fnum)

            # Extrair datas
            dates = re.findall(r'(\d{2}/\d{2}/\d{4})', line)
            dates_found.extend(dates)

        self._create_legs_from_lists(booking, current_direction, times_found, airports_found, flight_nums, dates_found)

    def _create_legs_from_lists(self, booking, direction, times, airports, fnums, dates):
        """Transforma listas de horários e aeroportos em FlightLegs."""
        for i in range(0, len(times) - 1, 2):
            orig_idx = i
            dest_idx = i + 1
            fnum_idx = i // 2
            date_idx = i // 2
            
            booking.legs.append(FlightLeg(
                direction=direction,
                flight_number=fnums[fnum_idx] if fnum_idx < len(fnums) else (fnums[0] if fnums else ""),
                origin_code=airports[orig_idx] if orig_idx < len(airports) else "",
                origin_city="",
                destination_code=airports[dest_idx] if dest_idx < len(airports) else "",
                destination_city="",
                departure_date=dates[date_idx] if date_idx < len(dates) else (dates[0] if dates else ""),
                departure_time=times[i],
                arrival_date=dates[date_idx] if date_idx < len(dates) else (dates[0] if dates else ""),
                arrival_time=times[i+1],
                flight_class="Econômica"
            ))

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
        """Extrai dados de passageiros da GOL com suporte a API."""
        etickets = re.findall(r'(?:e-ticket|eticket|bilhete)[:\s]*(\d{13})', page_text, re.IGNORECASE)

        # 1. Tentar extração rica estruturada da API da GOL (inclui tickets individuais de cada passageiro)
        pax_from_api = {}
        if self.api_data:
            for payload in self.api_data:
                if isinstance(payload, dict):
                    pnr = payload.get("response", {}).get("pnrRetrieveResponse", {}).get("pnr", {})
                    if not pnr and "pnr" in payload:
                        pnr = payload["pnr"]
                    if pnr and isinstance(pnr, dict):
                        passengers = pnr.get("passengers", [])
                        for p in passengers:
                            p_idx = p.get("passengerIndex")
                            p_det = p.get("passengerDetails", {})
                            first = p_det.get("firstName", "")
                            last = p_det.get("lastName", "")
                            fn = f"{first} {last}".strip().upper()
                            if fn:
                                pax_from_api[p_idx] = {"name": fn.title(), "ticket": ""}
                        
                        docs = pnr.get("documents", [])
                        for doc in docs:
                            dt = doc.get("documentDetails", {})
                            p_ref = doc.get("passenger", {})
                            p_idx = p_ref.get("passengerIndex")
                            if dt.get("documentType") == "VCR" and p_idx in pax_from_api:
                                pax_from_api[p_idx]["ticket"] = dt.get("documentNumber", "")

        if pax_from_api:
            for p_idx, p_info in pax_from_api.items():
                passenger = Passenger(
                    full_name=p_info["name"],
                    e_ticket=p_info["ticket"] or (etickets[0] if etickets else ""),
                    seat_outbound="",
                    seat_return="",
                )
                passenger.baggage_outbound = BaggageInfo(checked_bags=0, direction="IDA")
                passenger.baggage_return = BaggageInfo(checked_bags=0, direction="VOLTA")
                booking.passengers.append(passenger)
            print(f"[GOL] {len(booking.passengers)} passageiros extraídos com dados da API")
            return

        passenger_names = []
        if self.api_data:
            for payload in self.api_data:
                names = self._find_names_in_json(payload)
                for n in names:
                    if len(n) > 5 and "*" not in n and n not in passenger_names:
                        passenger_names.append(n)

        # Procurar assentos
        seats = re.findall(r'(?:Assento|Seat)[:\s]*([A-Z]?\d{1,2}[A-Z]?)', page_text, re.IGNORECASE)

        # Procurar bagagens
        bags = re.findall(r'(\d+)\s*(?:bagagem|bag|mala|despacha)', page_text, re.IGNORECASE)

        if passenger_names:
            for idx, name in enumerate(passenger_names[:5]):
                passenger = Passenger(
                    full_name=name.title(),
                    e_ticket=etickets[idx] if idx < len(etickets) else "",
                    seat_outbound=seats[idx * 2] if idx * 2 < len(seats) else "",
                    seat_return=seats[idx * 2 + 1] if idx * 2 + 1 < len(seats) else "",
                )
                bag_count = int(bags[0]) if bags else 0
                passenger.baggage_outbound = BaggageInfo(checked_bags=bag_count, direction="IDA")
                passenger.baggage_return = BaggageInfo(checked_bags=bag_count, direction="VOLTA")
                booking.passengers.append(passenger)
        else:
            fallback_name = last_name.title() if last_name else "Passageiro"
            booking.passengers.append(Passenger(
                full_name=fallback_name,
                e_ticket=etickets[0] if etickets else "",
            ))
