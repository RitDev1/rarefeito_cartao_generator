"""
Aplicação Web Flask para o gerador de PDF de passagens aéreas.
Interface moderna para buscar reservas e gerar e-tickets em PDF.
"""
import os
import sys

# Proteção contra OSError: [Errno 22] no Windows quando rodando em background/daemon
class SafeWriter:
    def __init__(self, stream, log_file=None):
        self.stream = stream
        self.log_file = log_file

    def write(self, data):
        try:
            if self.stream:
                self.stream.write(data)
                self.stream.flush()
        except Exception:
            pass
        if self.log_file:
            try:
                with open(self.log_file, "a", encoding="utf-8", errors="replace") as f:
                    f.write(data)
            except Exception:
                pass

    def flush(self):
        try:
            if self.stream:
                self.stream.flush()
        except Exception:
            pass

_server_log = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_server.log")
sys.stdout = SafeWriter(sys.stdout, _server_log)
sys.stderr = SafeWriter(sys.stderr, _server_log)

import re
import json
import asyncio
import traceback
from datetime import datetime

from flask import Flask, render_template, request, jsonify, send_file
from flask_cors import CORS

import config
from scrapers import get_scraper
from pdf.generator import PDFGenerator
from models.flight_data import BookingInfo, FlightLeg, Passenger, BaggageInfo
from template_roteiro import gerar_roteiro

app = Flask(__name__)
app.secret_key = config.FLASK_SECRET_KEY
CORS(app)


def run_async(coro):
    """Helper para rodar coroutines async em contexto sync."""
    import threading, queue
    q = queue.Queue()
    def _runner():
        try:
            res = asyncio.run(coro)
            q.put((True, res))
        except Exception as e:
            q.put((False, e))
    t = threading.Thread(target=_runner)
    t.start()
    t.join()
    success, res = q.get()
    if not success:
        raise res
    return res


@app.route("/")
def index():
    """Página principal."""
    return render_template("index.html")

@app.route("/sw.js")
def serve_sw():
    return send_file("static/sw.js", mimetype="application/javascript")

@app.route("/manifest.json")
def serve_manifest():
    return send_file("static/manifest.json", mimetype="application/json")


