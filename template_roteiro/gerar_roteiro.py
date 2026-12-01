#!/usr/bin/env python3
"""
Gerador de roteiro de viagem em PDF — template Agência Rarefeito.

Uso:
    python3 gerar_roteiro.py viagem.json saida.pdf

Pasta de trabalho precisa ter:
    fonts/   -> TTFs Playfair Display + Montserrat (ver preparar_fontes())
    logo_full.png    -> logo completa, fundo transparente
    logo_symbol.png  -> só o símbolo (cabeçalho das páginas internas)

Todo o conteúdo vem do JSON (ver exemplo_viagem.json).
"""
import json, sys, os, glob, subprocess
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor, white
from reportlab.lib.utils import simpleSplit

BASE = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(BASE, "fonts")

# ---------------------------------------------------------------- fontes
def preparar_fontes():
    """Baixa Playfair Display e Montserrat (npm/fontsource) e converte para TTF."""
    need = ["playfair-display-latin-600-normal.ttf", "montserrat-latin-400-normal.ttf"]
    if all(os.path.exists(os.path.join(FONTS, n)) for n in need):
        return
    os.makedirs(FONTS, exist_ok=True)
    subprocess.run("npm pack @fontsource/playfair-display @fontsource/montserrat",
                   shell=True, cwd=FONTS, check=True, capture_output=True)
    for f in glob.glob(os.path.join(FONTS, "*.tgz")):
        d = f[:-4]; os.makedirs(d, exist_ok=True)
        subprocess.run(["tar", "xzf", f, "-C", d], check=True)
    subprocess.run("pip install --break-system-packages -q fonttools brotli", shell=True)
    from fontTools.ttLib import TTFont as FT
    for f in glob.glob(os.path.join(FONTS, "*/package/files/*-latin-*-*.woff2")):
        n = os.path.basename(f)
        if "-ext-" in n: continue
        t = FT(f); t.flavor = None; t.save(os.path.join(FONTS, n.replace(".woff2", ".ttf")))

preparar_fontes()
for n, f in [("PlayB", "playfair-display-latin-600-normal"), ("PlayI", "playfair-display-latin-400-italic"),
             ("Mont", "montserrat-latin-400-normal"), ("MontM", "montserrat-latin-500-normal"),
             ("MontSB", "montserrat-latin-600-normal"), ("MontB", "montserrat-latin-700-normal")]:
    pdfmetrics.registerFont(TTFont(n, os.path.join(FONTS, f + ".ttf")))

# ---------------------------------------------------------------- cores
NAVY = HexColor("#1F2A52"); TEAL = HexColor("#4A9A94"); SKY = HexColor("#6E9FD6")
SAND = HexColor("#E9D3A8"); CREAM = HexColor("#F6EFE3"); MUTED = HexColor("#6B7088")
LINE = HexColor("#E4DACB"); TEAL_L = HexColor("#E3F0EE"); SAND_L = HexColor("#FBF6EC")
GREEN = HexColor("#2E7D78"); GYG = HexColor("#FF5533"); WARN = HexColor("#B5642C")
COR = {"navy": NAVY, "teal": TEAL, "sky": SKY, "green": GREEN, "muted": MUTED}
def cor(x, default=NAVY): return COR.get(x, default) if x else default

W, H = A4; M = 48
sw = pdfmetrics.stringWidth
c = None; page_no = [1]; D = {}
SEMANA = {"SEG": "SEGUNDA-FEIRA", "TER": "TERÇA-FEIRA", "QUA": "QUARTA-FEIRA", "QUI": "QUINTA-FEIRA",
          "SEX": "SEXTA-FEIRA", "SAB": "SÁBADO", "SÁB": "SÁBADO", "DOM": "DOMINGO"}

def safe(t):  # a fonte não tem setas: troca por travessão
    return t.replace("→", "–").replace("⇄", "–") if isinstance(t, str) else t

