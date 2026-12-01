"""
Scraper para o site da Azul Linhas Aéreas.
URL: https://www.voeazul.com.br/br/pt/home

Nota: A Azul possui bloqueio severo de Akamai no fluxo web tradicional. 
Porém, é possível acessar a B2C API diretamente utilizando curl_cffi para emular um navegador.
"""
import os
import json
from datetime import datetime
from curl_cffi.requests import AsyncSession

import config
from models.flight_data import BookingInfo, FlightLeg, Passenger, BaggageInfo
from scrapers.base_scraper import BaseScraper


class AzulScraper(BaseScraper):

    def __init__(self):
        # Inicializa sem precisar do Playwright
        self.airline = "AZUL"
        self.url = config.URLS["azul"]
        self.api_data = []

    # Sobrescrevemos o run para pular a navegação do Playwright
    async def run(self, booking_code: str, last_name: str, origin: str = "") -> BookingInfo:
        """Busca os dados diretamente da API B2C da Azul via curl_cffi."""
        print(f"[AZUL] Iniciando extração direta via B2C API para reserva: {booking_code}")
        
        booking_info = BookingInfo(locator=booking_code, airline="azul")
        
        # Chave de assinatura estática do API Management da Azul
        subscription_key = "fb38e642c899485e893eb8d0a373cc17"
        
        try:
            async with AsyncSession(impersonate="chrome120") as s:
                # 1. Obter o JWT Token
                token_url = "https://b2c-api.voeazul.com.br/authentication/api/authentication/v1/token"
                token_headers = {
                    "accept": "application/json",
                    "content-type": "application/json",
                    "ocp-apim-subscription-key": subscription_key,
                }
                
                print("[AZUL] Solicitando token de autenticação...")
                res_token = await s.post(token_url, headers=token_headers, json={})
                
                if res_token.status_code != 200:
                    raise Exception(f"Falha ao obter token da Azul (Status: {res_token.status_code})")
                    
                token = res_token.json().get("data")
                if not token:
                    raise Exception("Token não retornado pela API da Azul.")
                
                # 2. Buscar a Reserva
                booking_url = f"https://b2c-api.voeazul.com.br/canonical/api/booking/v5/bookings/{booking_code}"
                booking_headers = {
                    "accept": "application/json",
                    "content-type": "application/json",
                    "ocp-apim-subscription-key": subscription_key,
                    "authorization": f"Bearer {token}"
                }
                
                payload = {}
                if last_name:
                    payload["lastName"] = last_name
                elif origin:
                    payload["departureStation"] = origin
                    
                print("[AZUL] Consultando dados da reserva...")
                res_booking = await s.post(booking_url, headers=booking_headers, json=payload)
                
                if res_booking.status_code != 200:
                    raise Exception(f"Falha ao buscar reserva (Status: {res_booking.status_code}): {res_booking.text}")
                    
                payload_json = res_booking.json()
                
                # Opcional: Salvar dump para debug
                if config.DEBUG_MODE:
                    with open(f"azul_api_debug_{booking_code}.json", "w", encoding="utf-8") as f:
                        json.dump(payload_json, f, indent=2, ensure_ascii=False)
                
                print("[AZUL] Dados recebidos com sucesso. Extraindo...")
                self._extract_from_json(payload_json, booking_info)
                
        except Exception as e:
            print(f"[AZUL] Erro durante a busca na API: {e}")
            raise RuntimeError(f"Erro ao buscar reserva no site da {self.airline}: {str(e)}") from e

        if len(booking_info.legs) == 0:
            raise RuntimeError(f"Reserva {booking_code} não encontrada na AZUL. Verifique o localizador e sobrenome.")
            
        return booking_info

    # Métodos abstratos da classe base que não usaremos neste scraper otimizado
    async def search_booking(self, booking_code: str, last_name: str, origin: str = "") -> None:
        pass

    async def extract_data(self, booking_code: str, last_name: str = "") -> BookingInfo:
        pass

    def _extract_from_json(self, payload: dict, booking: BookingInfo):
        """Extrai a estrutura da API da Azul para os modelos do sistema."""
        data = payload.get("data", {})
        if not data:
            return

        # 1. PNR (Localizador)
        pnr = data.get("recordLocator", "")
        if pnr:
            booking.locator = pnr

        # 2. Passageiros
        passengers_data = data.get("passengers", [])
        for p in passengers_data:
            name_info = p.get("name", {})
            first = name_info.get("first") or ""
            middle = name_info.get("middle") or ""
            last = name_info.get("last") or ""
            
            full_name = f"{first} {middle} {last}".replace("  ", " ").strip().upper()
            
            passenger = Passenger(full_name=full_name)
            # Na Azul o e-ticket às vezes vem no info ou identifier, vamos deixar vazio por enquanto.
            booking.passengers.append(passenger)

        # 3. Voos (Journeys -> Segments)
        journeys = data.get("journeys", [])
        for i, journey in enumerate(journeys):
            direction = "IDA" if i == 0 else "VOLTA"
            segments = journey.get("segments", [])
            for segment in segments:
                identifier = segment.get("identifier", {})
                
                flight_number = identifier.get("flightNumber", "")
                carrier = identifier.get("carrierCode", "AD")
                
                origin = identifier.get("departureStation", "")
                destination = identifier.get("arrivalStation", "")
                
                std = identifier.get("std", "")
                sta = identifier.get("sta", "")
                
                date_str = ""
                departure_time = ""
                arrival_time = ""
                
                if std:
                    try:
                        dt_std = datetime.fromisoformat(std)
                        date_str = dt_std.strftime("%d/%m/%Y")
                        departure_time = dt_std.strftime("%H:%M")
                    except:
                        if "T" in std:
                            parts = std.split("T")
                            d_parts = parts[0].split("-")
                            if len(d_parts) == 3:
                                date_str = f"{d_parts[2]}/{d_parts[1]}/{d_parts[0]}"
                            departure_time = parts[1][:5]
                
                if sta:
                    try:
                        dt_sta = datetime.fromisoformat(sta)
                        arrival_time = dt_sta.strftime("%H:%M")
                    except:
                        if "T" in sta:
                            parts = sta.split("T")
                            arrival_time = parts[1][:5]
                            
                leg = FlightLeg(
                    direction=direction,
                    flight_number=f"{carrier}{flight_number}",
                    origin_code=origin,
                    origin_city="",
                    destination_code=destination,
                    destination_city="",
                    departure_date=date_str,
                    departure_time=departure_time,
                    arrival_date=date_str,
                    arrival_time=arrival_time,
                    flight_class="Econômica"
                )
                booking.legs.append(leg)
                
        # Removendo pernas duplicadas se houver
        unique_legs = []
        seen = set()
        for leg in booking.legs:
            k = f"{leg.flight_number}-{leg.departure_date}-{leg.origin_code}"
            if k not in seen:
                seen.add(k)
                unique_legs.append(leg)
        booking.legs = unique_legs
