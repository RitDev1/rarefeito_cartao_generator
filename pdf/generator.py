"""
Gerador de PDF para passagens aéreas — Padrão Agência Rarefeito (Template Roteiro).
Cria um PDF estilizado no formato de e-ticket com a identidade visual da Agência Rarefeito:
tipografia Playfair Display e Montserrat, paleta Navy/Teal/Cream e acabamento premium.
"""
import os
import urllib.parse
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, Flowable
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from PIL import Image as PILImage

import config
from models.flight_data import BookingInfo, FlightLeg, Passenger

# ── Fontes Personalizadas (Agência Rarefeito) ──────────────────
FONTS_DIR = os.path.join(config.BASE_DIR, "template_roteiro", "fonts")
HAS_FONTS = False
try:
    if os.path.exists(FONTS_DIR):
        font_map = [
            ("PlayB", "playfair-display-latin-600-normal.ttf"),
            ("PlayI", "playfair-display-latin-400-italic"),
            ("Mont", "montserrat-latin-400-normal.ttf"),
            ("MontM", "montserrat-latin-500-normal.ttf"),
            ("MontSB", "montserrat-latin-600-normal.ttf"),
            ("MontB", "montserrat-latin-700-normal.ttf"),
        ]
        for name, filename in font_map:
            if not filename.endswith(".ttf"):
                filename += ".ttf"
            path = os.path.join(FONTS_DIR, filename)
            if os.path.exists(path):
                pdfmetrics.registerFont(TTFont(name, path))
        HAS_FONTS = True
except Exception as e:
    print(f"[PDF] Aviso ao registrar fontes personalizadas: {e}")

F_TITLE     = "PlayB"  if HAS_FONTS else "Helvetica-Bold"
F_SUBTITLE  = "PlayI"  if HAS_FONTS else "Helvetica-Oblique"
F_REGULAR   = "Mont"   if HAS_FONTS else "Helvetica"
F_MEDIUM    = "MontM"  if HAS_FONTS else "Helvetica"
F_SEMIBOLD  = "MontSB" if HAS_FONTS else "Helvetica-Bold"
F_BOLD      = "MontB"  if HAS_FONTS else "Helvetica-Bold"

sw = pdfmetrics.stringWidth

# ── Paleta de Cores (Agência Rarefeito) ─────────────────────────
NAVY    = HexColor("#1F2A52")
TEAL    = HexColor("#4A9A94")
SKY     = HexColor("#6E9FD6")
SAND    = HexColor("#E9D3A8")
CREAM   = HexColor("#F6EFE3")
MUTED   = HexColor("#6B7088")
LINE    = HexColor("#E4DACB")
SAND_L  = HexColor("#FBF6EC")
TEAL_L  = HexColor("#E3F0EE")
GREEN   = HexColor("#2E7D78")

BORDER  = LINE
BG_PAGE = CREAM


# ── Utilitários de Desenho ─────────────────────────────────────

def safe(t):
    return t.replace("→", "–").replace("⇄", "–") if isinstance(t, str) else t

def spaced(canv, text, x, y, font, size, sp, color, align="c"):
    text = safe(text); canv.setFont(font, size); canv.setFillColor(color)
    tw = sum(sw(ch, font, size) for ch in text) + sp * (len(text) - 1)
    x0 = {"c": x - tw / 2, "l": x, "r": x - tw}[align]
    for ch in text:
        canv.drawString(x0, y, ch); x0 += sw(ch, font, size) + sp
    return tw

def pill(canv, x, y, text, bg, fg, font=F_SEMIBOLD, size=7, sp=1.6, pad=9, h=17):
    text = safe(text)
    tw = sum(sw(ch, font, size) for ch in text) + sp * (len(text) - 1)
    canv.setFillColor(bg); canv.roundRect(x, y, tw + 2 * pad, h, h / 2, stroke=0, fill=1)
    spaced(canv, text, x + pad, y + h / 2 - size * 0.36, font, size, sp, fg, "l")
    return tw + 2 * pad