# ---------------------------------------------------------------- utilitários
def spaced(text, x, y, font, size, sp, color, align="c"):
    text = safe(text); c.setFont(font, size); c.setFillColor(color)
    tw = sum(sw(ch, font, size) for ch in text) + sp * (len(text) - 1)
    x0 = {"c": x - tw / 2, "l": x, "r": x - tw}[align]
    for ch in text:
        c.drawString(x0, y, ch); x0 += sw(ch, font, size) + sp
    return tw

def pill(x, y, text, bg, fg, font="MontSB", size=7, sp=1.6, pad=9, h=17):
    text = safe(text)
    tw = sum(sw(ch, font, size) for ch in text) + sp * (len(text) - 1)
    c.setFillColor(bg); c.roundRect(x, y, tw + 2 * pad, h, h / 2, stroke=0, fill=1)
    spaced(text, x + pad, y + h / 2 - size * 0.36, font, size, sp, fg, "l"); return tw + 2 * pad

def plane(x, y, s, ang=0, color=NAVY):
    c.saveState(); c.translate(x, y); c.rotate(ang); c.scale(s, s); c.setFillColor(color)
    q = c.beginPath()
    q.moveTo(10, 0); q.curveTo(10, 1.2, 8, 1.6, 6, 1.6); q.lineTo(1, 1.6); q.lineTo(-3, 8); q.lineTo(-5.5, 8); q.lineTo(-2.5, 1.6)
    q.lineTo(-7, 1.6); q.lineTo(-9, 4.2); q.lineTo(-10.5, 4.2); q.lineTo(-9.3, 0)
    q.lineTo(-10.5, -4.2); q.lineTo(-9, -4.2); q.lineTo(-7, -1.6); q.lineTo(-2.5, -1.6); q.lineTo(-5.5, -8); q.lineTo(-3, -8); q.lineTo(1, -1.6)
    q.lineTo(6, -1.6); q.curveTo(8, -1.6, 10, -1.2, 10, 0); q.close(); c.drawPath(q, stroke=0, fill=1); c.restoreState()

def train_icon(x, y, s, ang=0, color=NAVY):
    c.saveState(); c.translate(x, y); c.scale(s, s)
    c.setFillColor(color); c.roundRect(-7, -6, 14, 15, 4, stroke=0, fill=1)
    c.setFillColor(white); c.roundRect(-5, 1.5, 10, 5, 1.2, stroke=0, fill=1)
    c.circle(-3.6, -2.5, 1.3, stroke=0, fill=1); c.circle(3.6, -2.5, 1.3, stroke=0, fill=1)
    c.setStrokeColor(color); c.setLineWidth(1.4); c.line(-4, -6, -6.5, -10); c.line(4, -6, 6.5, -10)
    c.restoreState()

def tips_box(y, title, tips):
    """Caixa de dicas em largura total. Retorna o y de baixo."""
    tw = W - 2 * M - 50
    lines = [simpleSplit(safe(t), "Mont", 8, tw) for t in tips]
    bh = 46 + sum(len(l) * 11 + 6 for l in lines) + 6
    c.setFillColor(SAND_L); c.setStrokeColor(SAND); c.setLineWidth(0.8)
    c.roundRect(M, y - bh, W - 2 * M, bh, 10, stroke=1, fill=1)
    spaced(title, M + 18, y - 24, "MontSB", 7, 2, TEAL, "l")
    ty = y - 46
    for ls in lines:
        c.setFillColor(TEAL); c.circle(M + 22, ty + 2.6, 2, stroke=0, fill=1)
        c.setFillColor(NAVY); c.setFont("Mont", 8)
        for ln in ls: c.drawString(M + 32, ty, ln); ty -= 11
        ty -= 6
    return y - bh

def tips_h(tips):
    tw = W - 2 * M - 50
    return 46 + sum(len(simpleSplit(safe(t), "Mont", 8, tw)) * 11 + 6 for t in tips) + 6