@app.route("/api/search", methods=["POST"])
def search_booking():
    """
    Busca uma reserva na companhia aérea e retorna os dados.
    Espera JSON com: airline, booking_code, last_name, origin (opcional)
    """
    try:
        data = request.get_json()

        airline = data.get("airline", "").lower()
        booking_code = data.get("booking_code", "").strip().upper()
        last_name = data.get("last_name", "").strip().upper()
        full_last_name = data.get("full_last_name", "").strip().upper()
        origin = data.get("origin", "").strip()

        # Validações
        if not airline or airline not in ["gol", "latam", "azul"]:
            return jsonify({"error": "Selecione uma companhia aérea válida"}), 400

        if airline == "azul":
            # Força last_name e full_last_name a vazio para AZUL, pois a interface esconde o campo
            # e a API da Azul já retorna os nomes completos oficiais de todos os passageiros.
            last_name = ""
            full_last_name = ""

        if not booking_code:
            return jsonify({"error": "Informe o código da reserva"}), 400

        if not last_name and airline in ["gol", "latam"]:
            return jsonify({"error": "Informe o sobrenome do passageiro"}), 400

        if not origin and airline in ["gol", "azul"]:
            return jsonify({"error": "Informe a origem do voo"}), 400

        # Executar scraper
        try:
            scraper = get_scraper(airline)
            booking_info = run_async(scraper.run(booking_code, last_name, origin))
        except Exception as e:
            err_msg = str(e)
            try:
                print(f"[API ERROR] {err_msg}")
            except Exception:
                pass
            return jsonify({"error": err_msg}), 400

        # Se fornecido o sobrenome completo, força a junção com o primeiro nome extraído
        if full_last_name and booking_info and booking_info.passengers:
            target_sn = last_name.upper() if last_name else ""
            for p in booking_info.passengers:
                parts = p.full_name.split()
                if not parts:
                    continue
                # Se há apenas 1 passageiro ou se o passageiro contém o sobrenome pesquisado:
                if len(booking_info.passengers) == 1 or not target_sn or target_sn in p.full_name.upper().split():
                    first_name = parts[0]
                    p.full_name = f"{first_name} {full_last_name}".strip().upper()

        # Gerar PDF
        pdf_gen = PDFGenerator()
        pdf_path = pdf_gen.generate(booking_info)
        pdf_filename = os.path.basename(pdf_path)

        return jsonify({
            "success": True,
            "data": booking_info.to_dict(),
            "pdf_filename": pdf_filename,
            "message": f"Reserva encontrada! {len(booking_info.legs)} trechos, {len(booking_info.passengers)} passageiros.",
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({
            "error": f"Erro ao buscar reserva: {str(e)}",
            "details": traceback.format_exc() if config.DEBUG_MODE else None,
        }), 500


@app.route("/api/generate-manual", methods=["POST"])
def generate_manual():
    """
    Gera um PDF a partir de dados inseridos manualmente.
    Útil quando o scraper não consegue extrair ou para testes.
    """
    try:
        data = request.get_json()

        airline = data.get("airline", "gol").lower()
        locator = data.get("locator", "").strip().upper()
        internal_locator = data.get("internal_locator", "").strip().upper()

        # Construir BookingInfo manualmente
        booking = BookingInfo(locator=locator, airline=airline, internal_locator=internal_locator)

        # Trechos
        for leg_data in data.get("legs", []):
            leg = FlightLeg(
                direction=leg_data.get("direction", "IDA"),
                flight_number=leg_data.get("flight_number", ""),
                origin_code=leg_data.get("origin_code", ""),
                origin_city=leg_data.get("origin_city", ""),
                destination_code=leg_data.get("destination_code", ""),
                destination_city=leg_data.get("destination_city", ""),
                departure_date=leg_data.get("departure_date", ""),
                departure_time=leg_data.get("departure_time", ""),
                arrival_date=leg_data.get("arrival_date", ""),
                arrival_time=leg_data.get("arrival_time", ""),
                flight_class=leg_data.get("flight_class", "Econômica"),
            )
            booking.legs.append(leg)

        # Passageiros
        for pax_data in data.get("passengers", []):
            pax = Passenger(
                full_name=pax_data.get("full_name", ""),
                e_ticket=pax_data.get("e_ticket", ""),
                seat_outbound=pax_data.get("seat_outbound", ""),
                seat_return=pax_data.get("seat_return", ""),
            )

            bag_out = pax_data.get("baggage_outbound", {})
            if bag_out:
                pax.baggage_outbound = BaggageInfo(
                    checked_bags=bag_out.get("checked_bags", 0),
                    checked_weight_kg=bag_out.get("checked_weight_kg", 23),
                    carry_on=bag_out.get("carry_on", 1),
                    direction="IDA",
                )

            bag_ret = pax_data.get("baggage_return", {})
            if bag_ret:
                pax.baggage_return = BaggageInfo(
                    checked_bags=bag_ret.get("checked_bags", 0),
                    checked_weight_kg=bag_ret.get("checked_weight_kg", 23),
                    carry_on=bag_ret.get("carry_on", 1),
                    direction="VOLTA",
                )

            booking.passengers.append(pax)

        # Gerar PDF
        pdf_gen = PDFGenerator()
        pdf_path = pdf_gen.generate(booking)
        pdf_filename = os.path.basename(pdf_path)

        return jsonify({
            "success": True,
            "data": booking.to_dict(),
            "pdf_filename": pdf_filename,
            "message": "PDF gerado com sucesso!",
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/roteiro/example", methods=["GET"])
def get_roteiro_example():
    """Retorna o JSON de exemplo para criação de roteiro."""
    example_path = os.path.join(config.BASE_DIR, "template_roteiro", "viagem_camila_lucas.json")
    if not os.path.exists(example_path):
        return jsonify({"error": "Exemplo não encontrado"}), 404
    with open(example_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return jsonify(data)


@app.route("/api/roteiro/generate", methods=["POST"])
def generate_roteiro():
    """Gera um PDF de roteiro de viagem a partir de um JSON (corpo ou upload de arquivo)."""
    try:
        data = None
        if "file" in request.files:
            file = request.files["file"]
            if file and file.filename.endswith(".json"):
                data = json.loads(file.read().decode("utf-8"))
        if data is None:
            data = request.get_json(silent=True)

        if not data or not isinstance(data, dict):
            return jsonify({"error": "JSON inválido ou vazio. Envie o conteúdo JSON no corpo da requisição ou anexe um arquivo .json"}), 400

        titulo_curto = data.get("titulo_curto", "Roteiro").strip()
        slug = re.sub(r"[^a-zA-Z0-9_-]", "_", titulo_curto).lower()
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"roteiro_{slug}_{ts}.pdf"
        output_filepath = os.path.join(config.OUTPUT_DIR, filename)

        # Gerar roteiro com o engine da Agência Rarefeito
        gerar_roteiro.main(data, output_filepath)

        return jsonify({
            "success": True,
            "pdf_filename": filename,
            "message": f"Roteiro '{titulo_curto}' gerado com sucesso!",
        })

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": f"Erro ao gerar roteiro: {str(e)}"}), 500


@app.route("/api/roteiro/from-booking", methods=["POST"])
def roteiro_from_booking():
    """Converte os dados de uma reserva buscada para a estrutura inicial de um Roteiro Rarefeito."""
    try:
        booking_data = request.get_json()
        if not booking_data:
            return jsonify({"error": "Dados da reserva não fornecidos"}), 400

        locator = booking_data.get("locator", "RESERVA")
        airline = booking_data.get("airline", "GOL").upper()
        legs = booking_data.get("legs", [])
        passengers = booking_data.get("passengers", [])

        viajantes = [p.get("full_name", "").title() for p in passengers if p.get("full_name")]
        if not viajantes:
            viajantes = ["Cliente Especial"]

        destinos = []
        for leg in legs:
            d_city = leg.get("destination_city") or leg.get("destination_code", "")
            if d_city and d_city not in destinos:
                destinos.append(d_city)
        if not destinos:
            destinos = ["Destino"]

        cartoes = []
        for leg in legs:
            cartoes.append({
                "tag": leg.get("direction", "IDA"),
                "cor": "navy" if leg.get("direction", "IDA") == "IDA" else "teal",
                "data": leg.get("departure_date", ""),
                "empresa": f"{airline} · {leg.get('flight_number', '')}",
                "origem": {
                    "codigo": leg.get("origin_code", ""),
                    "cidade": leg.get("origin_city", ""),
                    "local": f"Aeroporto de {leg.get('origin_city') or leg.get('origin_code')}"
                },
                "destino": {
                    "codigo": leg.get("destination_code", ""),
                    "cidade": leg.get("destination_city", ""),
                    "local": f"Aeroporto de {leg.get('destination_city') or leg.get('destination_code')}"
                },
                "saida": leg.get("departure_time", ""),
                "chegada": leg.get("arrival_time", ""),
                "duracao": "",
                "colunas": [
                    ["Cabine", leg.get("flight_class", "Econômica")],
                    ["Localizador", locator],
                    ["Passageiros", f"{len(passengers)} passageiro(s)"],
                    ["Bagagem", "Conforme reserva"]
                ]
            })

        periodo = ""
        if legs:
            d1 = legs[0].get("departure_date", "")
            d2 = legs[-1].get("arrival_date", "") or legs[-1].get("departure_date", "")
            periodo = f"{d1} a {d2}" if d1 != d2 else d1

        roteiro_json = {
            "agencia": "Agência Rarefeito",
            "titulo_curto": " & ".join(destinos[:2]) if len(destinos) >= 2 else destinos[0],
            "destinos": destinos,
            "periodo": periodo or "2026 / 2027",
            "viajantes": viajantes,
            "viajantes_curto": " & ".join([v.split()[0] for v in viajantes[:2]]),
            "despedida": f"Boa viagem, {' e '.join([v.split()[0] for v in viajantes])}!",
            "cores_cidades": {c: "navy" for c in destinos},
            "secoes_transporte": [
                {
                    "numero": 1,
                    "rotulo": "VOOS",
                    "nova_secao_depois": False,
                    "titulo": "Voos confirmados",
                    "subtitulo": f"Trechos aéreos com a companhia {airline}.",
                    "cartoes": cartoes,
                    "dicas_titulo": "DICAS IMPORTANTES",
                    "dicas": [
                        "Chegue ao aeroporto com pelo menos 2 horas de antecedência para voos nacionais (ou 3 horas para internacionais).",
                        "Tenha em mãos documento oficial de identificação com foto e o localizador da reserva.",
                        "Consulte o painel do aeroporto para confirmar o portão de embarque."
                    ]
                }
            ],
            "hoteis": [],
            "dias": []
        }

        return jsonify({"success": True, "roteiro": roteiro_json})

    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/download/<filename>")
def download_pdf(filename):
    """Download de um PDF gerado."""
    filepath = os.path.join(config.OUTPUT_DIR, filename)

    if not os.path.exists(filepath):
        return jsonify({"error": "Arquivo não encontrado"}), 404

    return send_file(
        filepath,
        as_attachment=True,
        download_name=filename,
        mimetype="application/pdf",
    )


@app.route("/api/preview/<filename>")
def preview_pdf(filename):
    """Visualiza o PDF no navegador."""
    filepath = os.path.join(config.OUTPUT_DIR, filename)

    if not os.path.exists(filepath):
        return jsonify({"error": "Arquivo não encontrado"}), 404

    return send_file(
        filepath,
        as_attachment=False,
        download_name=filename,
        mimetype="application/pdf",
    )


@app.errorhandler(Exception)
def handle_exception(e):
    from werkzeug.exceptions import HTTPException
    if isinstance(e, HTTPException):
        return jsonify(error=str(e)), e.code
    err_str = str(e)
    try:
        import traceback
        tb = traceback.format_exc()
        sys.stderr.write(f"GLOBAL EXCEPTION CAUGHT: {err_str}\n")
    except Exception:
        tb = ""
    return jsonify(error=err_str, details=tb), 500


if __name__ == "__main__":
    import os
    print("\n" + "=" * 60)
    print(f"  [API] Gerador de E-Ticket - Passagens Aéreas")
    print(f"  Acesse: http://localhost:{config.FLASK_PORT}")
    print(f"  Debug: {'Ativado' if config.DEBUG_MODE else 'Desativado'}")
    print(f"  Para ativar debug: set PDF_GEN_DEBUG=true")
    print(f"{'='*60}\n")

    app.run(
        host=config.FLASK_HOST,
        port=config.FLASK_PORT,
        debug=config.DEBUG_MODE,
        use_reloader=False,
    )