def plane(canv, x, y, s, ang=0, color=NAVY):
    canv.saveState(); canv.translate(x, y); canv.rotate(ang); canv.scale(s, s); canv.setFillColor(color)
    q = canv.beginPath()
    q.moveTo(10, 0); q.curveTo(10, 1.2, 8, 1.6, 6, 1.6); q.lineTo(1, 1.6); q.lineTo(-3, 8); q.lineTo(-5.5, 8); q.lineTo(-2.5, 1.6)
    q.lineTo(-7, 1.6); q.lineTo(-9, 4.2); q.lineTo(-10.5, 4.2); q.lineTo(-9.3, 0)
    q.lineTo(-10.5, -4.2); q.lineTo(-9, -4.2); q.lineTo(-7, -1.6); q.lineTo(-2.5, -1.6); q.lineTo(-5.5, -8); q.lineTo(-3, -8); q.lineTo(1, -1.6)
    q.lineTo(6, -1.6); q.curveTo(8, -1.6, 10, -1.2, 10, 0); q.close(); canv.drawPath(q, stroke=0, fill=1); canv.restoreState()


# ── Componentes Estilizados ────────────────────────────────────

class DarkBaggageCardFlowable(Flowable):
    """Cartão escuro (Dark Navy) com detalhes e regras de bagagem oficial da Agência Rarefeito."""
    def __init__(self, w, airline="latam", checked_bags=0, h=76):
        super().__init__()
        self.w = w
        self.h = h
        self.airline = (airline or "latam").lower()
        self.checked_bags = checked_bags

    def wrap(self, aw, ah):
        return self.w, self.h

    def draw(self):
        c = self.canv
        w, h = self.w, self.h

        c.saveState()
        c.setFillColor(NAVY)
        c.roundRect(0, 0, w, h, 10, stroke=0, fill=1)

        # Header tag: B A G A G E M
        spaced(c, "B A G A G E M", 22, h - 20, F_SEMIBOLD, 7, 2.0, HexColor("#6E9FD6"), "l")

        # Regras de bagagem por cia aérea
        hand_kg = "12" if self.airline == "latam" else "10"
        personal_dims = "45 x 35 x 20 cm" if self.airline != "gol" else "43 x 32 x 20 cm"

        # Coluna 1: Item pessoal
        col1_x = 22
        c.setFillColor(white); c.setFont(F_TITLE, 14.5)
        c.drawString(col1_x, h - 42, "1 item pessoal")
        c.setFont(F_REGULAR, 8); c.setFillColor(HexColor("#BFD9D5"))
        c.drawString(col1_x, h - 56, f"até 10 kg · {personal_dims}")

        # Coluna 2: Mala de mão
        col2_x = 146
        c.setFillColor(white); c.setFont(F_TITLE, 14.5)
        c.drawString(col2_x, h - 42, "1 mala de mão")
        c.setFont(F_REGULAR, 8); c.setFillColor(HexColor("#BFD9D5"))
        c.drawString(col2_x, h - 56, f"até {hand_kg} kg · 55 x 35 x 25 cm")

        # Coluna 3: Despachada
        col3_x = 276
        if self.checked_bags == 0:
            bag_title = "Sem despachada"
            bag_sub = "não incluída na tarifa"
        elif self.checked_bags == 1:
            bag_title = "1 despachada"
            bag_sub = "até 23 kg inclusa"
        else:
            bag_title = f"{self.checked_bags} despachadas"
            bag_sub = f"até {self.checked_bags * 23} kg inclusas"

        c.setFillColor(white); c.setFont(F_TITLE, 14.5)
        c.drawString(col3_x, h - 42, bag_title)
        c.setFont(F_REGULAR, 8); c.setFillColor(HexColor("#BFD9D5"))
        c.drawString(col3_x, h - 56, bag_sub)

        # Badge redondo com logo_symbol à direita
        cx = w - 46
        cy = h / 2
        c.setFillColor(white)
        c.circle(cx, cy, 21, stroke=0, fill=1)

        symbol_path = os.path.join(config.BASE_DIR, "template_roteiro", "logo_symbol.png")
        fallback_symbol = os.path.join(config.BASE_DIR, "logo.png")
        if os.path.exists(symbol_path):
            c.drawImage(symbol_path, cx - 16, cy - 16, 32, 32, mask="auto")
        elif os.path.exists(fallback_symbol):
            c.drawImage(fallback_symbol, cx - 16, cy - 16, 32, 32, mask="auto")

        c.restoreState()