# ---------------------------------------------------------------- capa
def cover():
    c.setFillColor(CREAM); c.rect(0, 0, W, H, stroke=0, fill=1)
    from PIL import Image
    lw = 118; iw, ih = Image.open(os.path.join(BASE, "logo_full.png")).size; lh = lw * ih / iw
    c.drawImage(os.path.join(BASE, "logo_full.png"), W / 2 - lw / 2, H - 62 - lh, lw, lh, mask="auto")
    y = H - 62 - lh - 58
    c.setStrokeColor(TEAL); c.setLineWidth(0.8)
    c.line(W / 2 - 120, y + 3, W / 2 - 78, y + 3); c.line(W / 2 + 78, y + 3, W / 2 + 120, y + 3)
    spaced("ROTEIRO DE VIAGEM", W / 2, y, "MontSB", 8.5, 2.6, TEAL)
    dest = D["destinos"]
    if len(dest) == 2:
        c.setFillColor(NAVY); c.setFont("PlayB", 64); c.drawCentredString(W / 2, y - 78, dest[0])
        c.setFont("PlayI", 40); c.setFillColor(TEAL); c.drawCentredString(W / 2, y - 122, "&")
        c.setFont("PlayB", 64); c.setFillColor(NAVY); c.drawCentredString(W / 2, y - 178, dest[1])
    else:
        txt = dest[0] if len(dest) == 1 else ", ".join(dest[:-1]) + " & " + dest[-1]
        fs = 64
        while sw(txt, "PlayB", fs) > W - 2 * M and fs > 30: fs -= 2
        lines = simpleSplit(txt, "PlayB", fs, W - 2 * M)
        c.setFillColor(NAVY); c.setFont("PlayB", fs)
        yy = y - 100 if len(lines) == 1 else y - 78
        for ln in lines[:3]: c.drawCentredString(W / 2, yy, ln); yy -= fs + 6
    yA = y - 212
    c.setStrokeColor(SKY); c.setLineWidth(1.1); c.setDash(3, 4)
    p = c.beginPath(); p.moveTo(W / 2 - 150, yA); p.curveTo(W / 2 - 60, yA - 22, W / 2 + 60, yA - 22, W / 2 + 138, yA - 4)
    c.drawPath(p, stroke=1, fill=0); c.setDash()
    c.setFillColor(TEAL); c.circle(W / 2 - 150, yA, 3.2, stroke=0, fill=1)
    plane(W / 2 + 150, yA + 1, 0.95, 14)
    yD = yA - 46; txt = D["periodo"].upper()
    tw = sum(sw(ch, "MontM", 8) for ch in txt) + 1.8 * (len(txt) - 1)
    c.setStrokeColor(NAVY); c.setLineWidth(0.7); c.roundRect(W / 2 - tw / 2 - 16, yD - 8, tw + 32, 22, 11, stroke=1, fill=0)
    spaced(txt, W / 2, yD - 0.5, "MontM", 8, 1.8, NAVY)
    yN = yD - 56
    spaced("PREPARADO ESPECIALMENTE PARA", W / 2, yN, "Mont", 7.5, 2.2, MUTED)
    vs = D["viajantes"]; yy = yN - 32
    for i, v in enumerate(vs):
        if i > 0:
            c.setFont("PlayI", 13); c.setFillColor(TEAL); c.drawCentredString(W / 2, yy + 12, "&"); yy -= 12
        c.setFillColor(NAVY); c.setFont("PlayI", 21 if len(vs) <= 2 else 16); c.drawCentredString(W / 2, yy, v)
        yy -= 32 if len(vs) <= 2 else 24
    def ridge(pts, color):
        c.setFillColor(color); p = c.beginPath(); p.moveTo(0, 0); p.lineTo(*pts[0])
        for a in pts[1:]: p.lineTo(*a)
        p.lineTo(W, 0); p.close(); c.drawPath(p, stroke=0, fill=1)
    ridge([(0, 120), (70, 165), (120, 140), (205, 215), (270, 160), (330, 190), (400, 135), (470, 180), (540, 150), (W, 175)], HexColor("#BFD9D5"))
    ridge([(0, 90), (60, 120), (140, 95), (230, 175), (300, 110), (380, 150), (455, 100), (520, 140), (W, 115)], TEAL)
    ridge([(0, 55), (90, 85), (165, 62), (250, 128), (330, 70), (420, 105), (500, 62), (W, 80)], NAVY)
    c.setFillColor(CREAM); p = c.beginPath(); p.moveTo(250, 128); p.lineTo(236, 112); p.lineTo(243, 114); p.lineTo(249, 106); p.lineTo(255, 113); p.lineTo(264, 111); p.close(); c.drawPath(p, stroke=0, fill=1)
    c.setFillColor(SAND); p = c.beginPath()
    p.moveTo(200, 0); p.curveTo(250, 25, 330, 30, 300, 55); p.curveTo(285, 68, 255, 75, 262, 92)
    p.lineTo(266, 92); p.curveTo(268, 80, 300, 72, 318, 58); p.curveTo(360, 30, 330, 10, 300, 0); p.close(); c.drawPath(p, stroke=0, fill=1)
    c.setStrokeColor(white); c.setLineWidth(1); c.setDash(4, 4)
    p = c.beginPath(); p.moveTo(250, 0); p.curveTo(290, 18, 335, 25, 308, 56); p.curveTo(293, 70, 268, 78, 264, 90); c.drawPath(p, stroke=1, fill=0); c.setDash()
    c.showPage()

