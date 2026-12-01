"""
Modelos de dados para informações de voos e reservas.
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class FlightLeg:
    """Representa um trecho de voo (ida ou volta)."""
    direction: str  # "IDA" ou "VOLTA"
    flight_number: str  # Ex: "GL02124", "AD4501", "LA3421"
    origin_code: str  # Ex: "GIG"
    origin_city: str  # Ex: "Rio De Janeiro"
    destination_code: str  # Ex: "CGR"
    destination_city: str  # Ex: "Campo Grande"
    departure_date: str  # Ex: "07/08/2026"
    departure_time: str  # Ex: "21:00"
    arrival_date: str  # Ex: "07/08/2026"
    arrival_time: str  # Ex: "22:25"
    flight_class: str = "Econômica"  # Ex: "Econômica", "Executiva"
    stops: int = 0  # Número de paradas
    duration: str = ""  # Ex: "1h25m"

    def to_dict(self) -> dict:
        return {
            "direction": self.direction,
            "flight_number": self.flight_number,
            "origin_code": self.origin_code,
            "origin_city": self.origin_city,
            "destination_code": self.destination_code,
            "destination_city": self.destination_city,
            "departure_date": self.departure_date,
            "departure_time": self.departure_time,
            "arrival_date": self.arrival_date,
            "arrival_time": self.arrival_time,
            "flight_class": self.flight_class,
            "stops": self.stops,
            "duration": self.duration,
        }


@dataclass
class BaggageInfo:
    """Informações de bagagem de um passageiro."""
    checked_bags: int = 0  # Bagagens despachadas
    checked_weight_kg: int = 23  # Peso por bagagem (kg)
    carry_on: int = 1  # Bagagem de mão
    personal_item: bool = True  # Item pessoal (bolsa, mochila)
    direction: str = ""  # "IDA", "VOLTA" ou "" (ambas)

    def to_dict(self) -> dict:
        return {
            "checked_bags": self.checked_bags,
            "checked_weight_kg": self.checked_weight_kg,
            "carry_on": self.carry_on,
            "personal_item": self.personal_item,
            "direction": self.direction,
        }


@dataclass
class Passenger:
    """Dados de um passageiro."""
    full_name: str
    e_ticket: str = ""
    seat_outbound: str = ""  # Assento na ida
    seat_return: str = ""  # Assento na volta
    baggage_outbound: Optional[BaggageInfo] = None
    baggage_return: Optional[BaggageInfo] = None

    def to_dict(self) -> dict:
        return {
            "full_name": self.full_name,
            "e_ticket": self.e_ticket,
            "seat_outbound": self.seat_outbound,
            "seat_return": self.seat_return,
            "baggage_outbound": self.baggage_outbound.to_dict() if self.baggage_outbound else None,
            "baggage_return": self.baggage_return.to_dict() if self.baggage_return else None,
        }


@dataclass
class BookingInfo:
    """Informações completas de uma reserva."""
    locator: str  # Código localizador
    airline: str  # "gol", "latam", "azul"
    internal_locator: str = "" # Código localizador interno da companhia aérea (ex: usado pela LATAM em URLs)
    legs: list[FlightLeg] = field(default_factory=list)
    passengers: list[Passenger] = field(default_factory=list)
    raw_html: str = ""  # HTML bruto para debug
    screenshot_path: str = ""  # Caminho do screenshot

    @property
    def outbound_legs(self) -> list[FlightLeg]:
        """Retorna apenas os trechos de ida."""
        return [leg for leg in self.legs if leg.direction == "IDA"]

    @property
    def return_legs(self) -> list[FlightLeg]:
        """Retorna apenas os trechos de volta."""
        return [leg for leg in self.legs if leg.direction == "VOLTA"]

    @property
    def is_round_trip(self) -> bool:
        """Verifica se é ida e volta."""
        return len(self.return_legs) > 0

    @property
    def passenger_count(self) -> int:
        return len(self.passengers)

    def to_dict(self) -> dict:
        return {
            "locator": self.locator,
            "airline": self.airline,
            "internal_locator": self.internal_locator,
            "legs": [leg.to_dict() for leg in self.legs],
            "passengers": [p.to_dict() for p in self.passengers],
            "is_round_trip": self.is_round_trip,
            "passenger_count": self.passenger_count,
        }