class RoundedCard(Table):
    """Tabela com fundo branco e borda arredondada de 10pt."""
    def draw(self):
        self.canv.saveState()
        self.canv.setFillColor(white)
        self.canv.setStrokeColor(BORDER)
        self.canv.setLineWidth(0.8)
        self.canv.roundRect(0, 0, self._width, self._height, 10, fill=1, stroke=1)
        self.canv.restoreState()
        super().draw()


class HRule(Flowable):
    """Linha horizontal de separação fina (cor LINE)."""
    def __init__(self, width, color=LINE, thickness=0.8):
        super().__init__()
        self.width = width
        self.color = color
        self.thickness = thickness

    def wrap(self, aw, ah):
        return self.width, self.thickness + 4

    def draw(self):
        self.canv.saveState()
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.thickness)
        self.canv.line(0, 2, self.width, 2)
        self.canv.restoreState()


class SectionHeaderFlowable(Flowable):
    """Subcabeçalho de seção (ex: IDA · SEXTA-FEIRA, 08 DE JANEIRO)."""
    def __init__(self, text, color=NAVY, fs=7.5, sp=2.0):
        super().__init__()
        self.text = text
        self.color = color
        self.fs = fs
        self.sp = sp

    def wrap(self, aw, ah):
        return aw, 16

    def draw(self):
        spaced(self.canv, self.text, 0, 3, F_SEMIBOLD, self.fs, self.sp, self.color, "l")


class TransportCardFlowable(Flowable):
    """Cartão de voo completo no estilo oficial da Agência Rarefeito (template roteiro)."""
    def __init__(self, w, leg: FlightLeg, tag="IDA", date_str="", airline_name="", columns=None, stripe_color=NAVY):
        super().__init__()
        self.w = w
        self.h = 196
        self.leg = leg
        self.tag = tag
        self.date_str = date_str
        self.airline_name = airline_name
        self.columns = columns or []
        self.stripe_color = stripe_color

    def wrap(self, aw, ah):
        return self.w, self.h

    def draw(self):
        c = self.canv
        w = self.w
        h = self.h
        x = 0
        y = 0

        # Fundo branco e borda
        c.saveState()
        c.setFillColor(white); c.setStrokeColor(LINE); c.setLineWidth(0.8)
        c.roundRect(x, y, w, h, 10, stroke=1, fill=1)

        # Faixa vertical colorida de destaque à esquerda
        p = c.beginPath()
        p.roundRect(x, y, w, h, 10)
        c.clipPath(p, stroke=0, fill=0)
        c.setFillColor(self.stripe_color)
        c.rect(x, y, 5, h, stroke=0, fill=1)
        c.restoreState()

        # Topo do cartão: pílula com direção, data e companhia aérea
        pw = pill(c, x + 22, y + h - 34, self.tag, self.stripe_color, white)
        c.setFillColor(NAVY); c.setFont(F_SEMIBOLD, 10); c.drawString(x + 22 + pw + 12, y + h - 29, safe(self.date_str))
        c.setFont(F_SEMIBOLD, 9); c.drawRightString(x + w - 22, y + h - 29, safe(self.airline_name))

        # Origem (lado esquerdo) e Destino (lado direito)
        cy = y + h - 92
        c.setFillColor(NAVY); c.setFont(F_TITLE, 34); c.drawString(x + 22, cy, safe(self.leg.origin_code))
        c.setFont(F_BOLD, 15); c.drawString(x + 22, cy - 24, safe(self.leg.departure_time))
        c.setFont(F_MEDIUM, 8.5); c.drawString(x + 22, cy - 40, safe(self.leg.origin_city or ""))
        c.setFont(F_REGULAR, 7.5); c.setFillColor(MUTED)
        c.drawString(x + 22, cy - 52, f"Aeroporto ({safe(self.leg.origin_code)})")

        c.setFillColor(NAVY); c.setFont(F_TITLE, 34); c.drawRightString(x + w - 22, cy, safe(self.leg.destination_code))
        c.setFont(F_BOLD, 15); c.drawRightString(x + w - 22, cy - 24, safe(self.leg.arrival_time))
        c.setFont(F_MEDIUM, 8.5); c.drawRightString(x + w - 22, cy - 40, safe(self.leg.destination_city or ""))
        c.setFont(F_REGULAR, 7.5); c.setFillColor(MUTED)
        c.drawRightString(x + w - 22, cy - 52, f"Aeroporto ({safe(self.leg.destination_code)})")

        # Linha pontilhada no centro com ícone do avião
        inset = 128
        lx1 = x + inset; lx2 = x + w - inset; ly = cy + 10
        c.setStrokeColor(SKY); c.setLineWidth(1); c.setDash(3, 3); c.line(lx1, ly, lx2, ly); c.setDash()
        c.setFillColor(TEAL); c.circle(lx1, ly, 2.6, stroke=0, fill=1); c.circle(lx2, ly, 2.6, stroke=0, fill=1)
        c.setFillColor(white); c.rect((lx1 + lx2) / 2 - 14, ly - 9, 28, 18, stroke=0, fill=1)
        plane(c, (lx1 + lx2) / 2, ly, 0.9, 0)
        c.setFont(F_SEMIBOLD, 7.5); c.setFillColor(NAVY)
        c.drawCentredString((lx1 + lx2) / 2, ly - 22, "VOO DIRETO" if self.leg.stops == 0 else f"{self.leg.stops} PARADA(S)")
        c.setFont(F_REGULAR, 8); c.setFillColor(MUTED)
        if self.leg.duration:
            c.drawCentredString((lx1 + lx2) / 2, ly - 34, f"duração aprox. {safe(self.leg.duration)}")

        # Colunas inferiores (CABINE, LOCALIZADOR, PASSAGEIROS, BAGAGEM)
        by = y + 14
        c.setStrokeColor(LINE); c.setLineWidth(0.8); c.line(x + 22, by + 22, x + w - 22, by + 22)
        n_cols = max(len(self.columns), 1)
        cw = (w - 44) / n_cols
        for i, (k, v) in enumerate(self.columns[:4]):
            spaced(c, k.upper(), x + 22 + i * cw, by + 8, F_SEMIBOLD, 6, 1.4, MUTED, "l")
            c.setFont(F_SEMIBOLD, 8.5); c.setFillColor(NAVY); c.drawString(x + 22 + i * cw, by - 4, safe(str(v)))