# ---------------------------------------------------------------- moldura das páginas internas
def page_frame(num, label, title=None, subtitle=None):
    """Cabeçalho/rodapé. Com title=None é página de continuação (conteúdo começa em H-104)."""
    page_no[0] += 1
    c.setFillColor(CREAM); c.rect(0, 0, W, H, stroke=0, fill=1)
    c.drawImage(os.path.join(BASE, "logo_symbol.png"), M, H - 70, 30, 30, mask="auto")
    spaced(D["titulo_curto"].upper(), M + 40, H - 52, "MontSB", 7, 2, NAVY, "l")
    spaced(D["viajantes_curto"].upper(), W - M, H - 52, "Mont", 7, 2, MUTED, "r")
    c.setStrokeColor(LINE); c.setLineWidth(0.8); c.line(M, H - 82, W - M, H - 82)
    if title is not None:
        spaced(f"{num}  ·  {label}", M, H - 122, "MontSB", 8, 2.4, TEAL, "l")
        c.setFillColor(NAVY); c.setFont("PlayB", 34); c.drawString(M, H - 160, safe(title))
        if subtitle: c.setFillColor(MUTED); c.setFont("Mont", 9.5); c.drawString(M, H - 180, safe(subtitle))
    c.setStrokeColor(LINE); c.setLineWidth(0.8); c.line(M, 46, W - M, 46)
    spaced(D["agencia"].upper(), M, 30, "MontSB", 6.5, 2, NAVY, "l")
    c.setFont("Mont", 7.5); c.setFillColor(MUTED); c.drawRightString(W - M, 30, f"{page_no[0]:02d}")
    return H - 208 if title is not None else H - 104

