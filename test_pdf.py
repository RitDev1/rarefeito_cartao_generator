"""
Script de teste para validar a geração de PDF com dados mockados.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from models.flight_data import BookingInfo, FlightLeg, Passenger, BaggageInfo
from pdf.generator import PDFGenerator


def test_gol_pdf():
    """Testa geração de PDF com dados similares à screenshot da GOL."""
    booking = BookingInfo(locator="EVYNXI", airline="gol")

    # Trecho IDA
    booking.legs.append(FlightLeg(
        direction="IDA",
        flight_number="GLO2124",
        origin_code="GIG",
        origin_city="Rio De Janeiro",
        destination_code="CGR",
        destination_city="Campo Grande",
        departure_date="07/08/2026",
        departure_time="21:00",
        arrival_date="07/08/2026",
        arrival_time="22:25",
        flight_class="Econômica",
    ))

    # Trecho VOLTA
    booking.legs.append(FlightLeg(
        direction="VOLTA",
        flight_number="GLO2125",
        origin_code="CGR",
        origin_city="Campo Grande",
        destination_code="GIG",
        destination_city="Rio De Janeiro",
        departure_date="15/08/2026",
        departure_time="02:50",
        arrival_date="15/08/2026",
        arrival_time="06:00",
        flight_class="Econômica",
    ))

    # Passageiro
    booking.passengers.append(Passenger(
        full_name="Joao Vinicius Jobim Rosa",
        e_ticket="1272308109912",
        seat_outbound="T1",
        seat_return="T1",
        baggage_outbound=BaggageInfo(checked_bags=1, checked_weight_kg=23, carry_on=0, direction="IDA"),
        baggage_return=BaggageInfo(checked_bags=1, checked_weight_kg=23, carry_on=0, direction="VOLTA"),
    ))

    # Gerar PDF
    gen = PDFGenerator()
    path = gen.generate(booking)
    print(f"\n✅ PDF GOL gerado com sucesso: {path}")
    return path


def test_latam_pdf():
    """Testa geração de PDF com dados LATAM."""
    booking = BookingInfo(locator="ABC123", airline="latam")

    booking.legs.append(FlightLeg(
        direction="IDA",
        flight_number="LA3421",
        origin_code="GRU",
        origin_city="São Paulo",
        destination_code="SSA",
        destination_city="Salvador",
        departure_date="20/09/2026",
        departure_time="08:30",
        arrival_date="20/09/2026",
        arrival_time="11:15",
        flight_class="Econômica",
    ))

    booking.passengers.append(Passenger(
        full_name="Maria Silva Santos",
        e_ticket="0451234567890",
        seat_outbound="12A",
        baggage_outbound=BaggageInfo(checked_bags=2, checked_weight_kg=23, carry_on=1, direction="IDA"),
    ))

    gen = PDFGenerator()
    path = gen.generate(booking)
    print(f"✅ PDF LATAM gerado com sucesso: {path}")
    return path


def test_azul_pdf():
    """Testa geração de PDF com dados Azul."""
    booking = BookingInfo(locator="XYZ789", airline="azul")

    booking.legs.append(FlightLeg(
        direction="IDA",
        flight_number="AD4501",
        origin_code="VCP",
        origin_city="Campinas",
        destination_code="CNF",
        destination_city="Belo Horizonte",
        departure_date="10/10/2026",
        departure_time="14:00",
        arrival_date="10/10/2026",
        arrival_time="15:20",
        flight_class="Econômica",
    ))

    booking.legs.append(FlightLeg(
        direction="VOLTA",
        flight_number="AD4502",
        origin_code="CNF",
        origin_city="Belo Horizonte",
        destination_code="VCP",
        destination_city="Campinas",
        departure_date="17/10/2026",
        departure_time="18:30",
        arrival_date="17/10/2026",
        arrival_time="19:50",
        flight_class="Econômica",
    ))

    booking.passengers.append(Passenger(
        full_name="Pedro Henrique Oliveira",
        e_ticket="9571234567890",
        seat_outbound="5C",
        seat_return="8A",
        baggage_outbound=BaggageInfo(checked_bags=1, checked_weight_kg=23, carry_on=1, direction="IDA"),
        baggage_return=BaggageInfo(checked_bags=1, checked_weight_kg=23, carry_on=1, direction="VOLTA"),
    ))

    gen = PDFGenerator()
    path = gen.generate(booking)
    print(f"✅ PDF Azul gerado com sucesso: {path}")
    return path


if __name__ == "__main__":
    print("=" * 50)
    print("  Teste de Geração de PDF")
    print("=" * 50)

    test_gol_pdf()
    test_latam_pdf()
    test_azul_pdf()

    print(f"\n{'=' * 50}")
    print("  Todos os testes passaram! ✅")
    print(f"{'=' * 50}")