def draw_background(canv, doc, passenger_name="Viajante"):
    """Desenha o fundo CREAM e o rodapé oficial de montanhas da Agência Rarefeito."""
    W, H = A4
    canv.saveState()
    canv.setFillColor(BG_PAGE)
    canv.rect(0, 0, W, H, fill=1, stroke=0)

    def ridge(pts, color):
        canv.setFillColor(color)
        p = canv.beginPath()
        p.moveTo(0, 0)
        p.lineTo(*pts[0])
        for a in pts[1:]:
            p.lineTo(*a)
        p.lineTo(W, 0)
        p.close()
        canv.drawPath(p, stroke=0, fill=1)

    # 3 Camadas de montanhas oficiais da Agência Rarefeito
    ridge([(0, 120), (70, 165), (120, 140), (205, 215), (270, 160), (330, 190), (400, 135), (470, 180), (540, 150), (W, 175)], HexColor("#BFD9D5"))
    ridge([(0, 90), (60, 120), (140, 95), (230, 175), (300, 110), (380, 150), (455, 100), (520, 140), (W, 115)], TEAL)
    ridge([(0, 55), (90, 85), (165, 62), (250, 128), (330, 70), (420, 105), (500, 62), (W, 80)], NAVY)

    # Pico de neve (CREAM)
    canv.setFillColor(CREAM)
    p = canv.beginPath()
    p.moveTo(250, 128)
    p.lineTo(236, 112)
    p.lineTo(243, 114)
    p.lineTo(249, 106)
    p.lineTo(255, 113)
    p.lineTo(264, 111)
    p.close()
    canv.drawPath(p, stroke=0, fill=1)

    # Estrada sinuosa até o pico (SAND)
    canv.setFillColor(SAND)
    p = canv.beginPath()
    p.moveTo(200, 0)
    p.curveTo(250, 25, 330, 30, 300, 55)
    p.curveTo(285, 68, 255, 75, 262, 92)
    p.lineTo(266, 92)
    p.curveTo(268, 80, 300, 72, 318, 58)
    p.curveTo(360, 30, 330, 10, 300, 0)
    p.close()
    canv.drawPath(p, stroke=0, fill=1)

    # Faixa pontilhada branca da estrada
    canv.setStrokeColor(white)
    canv.setLineWidth(1)
    canv.setDash(4, 4)
    p = canv.beginPath()
    p.moveTo(250, 0)
    p.curveTo(290, 18, 335, 25, 308, 56)
    p.curveTo(293, 70, 268, 78, 264, 90)
    canv.drawPath(p, stroke=1, fill=0)
    canv.setDash()

    # Textos na base azul marinho
    spaced(canv, "A G Ê N C I A   R A R E F E I T O", 48, 22, F_SEMIBOLD, 7, 2.0, white, "l")

    canv.setFont(F_SUBTITLE, 14)
    canv.setFillColor(HexColor("#F6EFE3"))
    canv.drawRightString(W - 48, 20, f"Boa viagem, {passenger_name}!")

    canv.restoreState()