# ---------------------------------------------------------------- cartão de voo / trem
CARD_H = 196
def transport_card(y, t):
    """t: dict com tag, data, empresa, origem{codigo,cidade,local}, destino{...},
    saida, chegada, duracao, chegada_nota?, colunas[[rotulo,valor]x4], cor?, trem?"""
    h = CARD_H; x = M; w = W - 2 * M
    train = t.get("trem", False)
    tagc = cor(t.get("cor"), TEAL if train else NAVY)
    big = 28 if train else 34; inset = 170 if train else 128
    c.setFillColor(white); c.setStrokeColor(LINE); c.setLineWidth(0.8)
    c.roundRect(x, y - h, w, h, 10, stroke=1, fill=1)
    c.saveState(); p = c.beginPath(); p.roundRect(x, y - h, w, h, 10); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(tagc); c.rect(x, y - h, 5, h, stroke=0, fill=1); c.restoreState()
    pw = pill(x + 22, y - 34, t["tag"], tagc, white)
    c.setFillColor(NAVY); c.setFont("MontSB", 10); c.drawString(x + 22 + pw + 12, y - 29, safe(t["data"]))
    c.setFont("MontSB", 9); c.drawRightString(x + w - 22, y - 29, safe(t["empresa"]))
    cy = y - 92
    for (cx, e, tm, al) in [(x + 22, t["origem"], t["saida"], "l"), (x + w - 22, t["destino"], t["chegada"], "r")]:
        dr = c.drawString if al == "l" else c.drawRightString
        c.setFillColor(NAVY); c.setFont("PlayB", big); dr(cx, cy, safe(e["codigo"]))
        c.setFont("MontB", 15); dr(cx, cy - 24, tm)
        c.setFont("MontM", 8.5); dr(cx, cy - 40, safe(e["cidade"]))
        c.setFont("Mont", 7.5); c.setFillColor(MUTED); dr(cx, cy - 52, safe(e.get("local", "")))
    if t.get("chegada_nota"):
        tw = sw(t["chegada"], "MontB", 15)
        pill(x + w - 22 - tw - 60, cy - 27.5, t["chegada_nota"], SAND, NAVY, size=6.5, sp=0.8, pad=6, h=14)
    lx1 = x + inset; lx2 = x + w - inset; ly = cy + 10
    c.setStrokeColor(SKY); c.setLineWidth(1); c.setDash(3, 3); c.line(lx1, ly, lx2, ly); c.setDash()
    c.setFillColor(TEAL); c.circle(lx1, ly, 2.6, stroke=0, fill=1); c.circle(lx2, ly, 2.6, stroke=0, fill=1)
    c.setFillColor(white); c.rect((lx1 + lx2) / 2 - 14, ly - 9, 28, 18, stroke=0, fill=1)
    (train_icon if train else plane)((lx1 + lx2) / 2, ly, 0.9, 0)
    c.setFont("MontSB", 7.5); c.setFillColor(NAVY)
    c.drawCentredString((lx1 + lx2) / 2, ly - 22, t.get("tipo", "TREM DIRETO" if train else "VOO DIRETO"))
    c.setFont("Mont", 8); c.setFillColor(MUTED)
    if t.get("duracao"): c.drawCentredString((lx1 + lx2) / 2, ly - 34, f"duração aprox. {t['duracao']}")
    by = y - h + 14
    c.setStrokeColor(LINE); c.line(x + 22, by + 22, x + w - 22, by + 22)
    cw = (w - 44) / 4
    for i, (k, v) in enumerate(t["colunas"][:4]):
        spaced(k.upper(), x + 22 + i * cw, by + 8, "MontSB", 6, 1.4, MUTED, "l")
        c.setFont("MontSB", 8.5); c.setFillColor(NAVY); c.drawString(x + 22 + i * cw, by - 4, safe(v))
    return y - h

def transport_section(sec, num, label):
    """sec: {titulo, subtitulo, cartoes[], dicas_titulo?, dicas[]?}"""
    y = page_frame(num, label, sec["titulo"], sec.get("subtitulo"))
    for i, t in enumerate(sec["cartoes"]):
        if y - CARD_H < 62:
            c.showPage(); y = page_frame(num, label)
        y = transport_card(y, t) - 14
    if sec.get("dicas"):
        y -= 4
        if y - tips_h(sec["dicas"]) < 52:
            c.showPage(); y = page_frame(num, label)
        tips_box(y, sec.get("dicas_titulo", "DICAS"), sec["dicas"])
    c.showPage()