# ── Gerador ────────────────────────────────────────────────────

class PDFGenerator:
    def __init__(self):
        self.width, self.height = A4
        self.margin = 48  # 48pt (~17mm), margem oficial do template_roteiro
        self.styles = getSampleStyleSheet()

    def generate(self, booking: BookingInfo, filename: str = None) -> str:
        if not filename:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"eticket_{booking.airline}_{booking.locator}_{ts}.pdf"

        filepath = os.path.join(config.OUTPUT_DIR, filename)
        doc = SimpleDocTemplate(
            filepath,
            pagesize=A4,
            leftMargin=self.margin,
            rightMargin=self.margin,
            topMargin=34,
            bottomMargin=175
        )
        aw = self.width - 2 * self.margin
        el = []

        # 1 · CABEÇALHO DO TEMPLATE ROTEIRO (Título + Logos lado a lado)
        el.extend(self._build_header(booking, aw))
        el.append(Spacer(1, 8))
        el.append(HRule(aw, color=LINE, thickness=0.8))
        el.append(Spacer(1, 10))

        # 2 · CARD DE INFORMAÇÕES (PASSAGEIRO, CÓDIGO DA RESERVA, Nº DO BILHETE, TARIFA)
        el.append(self._build_passenger_info_card(booking, aw))
        el.append(Spacer(1, 12))

        # 3 · VOOS IDA
        ob = booking.outbound_legs
        if ob:
            el.extend(self._build_transport_section(booking, ob, "IDA", aw))

        # 4 · VOOS VOLTA
        rt = booking.return_legs
        if rt:
            el.append(Spacer(1, 6))
            el.extend(self._build_transport_section(booking, rt, "VOLTA", aw))

        # 5 · CARD ESCURO DE REGRAS DE BAGAGEM
        checked_bags = 0
        if booking.passengers and booking.passengers[0].baggage_outbound:
            checked_bags = booking.passengers[0].baggage_outbound.checked_bags
        el.append(Spacer(1, 10))
        el.append(DarkBaggageCardFlowable(aw, airline=booking.airline, checked_bags=checked_bags))

        # Nome do passageiro para a mensagem de despedida no rodapé
        passengers = booking.passengers or []
        if len(passengers) == 1:
            passenger_name = passengers[0].full_name.split()[0].title()
        elif len(passengers) > 1:
            passenger_name = " e ".join([p.full_name.split()[0].title() for p in passengers[:2]])
        else:
            passenger_name = "Viajante"

        doc.build(
            el,
            onFirstPage=lambda c, d: draw_background(c, d, passenger_name),
            onLaterPages=lambda c, d: draw_background(c, d, passenger_name)
        )
        return filepath

    # ─── CABEÇALHO (NOVO TEMPLATE ROTEIRO) ──────────────────────
    def _build_header(self, b: BookingInfo, aw: float) -> list:
        # Origem e destino para o título da rota
        legs = b.legs or []
        ob = b.outbound_legs
        if ob:
            orig = ob[0].origin_city or ob[0].origin_code
            dest = ob[-1].destination_city or ob[-1].destination_code
        elif legs:
            orig = legs[0].origin_city or legs[0].origin_code
            dest = legs[-1].destination_city or legs[-1].destination_code
        else:
            orig = "Origem"
            dest = "Destino"
        route_title = f"{orig} – {dest}"

        # Subtítulo com tipo de viagem, data por extenso e cia aérea
        tipo = "Ida e volta" if b.is_round_trip else "Somente ida"
        data_extenso = ""
        if legs and legs[0].departure_date:
            data_extenso = self._format_date_long(legs[0].departure_date)

        sub_parts = [tipo]
        if data_extenso:
            sub_parts.append(data_extenso)
        sub_parts.append(b.airline.upper())
        sub_title = " · ".join(sub_parts)

        # Ajuste de fonte se o título for longo
        fs_title = 24
        air_w = 85
        air_h = 30
        gap_logos = 44
        rare_w = 74
        total_right_w = air_w + gap_logos + rare_w

        title_width = sum(sw(ch, F_TITLE, fs_title) for ch in route_title)
        max_title_w = aw - (total_right_w + 12)
        if title_width > max_title_w and fs_title > 16:
            fs_title = max(16, int(fs_title * (max_title_w / title_width)))

        s_tag = ParagraphStyle('HdrTag', fontName=F_SEMIBOLD, fontSize=7.5, leading=9, textColor=TEAL)
        s_title = ParagraphStyle('HdrTitle', fontName=F_TITLE, fontSize=fs_title, leading=fs_title + 4, textColor=NAVY)
        s_sub = ParagraphStyle('HdrSub', fontName=F_REGULAR, fontSize=8.5, leading=12, textColor=MUTED)

        left_flowables = [
            Paragraph("B I L H E T E &nbsp; A É R E O", s_tag),
            Spacer(1, 2),
            Paragraph(route_title, s_title),
            Spacer(1, 3),
            Paragraph(sub_title, s_sub),
        ]

        # Logos lado a lado: Cia Aérea à esquerda com bom respiro em relação à Agência Rarefeito
        rarefeito_logo = os.path.join(config.BASE_DIR, "template_roteiro", "logo_full.png")
        fallback_logo = os.path.join(config.BASE_DIR, "logo.png")
        if os.path.exists(rarefeito_logo):
            rare_img = self._fit_image(rarefeito_logo, max_w=72, max_h=48)
        elif os.path.exists(fallback_logo):
            rare_img = self._fit_image(fallback_logo, max_w=72, max_h=48)
        else:
            rare_img = Paragraph("<b>Agência Rarefeito</b>", s_tag)

        amap = {'gol': 'Gol_airlines_logo.png', 'latam': 'Latam-logo_.png', 'azul': 'azul-logo-02.png'}
        afn = amap.get(b.airline.lower(), '')
        afp = os.path.join(config.BASE_DIR, afn)
        if afn and os.path.exists(afp):
            airline_img = self._fit_image(afp, max_w=air_w, max_h=air_h)
        else:
            airline_img = Paragraph(f"<b>{b.airline.upper()}</b>", s_tag)

        logos_table = Table([[airline_img, '', rare_img]], colWidths=[air_w, gap_logos, rare_w], rowHeights=[48])
        logos_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('ALIGN', (0,0), (0,0), 'CENTER'),
            ('ALIGN', (2,0), (2,0), 'RIGHT'),
            ('LEFTPADDING', (0,0), (-1,-1), 0),
            ('RIGHTPADDING', (0,0), (-1,-1), 0),
            ('TOPPADDING', (0,0), (-1,-1), 0),
            ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ]))

        header_table = Table([[left_flowables, logos_table]], colWidths=[aw - total_right_w, total_right_w])
        header_table.setStyle(TableStyle([
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('ALIGN', (0,0), (0,0), 'LEFT'),
            ('ALIGN', (1,0), (1,0), 'RIGHT'),
            ('LEFTPADDING', (0,0), (-1,-1), 0),
            ('RIGHTPADDING', (0,0), (-1,-1), 0),
            ('TOPPADDING', (0,0), (-1,-1), 0),
            ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ]))
        return [header_table]

    # ─── CARD DE INFORMAÇÕES (PASSAGEIRO, LOCALIZADOR, BILHETE, TARIFA) ──
    def _build_passenger_info_card(self, b: BookingInfo, aw: float) -> RoundedCard:
        s_col_label = ParagraphStyle('ColLab', fontName=F_SEMIBOLD, fontSize=6, leading=8, textColor=MUTED)
        s_col_pax   = ParagraphStyle('ColPax', fontName=F_TITLE, fontSize=13, leading=16, textColor=NAVY)
        s_col_loc   = ParagraphStyle('ColLoc', fontName=F_BOLD, fontSize=12, leading=15, textColor=NAVY)
        s_col_tkt   = ParagraphStyle('ColTkt', fontName=F_BOLD, fontSize=12, leading=15, textColor=NAVY)
        s_col_fare  = ParagraphStyle('ColFare', fontName=F_SEMIBOLD, fontSize=11, leading=14, textColor=NAVY)

        l_pax = "P&nbsp;A&nbsp;S&nbsp;S&nbsp;A&nbsp;G&nbsp;E&nbsp;I&nbsp;R&nbsp;O"
        l_loc = "C&nbsp;Ó&nbsp;D&nbsp;I&nbsp;G&nbsp;O&nbsp;&nbsp;D&nbsp;A&nbsp;&nbsp;R&nbsp;E&nbsp;S&nbsp;E&nbsp;R&nbsp;V&nbsp;A"
        l_tkt = "N&nbsp;º&nbsp;&nbsp;D&nbsp;O&nbsp;&nbsp;B&nbsp;I&nbsp;L&nbsp;H&nbsp;E&nbsp;T&nbsp;E"
        l_tar = "T&nbsp;A&nbsp;R&nbsp;I&nbsp;F&nbsp;A"

        header_row = [
            Paragraph(l_pax, s_col_label),
            Paragraph(l_loc, s_col_label),
            Paragraph(l_tkt, s_col_label),
            Paragraph(l_tar, s_col_label),
        ]

        fare_name = "Economy Light"
        if b.legs and b.legs[0].flight_class:
            fc = b.legs[0].flight_class
            fare_name = fc if "economy" in fc.lower() or "executiva" in fc.lower() or "light" in fc.lower() else f"Economy {fc}"

        card_data = [header_row]
        passengers = b.passengers or [Passenger(full_name="Passageiro", e_ticket="")]

        for p in passengers:
            pax_name = p.full_name or "Passageiro"
            ticket_no = p.e_ticket or "---"
            # Ajuste de tamanho de fonte para nomes longos
            fs_pax = 13
            if len(pax_name) > 22:
                fs_pax = 11
            s_pax_dyn = ParagraphStyle('PaxDyn', parent=s_col_pax, fontSize=fs_pax, leading=fs_pax + 3)

            card_data.append([
                Paragraph(pax_name, s_pax_dyn),
                Paragraph(b.locator, s_col_loc),
                Paragraph(ticket_no, s_col_tkt),
                Paragraph(fare_name, s_col_fare),
            ])

        info_card = RoundedCard(card_data, colWidths=[aw * 0.30, aw * 0.28, aw * 0.24, aw * 0.18])
        t_style = [
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('LEFTPADDING', (0,0), (-1,-1), 16),
            ('RIGHTPADDING', (0,0), (-1,-1), 8),
            ('TOPPADDING', (0,0), (-1,0), 12),
            ('BOTTOMPADDING', (0,0), (-1,0), 2),
            ('TOPPADDING', (0,1), (-1,-1), 2),
            ('BOTTOMPADDING', (0,1), (-1,-1), 10),
        ]
        if len(passengers) > 1:
            t_style.append(('LINEBELOW', (0,1), (-1,-2), 0.4, BORDER))
        info_card.setStyle(TableStyle(t_style))
        return info_card

    # ─── SEÇÃO DE VOOS (IDA OU VOLTA) ───────────────────────────
    def _build_transport_section(self, b: BookingInfo, legs: list[FlightLeg], direction: str, aw: float) -> list:
        el = []
        d = legs[0]
        data_extenso_sub = self._format_date_upper(d.departure_date)
        sec_label = f"{direction}  ·  {data_extenso_sub}" if data_extenso_sub else direction
        el.append(SectionHeaderFlowable(sec_label, color=NAVY))
        el.append(Spacer(1, 6))

        stripe_c = NAVY if direction == "IDA" else TEAL
        n_pax = b.passenger_count
        pax_txt = f"{n_pax} adulto{'s' if n_pax > 1 else ''}"

        for leg in legs:
            airline_display = f"{b.airline.upper()} · Voo {leg.flight_number}"
            date_card = self._format_date_long(leg.departure_date) or leg.departure_date

            # Determina texto da bagagem
            bag_txt = "Mala de mão inclusa"
            if b.passengers and b.passengers[0].baggage_outbound:
                bag = b.passengers[0].baggage_outbound if direction == "IDA" else b.passengers[0].baggage_return
                if bag and bag.checked_bags > 0:
                    bag_txt = f"{bag.checked_bags}x {bag.checked_weight_kg}kg inclusa"

            cols = [
                ("CABINE", leg.flight_class or "Econômica"),
                ("LOCALIZADOR", b.locator),
                ("PASSAGEIROS", pax_txt),
                ("BAGAGEM", bag_txt)
            ]

            card = TransportCardFlowable(
                aw,
                leg,
                tag=direction,
                date_str=date_card,
                airline_name=airline_display,
                columns=cols,
                stripe_color=stripe_c
            )
            el.append(card)
            el.append(Spacer(1, 10))

        return el

    # ─── UTILITÁRIOS DE FORMATAÇÃO ─────────────────────────────
    def _format_date_long(self, date_str: str) -> str:
        dias = ['Segunda-feira', 'Terça-feira', 'Quarta-feira', 'Quinta-feira', 'Sexta-feira', 'Sábado', 'Domingo']
        meses = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
        dt = self._parse_date(date_str)
        if dt:
            return f"{dias[dt.weekday()]}, {dt.day:02d} de {meses[dt.month - 1]} de {dt.year}"
        return date_str

    def _format_date_upper(self, date_str: str) -> str:
        dias = ['SEGUNDA-FEIRA', 'TERÇA-FEIRA', 'QUARTA-FEIRA', 'QUINTA-FEIRA', 'SEXTA-FEIRA', 'SÁBADO', 'DOMINGO']
        meses = ['JANEIRO', 'FEVEREIRO', 'MARÇO', 'ABRIL', 'MAIO', 'JUNHO', 'JULHO', 'AGOSTO', 'SETEMBRO', 'OUTUBRO', 'NOVEMBRO', 'DEZEMBRO']
        dt = self._parse_date(date_str)
        if dt:
            return f"{dias[dt.weekday()]}, {dt.day:02d} DE {meses[dt.month - 1]}"
        return date_str.upper()

    def _parse_date(self, date_str: str):
        if not date_str:
            return None
        try:
            return datetime.strptime(date_str.strip(), "%d/%m/%Y")
        except Exception:
            pass
        meses_map = {
            'janeiro': 1, 'fevereiro': 2, 'março': 3, 'abril': 4,
            'maio': 5, 'junho': 6, 'julho': 7, 'agosto': 8,
            'setembro': 9, 'outubro': 10, 'novembro': 11, 'dezembro': 12
        }
        try:
            clean = date_str.lower().replace(',', '').replace(' de ', ' ')
            parts = clean.split()
            for i, p in enumerate(parts):
                if p in meses_map and i > 0:
                    d = int(parts[i-1])
                    m = meses_map[p]
                    y = int(parts[i+1]) if i + 1 < len(parts) and parts[i+1].isdigit() else datetime.now().year
                    return datetime(y, m, d)
        except Exception:
            pass
        return None

    def _fit_image(self, path: str, max_w: float, max_h: float) -> Image:
        try:
            im = PILImage.open(path)
            orig_w, orig_h = im.size
        except Exception:
            return Image(path, width=max_w, height=max_h)
        ratio = orig_w / orig_h
        if ratio > max_w / max_h:
            w, h = max_w, max_w / ratio
        else:
            h, w = max_h, max_h * ratio
        return Image(path, width=w, height=h)

    def _url(self, b: BookingInfo) -> str:
        ln = ''
        if b.passengers and b.passengers[0].full_name:
            parts = b.passengers[0].full_name.split()
            ln = urllib.parse.quote(parts[-1] if len(parts) > 1 else parts[0])
        a = b.airline.lower()
        if a == 'azul':
            o = b.legs[0].origin_code if b.legs else ''
            return f"https://www.voeazul.com.br/br/pt/home/minhas-viagens?pnr={b.locator}&origin={o}"
        elif a == 'gol':
            return f"https://b2c.voegol.com.br/minhas-viagens/encontrar-viagem?pnr={b.locator}&lastName={ln}"
        elif a == 'latam':
            order_id = b.internal_locator.strip() if b.internal_locator else ''
            if not order_id and b.passengers and b.passengers[0].e_ticket:
                et = b.passengers[0].e_ticket.strip().replace(" ", "").replace("-", "")
                if et:
                    order_id = f"LA{et}"
            if order_id:
                return f"https://www.latamairlines.com/br/pt/minhas-viagens/second-detail?orderId={order_id}&lastname={ln}"
            return f"https://www.latamairlines.com/br/pt/minhas-viagens"
        return "https://agenciararefeito.com.br"