# ---------------------------------------------------------------- hotéis
HOTEL_H = 180
def hotel_card(y, ho):
    h = HOTEL_H; x = M; w = W - 2 * M; tagc = cor(ho.get("cor"))
    c.setFillColor(white); c.setStrokeColor(LINE); c.setLineWidth(0.8)
    c.roundRect(x, y - h, w, h, 10, stroke=1, fill=1)
    c.saveState(); p = c.beginPath(); p.roundRect(x, y - h, w, h, 10); c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(tagc); c.rect(x, y - h, 5, h, stroke=0, fill=1); c.restoreState()
    pill(x + 22, y - 34, ho["tag"], tagc, white)
    c.setFont("MontSB", 8.5); c.setFillColor(MUTED); c.drawRightString(x + w - 22, y - 29, safe(ho["reserva"]))
    maxw = w - 44 - 2 * 86 - 30; fs = 19
    c.setFillColor(NAVY); c.setFont("PlayB", fs); yy = y - 64
    for ln in simpleSplit(safe(ho["nome"]), "PlayB", fs, maxw): c.drawString(x + 22, yy, ln); yy -= fs + 3
    yy -= 2
    c.setFont("MontM", 8.5); c.drawString(x + 22, yy, safe(ho["endereco"])); yy -= 14
    c.setFont("Mont", 8); c.setFillColor(MUTED)
    for e in ho.get("extras", []): c.drawString(x + 22, yy, safe(e)); yy -= 12
    bw = 86; bx = x + w - 22 - 2 * bw - 10; by = y - 124
    for i, (lab, k) in enumerate([("CHECK-IN", "checkin"), ("CHECK-OUT", "checkout")]):
        day, wd, tm = ho[k]; xx = bx + i * (bw + 10)
        c.setFillColor(TEAL_L if i == 0 else SAND_L); c.roundRect(xx, by, bw, 76, 8, stroke=0, fill=1)
        spaced(lab, xx + bw / 2, by + 60, "MontSB", 6, 1.4, TEAL, "c")
        c.setFillColor(NAVY); c.setFont("PlayB", 22); c.drawCentredString(xx + bw / 2, by + 33, day)
        c.setFont("MontM", 7.5); c.drawCentredString(xx + bw / 2, by + 20, wd)
        c.setFont("Mont", 7); c.setFillColor(MUTED); c.drawCentredString(xx + bw / 2, by + 9, tm)
    yb = y - h + 14
    c.setStrokeColor(LINE); c.line(x + 22, yb + 22, x + w - 22, yb + 22)
    fr = [0.28, 0.27, 0.15, 0.30]; xx = x + 22
    for (k, v), f in zip(ho["colunas"][:4], fr):
        spaced(k.upper(), xx, yb + 8, "MontSB", 6, 1.4, MUTED, "l")
        c.setFont("MontSB", 8); c.setFillColor(NAVY); c.drawString(xx, yb - 4, safe(v))
        xx += (w - 44) * f
    return y - h

def hotels_section(num):
    y = page_frame(num, "HOSPEDAGEM", "Hotéis", "Onde vocês vão se hospedar em cada cidade, com datas e dados da reserva.")
    for ho in D["hoteis"]:
        if y - HOTEL_H < 62:
            c.showPage(); y = page_frame(num, "HOSPEDAGEM")
        y = hotel_card(y, ho) - 12
    c.showPage()

# ---------------------------------------------------------------- roteiro dia a dia
TW = W - 2 * M - 94 - 18
def _badge(b):
    """b pode ser: {'tipo':'getyourguide','codigo':..,'pin':..} | {'tipo':'drive','texto':..}
    | {'tipo':'atencao','texto':..} | {'tipo':'info','titulo':..,'texto':..}"""
    return b
def item_h(it):
    h = len(simpleSplit(safe(it["titulo"]), "MontSB", 9.5, TW)) * 12
    if it.get("texto"): h += 2 + len(simpleSplit(safe(it["texto"]), "Mont", 8, TW)) * 11
    if it.get("ingresso"): h += 38
    return h + 10
def day_h(day): return 92 + sum(item_h(i) for i in day["itens"]) + 6

def day_block(y, day):
    x = M; w = W - 2 * M; h = day_h(day); dc = cor(day.get("cor"))
    c.setFillColor(white); c.setStrokeColor(LINE); c.setLineWidth(0.8); c.roundRect(x, y - h, w, h, 10, stroke=1, fill=1)
    bx = x + 18; by = y - 70
    c.setFillColor(dc); c.roundRect(bx, by, 52, 52, 8, stroke=0, fill=1)
    c.setFillColor(white); c.setFont("PlayB", 22); c.drawCentredString(bx + 26, by + 24, day["dia"])
    spaced(day.get("mes", "NOV").upper(), bx + 26, by + 11, "MontSB", 6.5, 1.6, HexColor("#BFD9D5"))
    hx = x + 84
    spaced(day["cidade"].upper() + "  ·  " + SEMANA.get(day["semana"].upper(), day["semana"].upper()), hx, y - 34, "MontSB", 6.8, 1.8, TEAL, "l")
    c.setFillColor(NAVY); c.setFont("PlayB", 19); c.drawString(hx, y - 58, safe(day["titulo"]))
    c.setStrokeColor(LINE); c.line(x + 18, y - 82, x + w - 18, y - 82)
    tx = x + 94; yy = y - 100; ys = []
    for it in day["itens"]:
        ys.append(yy + 3)
        c.setFont("MontB", 8.5); c.setFillColor(TEAL); c.drawRightString(x + 66, yy, it["hora"])
        c.setFillColor(NAVY); c.setFont("MontSB", 9.5)
        for ln in simpleSplit(safe(it["titulo"]), "MontSB", 9.5, TW): c.drawString(tx, yy, ln); yy -= 12
        if it.get("texto"):
            yy -= 2; c.setFont("Mont", 8); c.setFillColor(MUTED)
            for ln in simpleSplit(safe(it["texto"]), "Mont", 8, TW): c.drawString(tx, yy, ln); yy -= 11
        b = it.get("ingresso")
        if b:
            yy -= 4; tp = b.get("tipo", "info")
            bg, st, lab, lc = {
                "getyourguide": (SAND_L, SAND, "INGRESSO NO GETYOURGUIDE", GYG),
                "drive": (TEAL_L, HexColor("#BFD9D5"), "INGRESSO NO DRIVE DA VIAGEM", TEAL),
                "atencao": (SAND_L, SAND, "ATENÇÃO", WARN),
            }.get(tp, (TEAL_L, HexColor("#BFD9D5"), b.get("titulo", "INGRESSO").upper(), TEAL))
            c.setFillColor(bg); c.setStrokeColor(st); c.roundRect(tx, yy - 26, TW, 30, 6, stroke=1, fill=1)
            spaced(lab, tx + 12, yy - 7, "MontB", 6.5, 1.4, lc, "l")
            c.setFont("Mont", 8); c.setFillColor(NAVY)
            if tp == "getyourguide":
                c.drawString(tx + 12, yy - 19, "Código da reserva: "); w1 = sw("Código da reserva: ", "Mont", 8)
                c.setFont("MontSB", 8); c.drawString(tx + 12 + w1, yy - 19, b["codigo"]); w2 = w1 + sw(b["codigo"], "MontSB", 8)
                if b.get("pin"):
                    c.setFont("Mont", 8); c.drawString(tx + 26 + w2, yy - 19, "PIN: ")
                    c.setFont("MontSB", 8); c.drawString(tx + 26 + w2 + sw("PIN: ", "Mont", 8), yy - 19, b["pin"])
            else:
                c.drawString(tx + 12, yy - 19, safe(b.get("texto", "")))
            yy -= 34
        yy -= 10
    c.setStrokeColor(HexColor("#CFE3E0")); c.setLineWidth(1.2); c.line(x + 78, ys[0], x + 78, ys[-1])
    for yv in ys:
        c.setFillColor(white); c.circle(x + 78, yv, 4, stroke=0, fill=1)
        c.setFillColor(TEAL); c.circle(x + 78, yv, 3, stroke=0, fill=1)
    return y - h

def itinerary_section(num):
    y = None
    for day in D["dias"]:
        h = day_h(day)
        if y is None or y - h < 62:
            if y is not None: c.showPage()
            y = page_frame(num, "ROTEIRO", "Dia a dia", "A programação de cada dia, com horários sugeridos e os passeios já reservados.") if y is None else page_frame(num, "ROTEIRO")
        y = day_block(y, day) - 12
    c.showPage()

# ---------------------------------------------------------------- resumão
def summary_section(num):
    y = page_frame(num, "RESUMO", "Resumão da viagem", f"Os {len(D['dias'])} dias em uma página: cidades, destaques e horários principais.")
    cc = {k: cor(v) for k, v in D.get("cores_cidades", {}).items()}
    rows = D["dias"]; x = M; w = W - 2 * M
    rh = min(25, max(18, (y - 300) / max(len(rows), 1)))
    c.setFillColor(white); c.setStrokeColor(LINE); c.setLineWidth(0.8)
    c.roundRect(x, y - rh * len(rows) - 8, w, rh * len(rows) + 8, 10, stroke=1, fill=1)
    yy = y - 4
    for i, d in enumerate(rows):
        if i % 2 == 1: c.setFillColor(SAND_L); c.rect(x + 1, yy - rh, w - 2, rh, stroke=0, fill=1)
        base = yy - rh / 2 - 3
        c.setFillColor(NAVY); c.setFont("PlayB", 13); c.drawString(x + 16, base - 1, d["dia"])
        c.setFont("MontSB", 6.5); c.setFillColor(MUTED); c.drawString(x + 38, base, d["semana"].upper() + " · " + d.get("mes", "NOV").upper())
        rota = d.get("rota_resumo", d["cidade"].title())
        dest = rota.replace("→", "–").split("–")[-1].strip()
        c.setFillColor(cc.get(dest, NAVY)); c.circle(x + 98, base + 2.5, 3, stroke=0, fill=1)
        c.setFont("MontSB", 8); c.setFillColor(NAVY); c.drawString(x + 106, base, safe(rota))
        c.setFont("Mont", 8); c.setFillColor(HexColor("#3E4466")); c.drawString(x + 200, base, safe(d.get("resumo", d["titulo"])))
        yy -= rh
    y = yy - 22
    hs = D.get("resumo_hoteis")
    if hs:
        spaced("HOSPEDAGEM", M, y, "MontSB", 7, 2, TEAL, "l")
        cw = (W - 2 * M) / 2; yy = y - 18
        for i, (cty, n, dt) in enumerate(hs):
            xx = M + (i % 2) * cw; yv = yy - (i // 2) * 30
            c.setFillColor(cc.get(cty, NAVY)); c.circle(xx + 3, yv + 2.5, 3, stroke=0, fill=1)
            c.setFont("MontSB", 8); c.setFillColor(NAVY); c.drawString(xx + 12, yv, f"{cty} · {dt}")
            c.setFont("Mont", 7.8); c.setFillColor(MUTED); c.drawString(xx + 12, yv - 11, safe(n))
        y = yy - ((len(hs) + 1) // 2 - 1) * 30 - 34 - 30
    bh = max(70, min(116, y - 62))
    c.setFillColor(NAVY); c.roundRect(M, 62, W - 2 * M, bh, 10, stroke=0, fill=1)
    c.drawImage(os.path.join(BASE, "logo_symbol.png"), M + 18, 62 + bh / 2 - 20, 40, 40, mask="auto")
    c.setFillColor(white); c.setFont("PlayI", 20); c.drawString(M + 72, 62 + bh / 2 + 2, safe(D.get("despedida", "Boa viagem!")))
    c.setFont("Mont", 8); c.setFillColor(HexColor("#BFD9D5"))
    c.drawString(M + 72, 62 + bh / 2 - 14, f"Com carinho, {D['agencia']}.")
    c.showPage()

# ---------------------------------------------------------------- main
def main(json_input, out):
    global c, D, page_no
    page_no = [1]
    if isinstance(json_input, dict):
        D = json_input
    elif isinstance(json_input, str):
        D = json.load(open(json_input, encoding="utf-8"))
    else:
        raise ValueError("json_input must be a dict or file path")
    c = canvas.Canvas(out, pagesize=A4)
    c.setTitle(f"{D.get('titulo_curto', 'Roteiro')} — Roteiro de Viagem")
    c.setAuthor(D.get("agencia", "Agência Rarefeito"))
    cover()
    n = 1
    for sec in D.get("secoes_transporte", []):
        transport_section(sec, f"{sec.get('numero', n):02d}" if isinstance(sec.get('numero', n), int) else sec["numero"], sec.get("rotulo", "VOOS"))
        if sec.get("nova_secao_depois", True): n += 1
    if D.get("hoteis"): hotels_section(f"{n:02d}"); n += 1
    if D.get("dias"): itinerary_section(f"{n:02d}"); n += 1
    if D.get("dias"): summary_section(f"{n:02d}")
    c.save()
    print("PDF gerado:", out)
    return out

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "Roteiro.pdf")
