import json, math, os, random, sys
from multiprocessing import Pool
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
TL = json.load(open("timeline.json"))
TOTAL, SCENES = TL["total"], TL["scenes"]

CREAM = (246, 241, 231)
INK = (20, 20, 20)
RED = (229, 57, 43)
BLUE = (0, 88, 163)
YELLOW = (255, 219, 0)
GREY = (120, 115, 105)
CARD = (255, 255, 255)
SHADOW = (227, 219, 204)
TEAL = (18, 140, 126)

FDIR = "fonts/"
_fc = {}
def F(name, size, var=None):
    key = (name, size, var)
    if key not in _fc:
        size = max(1, int(size))
        f = ImageFont.truetype(FDIR + name, size)
        if var:
            try: f.set_variation_by_axes(var)
            except Exception: pass
        _fc[key] = f
    return _fc[key]
def ANTON(s): return F("Anton-Regular.ttf", s)
def LORA(s, w=600): return F("Lora-Italic[wght].ttf", s, (w,))
def MONO(s, b=False): return F("SpaceMono-Bold.ttf" if b else "SpaceMono-Regular.ttf", s)

def clamp01(x): return max(0.0, min(1.0, x))
def ease_out_back(t):
    t = clamp01(t); c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2
def ease_out(t):
    t = clamp01(t); return 1 - (1 - t) ** 3
def pop(t0, t, dur=0.4):
    return ease_out_back((t - t0) / dur)

def rr(d, box, r, fill=None, outline=None, width=1):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)

def shadow_card(d, box, r=28, fill=CARD, outline=INK, width=7):
    x0, y0, x1, y1 = box
    rr(d, (x0 + 10, y0 + 14, x1 + 10, y1 + 14), r, fill=SHADOW)
    rr(d, box, r, fill=fill, outline=outline, width=width)

def tw(d, xy, text, font, fill, anchor="la"):
    d.text(xy, text, font=font, fill=fill, anchor=anchor)

def sparkle(d, x, y, r, a, color=RED):
    if a <= 0.05: return
    col = tuple(int(c * a + 246 * (1 - a) * 0) for c in color) if False else color
    d.line((x - r, y, x + r, y), fill=col, width=max(2, int(r * 0.4)))
    d.line((x, y - r, x, y + r), fill=col, width=max(2, int(r * 0.4)))

def sparkles(d, t, n, x0, y0, x1, y1, seed=1, color=RED):
    rnd = random.Random(seed)
    for i in range(n):
        ph = rnd.random()
        a = 0.5 + 0.5 * math.sin(2 * math.pi * (t * 0.9 + ph))
        x = rnd.uniform(x0, x1) + 12 * math.sin(t * 1.1 + ph * 9)
        y = rnd.uniform(y0, y1) + 10 * math.cos(t * 0.9 + ph * 7)
        sparkle(d, x, y, rnd.uniform(4, 11) * (0.4 + 0.6 * a), a, color)

def chip(d, cx, cy, text, font, fg, bg, pad=22, r=16, outline=INK, width=4, scale=1.0):
    if scale <= 0.02: return
    bb = d.textbbox((0, 0), text, font=font)
    w, h = bb[2] - bb[0], bb[3] - bb[1]
    w, h = int(w * scale), int(h * scale)
    box = (int(cx - w / 2 - pad), int(cy - h / 2 - pad * 0.7), int(cx + w / 2 + pad), int(cy + h / 2 + pad * 0.7))
    if scale < 0.98:
        cxm, cym = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        box = tuple(int(cxm + (v - cxm) * scale) for v in box)
    rr(d, box, r, fill=bg, outline=outline, width=width)
    d.text((cx, cy - bb[1] * scale - (h * (1 - scale)) / 2), text, font=font if scale > 0.98 else font, fill=fg, anchor="mm")

def arrow(d, x, y, size, color, direction=1):
    s = size
    pts = [(x - s * 0.5 * direction, y - s * 0.5), (x + s * 0.2 * direction, y),
           (x - s * 0.5 * direction, y + s * 0.5)]
    d.line(pts, fill=color, width=int(s * 0.28), joint="curve")

def avatar(d, t, mode="talk"):
    S = 0.72
    bx, by = 895, 1985
    bob = math.sin(t * 3.1) * 6
    hy = 1775 + bob
    k = 0.72
    d.ellipse((bx - 52*k, hy - 118*k, bx + 52*k, hy - 14*k), fill=(242, 201, 160), outline=INK, width=6)
    rr(d, (bx - 66*k, hy - 150*k, bx + 66*k, hy - 96*k), 26, fill=RED, outline=INK, width=6)
    d.ellipse((bx - 26*k, hy - 74*k, bx - 10*k, hy - 58*k), fill=INK)
    d.ellipse((bx + 10*k, hy - 74*k, bx + 26*k, hy - 58*k), fill=INK)
    d.arc((bx - 22*k, hy - 52*k, bx + 22*k, hy - 24*k), 20, 160, fill=INK, width=6)
    rr(d, (bx - 74*k, hy - 10*k, bx + 74*k, hy + 210*k), 40, fill=BLUE, outline=INK, width=6)
    armL = -35 + (18 * math.sin(t * 4.2) if mode == "talk" else -70)
    armR = 35 + (18 * math.sin(t * 4.2 + 1.1) if mode == "talk" else 70)
    for side, ang in ((-1, armL), (1, armR)):
        a = math.radians(ang if side < 0 else -ang)
        x0, y0 = bx + side * 66*k, hy + 50*k
        x1, y1 = x0 + side * 95*k * math.cos(a), y0 - 95*k * math.sin(a) - (60*k if mode == "up" else 0)
        d.line((x0, y0, x1, y1), fill=BLUE, width=26)
        d.ellipse((x1 - 17*k, y1 - 17*k, x1 + 17*k, y1 + 17*k), fill=(242, 201, 160), outline=INK, width=5)

def kw_words(scene):
    kws = [w.strip(".,:!?").lower() for w in scene["kw"].split()]
    out = []
    for wd in scene["words"]:
        wtxt = wd["text"].strip(".,:!?").lower()
        out.append(wtxt in kws or (kws and wtxt.startswith(kws[0][:5])))
    return out

def subtitle(d, t, scene):
    words, kwm = scene["words"], kw_words(scene)
    s0, s1 = scene["start"], scene["end"]
    if not (s0 - 0.05 <= t <= s1 + 0.15): return
    fade = 1.0
    if t > s1 - 0.15: fade = clamp01((s1 + 0.15 - t) / 0.3)
    font = ANTON(58)
    maxw = 880
    rows, cur, curw = [], [], 0
    space_w = d.textlength(" ", font=font)
    for wd in words:
        wlen = d.textlength(wd["text"], font=font)
        if cur and curw + wlen > maxw:
            rows.append(cur); cur, curw = [], 0
        cur.append((wd, wlen)); curw += wlen + space_w
    if cur: rows.append(cur)
    lh = 74
    y0 = 1560 - (len(rows) - 1) * lh / 2
    for ri, row in enumerate(rows):
        tw_ = sum(w for _, w in row) + space_w * (len(row) - 1)
        x = (W - tw_) / 2; y = y0 + ri * lh
        for wd, wlen in row:
            wt = s0 + wd["offset"]
            p = pop(wt, t, 0.28)
            if p > 0.02:
                col = RED if kwm[words.index(wd)] else INK
                s = min(1.08, p)
                f = ANTON(int(56 * s))
                d.text((x, y), wd["text"], font=f, fill=col, anchor="ls")
            x += wlen + space_w

def hud(d, t, idx, label):
    d.rectangle((0, 0, W, 10), fill=CREAM)
    d.rectangle((0, 0, int(W * t / TOTAL), 10), fill=RED)
    tw(d, (70, 60), f"// 0{idx} · {label}", MONO(30, True), GREY)
    tw(d, (W - 70, 62), f"{int(t)//60:02d}:{int(t)%60:02d}", MONO(30), GREY, anchor="ra")
    d.line((70, 120, W - 70, 120), fill=(225, 216, 200), width=3)

def counter(d, cx, cy, val, font, fill, suffix="", dec=0):
    txt = f"{val:.{dec}f}{suffix}"
    d.text((cx, cy), txt, font=font, fill=fill, anchor="mm")

# ---------- SCENES ----------
def s1(d, p, t, sc):
    tw(d, (W/2, 300), "LE LABYRINTHE EST VOLONTAIRE", MONO(34, True), GREY, anchor="mm")
    local = t - sc["start"]
    c = ease_out_back(clamp01((local - 0.08) / 0.45))
    slam = 1 + 0.7 * (1 - ease_out(clamp01((local - 0.15) / 0.7)))
    fs = int(230 * min(1.3, c) * slam * (1 + 0.03 * math.sin(t * 4)))
    tw(d, (W/2, 480), "IKEA", ANTON(fs), BLUE if p < 0.55 else INK, anchor="mm")
    bx0, bx1 = W/2-260, W/2-260+520*ease_out((p-0.35)/0.4)
    d.rectangle((bx0, 660, bx1, 686), fill=YELLOW)
    if bx1 > bx0 + 40:
        d.ellipse((bx1 - 26, 648, bx1 + 26, 700), fill=RED, outline=INK, width=5)
    pp = pop(0.45, p, 0.45)
    if pp > 0.02:
        jit = int(3 * math.sin(t * 27)) if pp > 0.9 else 0
        f = ANTON(int(120 * min(1.1, pp)))
        tw(d, (W/2 + jit, 800), "TE MANIPULE", f, RED, anchor="mm")
    pp2 = pop(0.7, p, 0.4)
    if pp2 > 0.02:
        tw(d, (W/2, 930), "( et c'est calculé )", LORA(58), INK, anchor="mm")
    box = (140, 1040, 940, 1400)
    g = pop(0.5, p, 0.5)
    if g > 0.02:
        shadow_card(d, box, r=32)
        cx = W/2
        for i, (lab, col) in enumerate([("1 ENTRÉE", RED), ("1 CHEMIN", INK), ("1 SORTIE", TEAL)]):
            xx = 210 + i * 240
            chip(d, xx, 1140, lab, MONO(30, True), CARD if col != YELLOW else INK, col, scale=g)
        d.line((230, 1250, W/2, 1250), fill=INK, width=8)
        d.ellipse((W/2-14*g, 1236, W/2+14*g, 1264), fill=RED)
        tw(d, (W/2, 1330), "tu ne peux pas couper par le milieu", LORA(44), GREY, anchor="mm")
    sparkles(d, t, 14, 90, 240, 990, 990, seed=11)

def path_points():
    pts = [(200, 1330), (420, 1180), (640, 1330), (860, 1180), (880, 1060)]
    out = []
    for i in range(len(pts) - 1):
        x0, y0 = pts[i]; x1, y1 = pts[i + 1]
        for k in range(12):
            u = k / 11
            out.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * u))
    return out

def s2(d, p, t, sc):
    shadow_card(d, (110, 330, 970, 700), r=36)
    tw(d, (W/2, 420), "PARCOURS MOYEN", MONO(36, True), GREY, anchor="mm")
    km = 2.0 * ease_out(p)
    kp = 1 + (0.025 * math.sin(t * 5) if p > 0.85 else 0)
    counter(d, W/2, 560, km, ANTON(int(150 * kp)), INK, suffix=" KM", dec=1)
    shadow_card(d, (110, 760, 970, 1330), r=36)
    pts = path_points()
    n = int(len(pts) * clamp01(p * 1.15))
    if n > 1:
        d.line(pts[:n], fill=INK, width=16, joint="curve")
        ph = int((t * 8) % 14)
        for i in range(ph, n, 14):
            x, y = pts[i]
            d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=CREAM)
    if n > 0:
        x, y = pts[n - 1]
        wob = int(18 * math.sin(t * 2.4))
        d.ellipse((x - 22 + wob, y - 22 - abs(wob), x + 22 + wob, y + 22 - abs(wob)), fill=RED, outline=INK, width=5)
    for i, lab in enumerate(["ENTRÉE", "SHOWROOM", "CAISSES"]):
        chip(d, 250 + i * 290, 1250, lab, MONO(28, True), CREAM, INK)
    tw(d, (W/2, 1410), "à pied, dans un seul sens", LORA(46), GREY, anchor="mm")
    sparkles(d, t, 5, 120, 780, 960, 1400, seed=22, color=(247, 201, 72))

def s3(d, p, t, sc):
    shadow_card(d, (110, 340, 970, 1180), r=36)
    tw(d, (W/2, 430), "UN SEUL CHEMIN, FORCÉ", MONO(36, True), RED, anchor="mm")
    rings = [(215, 530, 865, 1130), (305, 620, 775, 1040), (395, 710, 685, 950)]
    for j, rg in enumerate(rings):
        lw = 12 + int(2 * math.sin(t * 3 + j))
        rr(d, rg, 60, outline=INK, width=lw)
        rr(d, (rg[0]+32, rg[1]+32, rg[2]-32, rg[3]-32), 42, outline=INK, width=7)
    blink = (math.sin(t * 6) > 0)
    if blink:
        d.polygon([(500, 1160), (580, 1160), (540, 1120)], fill=RED)
    d.line((540, 1180, 540, 1130), fill=INK, width=12)
    pr = 34 + 8 * math.sin(t * 3.5)
    d.ellipse((540 - pr, 832 - pr, 540 + pr, 832 + pr), fill=RED, outline=INK, width=5)
    oa = t * 2.0
    ox, oy = 540 + 285 * math.cos(oa), 830 + 165 * math.sin(oa)
    d.ellipse((ox - 15, oy - 15, ox + 15, oy + 15), fill=YELLOW, outline=INK, width=4)
    tw(d, (W/2, 915), "(rayon du milieu)", MONO(26), GREY, anchor="mm")
    tw(d, (W/2, 1260), "impossible d'aller droit au rayon", LORA(46), INK, anchor="mm")
    chip(d, W/2, 1360, "PAS DE RACCOURCI", MONO(32, True), CARD, TEAL)
    sparkles(d, t, 6, 120, 360, 960, 1160, seed=33)

def room_icon(d, x, y, s, i):
    col = [BLUE, TEAL, (247, 201, 72), RED][i % 4]
    rr(d, (x-s, y-s*0.7, x+s, y+s*0.7), 18, fill=CARD, outline=INK, width=6)
    if i == 0:
        rr(d, (x-s*0.6, y-s*0.15, x+s*0.6, y+s*0.45), 12, fill=col, outline=INK, width=4)
        rr(d, (x-s*0.6, y-s*0.5, x+s*0.6, y-s*0.05), 12, fill=col, outline=INK, width=4)
    elif i == 1:
        d.rectangle((x-s*0.55, y+s*0.3, x+s*0.55, y+s*0.45), fill=col, outline=INK, width=3)
        d.line((x, y-s*0.5, x, y+s*0.3), fill=INK, width=5)
        d.line((x-s*0.4, y-s*0.5, x, y-s*0.15), fill=INK, width=5)
    elif i == 2:
        d.rectangle((x-s*0.5, y-s*0.45, x+s*0.5, y+s*0.45), fill=col, outline=INK, width=4)
        for k in range(1, 3):
            d.line((x-s*0.5, y-s*0.45+k*s*0.3, x+s*0.5, y-s*0.45+k*s*0.3), fill=INK, width=3)
    else:
        rr(d, (x-s*0.45, y-s*0.35, x+s*0.45, y+s*0.2), 14, fill=col, outline=INK, width=4)
        d.ellipse((x-s*0.12, y+s*0.2, x+s*0.12, y+s*0.44), fill=INK)

def s4(d, p, t, sc):
    shadow_card(d, (110, 420, 970, 760), r=36)
    tw(d, (W/2, 520), "LES FLÈCHES DÉCIDENT", MONO(36, True), GREY, anchor="mm")
    tw(d, (W/2, 640), "tu suis, tu ne choisis pas", LORA(44), INK, anchor="mm")
    for k in range(3):
        ph = (t * 0.9 + k / 3) % 1
        x = 140 + ph * 760
        a = math.sin(math.pi * ph)
        arrow(d, x, 900, 90, tuple(int(INK[c]*a + CREAM[c]*(1-a)) for c in range(3)))
    labels = ["SALON", "CUISINE", "BUREAU", "CHAMBRE", "RANGEMENT"]
    for i, lab in enumerate(labels):
        pp = pop(0.25 + i * 0.13, p, 0.35)
        bob = int(7 * math.sin(t * 2.6 + i))
        room_icon(d, 190 + i * 178, 1120 + bob, 62, i)
        if pp > 0.05:
            tw(d, (190 + i * 178, 1240), lab, MONO(26, True), GREY, anchor="mm")
    shadow_card(d, (170, 1300, 910, 1440), r=30)
    tw(d, (W/2, 1370), "chaque visite = tout le showroom", LORA(48), RED, anchor="mm")
    sparkles(d, t, 5, 120, 800, 960, 1280, seed=44)

def s5(d, p, t, sc):
    sw = int(6 * math.sin(t * 1.8))
    shadow_card(d, (130 + sw, 400, 950 + sw, 1180), r=36)
    sy = 440 + int(((t * 130) % 640))
    d.rectangle((170 + sw, sy, 910 + sw, sy + 44), fill=(252, 246, 226))
    tw(d, (W/2 + sw, 490), "LES PIÈCES TÉMOINS", MONO(36, True), GREY, anchor="mm")
    room_icon(d, 540 + sw, 820, 190, 0)
    pp = pop(0.3, p, 0.4)
    if pp > 0.03:
        bx, by = 800 + sw, 640 + int(9 * math.sin(t * 2.2))
        s = min(1.0, pp)
        rr(d, (bx-40*s, by-40*s, bx+40*s, by+40*s), 20, fill=CARD, outline=INK, width=5)
        rr(d, (bx-16*s, by-14*s, bx+16*s, by+16*s), 10, fill=RED)
        d.polygon([(bx-18*s, by+40*s), (bx+18*s, by+40*s), (bx, by+62*s)], fill=CARD, outline=INK)
    tw(d, (W/2 + sw, 1260), "tu projettes ta vie dans chaque salon", LORA(50), INK, anchor="mm")
    qs = int(14 * math.sin(t * 1.5))
    qp = 1 + 0.04 * math.sin(t * 3.4) if p > 0.65 else 1.0
    tw(d, (W/2 + qs, 1350), "« ce sera chez moi »", LORA(int(48 * qp), 700), RED, anchor="mm")
    for i in range(3):
        pp = pop(0.6 + i * 0.1, p, 0.35)
        chip(d, 300 + i * 240, 1415 + int(8 * math.sin(t * 3 + i)), ["salon", "bureau", "chambre"][i], MONO(30, True), CREAM, INK, scale=pp)
    sparkles(d, t, 10, 150, 420, 930, 1160, seed=55, color=(0, 88, 163))

def s6(d, p, t, sc):
    shadow_card(d, (110, 400, 970, 900), r=36)
    sw = int(12 * math.sin(t * 1.6))
    cx, cy = 340 + sw, 650
    a0 = -90 + (t * 160) % 360
    d.pieslice((cx-118, cy-118, cx+118, cy+118), a0, a0 + 45, fill=(255, 228, 224))
    d.ellipse((cx-140, cy-140, cx+140, cy+140), outline=INK, width=10, fill=None)
    x1, y1 = cx + 110 * math.cos(math.radians(a0 + 22)), cy + 110 * math.sin(math.radians(a0 + 22))
    d.line((cx, cy, x1, y1), fill=RED, width=10)
    a1 = -90 + (t * 13) % 360
    x2, y2 = cx + 70 * math.cos(math.radians(a1)), cy + 70 * math.sin(math.radians(a1))
    d.line((cx, cy, x2, y2), fill=INK, width=8)
    bx, by = 720 - sw, 650
    rr(d, (bx-130, by-110, bx+130, by+110), 26, fill=(247, 201, 72), outline=INK, width=8)
    d.arc((bx-130, by-160, bx+130, by-20), 180, 360, fill=INK, width=8)
    n = int(ease_out(p) * 12)
    rnd = random.Random(7)
    for i in range(n):
        ix = bx - 104 + (i % 4) * 60 + rnd.randint(-6, 6)
        iy = by - 60 + (i // 4) * 58
        rr(d, (ix, iy, ix+44, iy+40), 8, fill=CARD, outline=INK, width=4)
    tw(d, (W/2, 990), "tu restes plus longtemps", LORA(48), INK, anchor="mm")
    pp = pop(0.45, p, 0.4)
    if pp > 0.03:
        tw(d, (W/2, 1120), "donc tu achètes plus", ANTON(int(92 * min(1.1, pp) * (1 + 0.02 * math.sin(t * 5)))), RED, anchor="mm")
    chip(d, W/2, 1270, "PANIER MOYEN ↑", MONO(32, True), CARD, TEAL)
    sparkles(d, t, 5, 120, 420, 960, 900, seed=66, color=(247, 201, 72))

def s7(d, p, t, sc):
    shadow_card(d, (140, 430, 940, 1000), r=40)
    cx, cy = 540, 730
    bb = math.sin(t * 2.6) * 20
    rr(d, (cx-260, cy-90+bb, cx+260, cy+60+bb), 60, fill=(222, 184, 135), outline=INK, width=8)
    rr(d, (cx-240, cy-45+bb, cx+240, cy+15+bb), 40, fill=RED, outline=INK, width=6)
    mst = [(cx-220+ (i%13)*36, cy-60+bb + (16 if (i//13 + int(t*2))%2 else -8)) for i in range(26)]
    d.line(mst, fill=YELLOW, width=10, joint="curve")
    pp = pop(0.35, p, 0.45)
    if pp > 0.03:
        tag = (620, 940, 900, 1120)
        off = math.sin(t * 3.4) * 10 * pp
        rr(d, (tag[0], tag[1] + off, tag[2], tag[3] + off), 26, fill=YELLOW, outline=INK, width=7)
        d.polygon([(tag[0] + 10, tag[1] + off + 30), (tag[0] - 46, tag[1] + off + 90), (tag[0] + 10, tag[1] + off + 150)], fill=YELLOW, outline=None)
        tw(d, ((tag[0] + tag[2]) / 2, (tag[1] + tag[3]) / 2 - 6 + off), "1 €", ANTON(96), INK, anchor="mm")
    tw(d, (W/2, 1180), "la récompense à la sortie", LORA(46), INK, anchor="mm")
    tw(d, (W/2, 1270), "ton cerveau enregistre : IKEA = plaisir", LORA(44, 700), RED, anchor="mm")
    for i, lab in enumerate(["hot dog", "glace", "canette"]):
        pp = pop(0.6 + i*0.08, p, 0.35)
        chip(d, 330 + i*230, 1400, lab + " · 1 €", MONO(30, True), CREAM, INK, scale=pp)
    sparkles(d, t, 8, 160, 450, 920, 1000, seed=77, color=(247, 201, 72))

def s8(d, p, t, sc):
    shadow_card(d, (110, 360, 970, 640), r=36)
    val = 60 * ease_out(clamp01((p - 0.15) / 0.55))
    counter(d, W/2, 500, val, ANTON(150), RED, suffix=" %", dec=0)
    tw(d, (W/2, 710), "DES ACHATS NON PRÉVUS", MONO(36, True), GREY, anchor="mm")
    rnd = random.Random(3)
    def tile_icon(d, x, y, s, i, col):
        if i == 0: d.ellipse((x-s, y-s, x+s, y+s), fill=col)
        elif i == 1: d.rectangle((x-s, y-s, x+s, y+s), fill=col)
        elif i == 2: d.polygon([(x, y-s), (x+s, y+s), (x-s, y+s)], fill=col)
        elif i == 3: d.polygon([(x, y-s), (x+s, y), (x, y+s), (x-s, y)], fill=col)
        elif i == 4: d.ellipse((x-s, y-s, x+s, y+s), outline=col, width=max(3, s//3))
        elif i == 5: d.line((x-s, y, x+s, y), fill=col, width=max(4, s//3)); d.line((x, y-s, x, y+s), fill=col, width=max(4, s//3))
        elif i == 6: d.polygon([(x-s, y-s), (x+s, y-s), (x, y+s)], fill=col)
        elif i == 7: d.rectangle((x-s, y-s*0.4, x+s, y+s*0.4), fill=col)
        elif i == 8: d.polygon([(x-s, y+s), (x, y-s), (x+s, y+s)], fill=col)
        else: d.arc((x-s, y-s, x+s, y+s), 0, 270, fill=col, width=max(4, s//3))
    for i in range(10):
        x = 150 + (i % 5) * 162; y = 800 + (i // 5) * 210
        on = i < int(ease_out(clamp01((p - 0.2) / 0.5)) * 10)
        col = RED if on else CARD
        wob = int(4 * math.sin(t * 5 + i * 1.3)) if on else 0
        rr(d, (x + wob, y - wob, x+130 + wob, y+180 - wob), 24, fill=col, outline=INK, width=6)
        pp = pop(0.2 + i * 0.05, p, 0.3)
        if pp > 0.05:
            tile_icon(d, x+65, y+70, int(34*min(1, pp)), i, CARD if on else (215, 205, 185))
        if pp > 0.2:
            tw(d, (x+65, y+140), ["canapé", "lampe", "cadre", "plante", "bougie",
                                   "savon", "poêle", "boîte", "panier", "miroir"][i],
               MONO(21, True), CARD if on else GREY, anchor="mm")
    tw(d, (W/2, 1270), "tu entrais pour une étagère.", LORA(48), INK, anchor="mm")
    tw(d, (W/2, 1360), "tu ressors avec un chariot plein.", LORA(48, 700), RED, anchor="mm")
    sparkles(d, t, 6, 120, 380, 960, 620, seed=88)

def s9(d, p, t, sc):
    shadow_card(d, (130, 380, 950, 760), r=36)
    msg = "IKEA"
    shown = msg[:int(clamp01((p - 0.05) / 0.35) * len(msg) + 0.99)]
    tw(d, (W/2, 500), "COMMENTE :", MONO(36, True), GREY, anchor="mm")
    tw(d, (W/2, 620), shown + ("▌" if (t*2) % 1 < 0.5 else ""), ANTON(110), RED, anchor="mm")
    pp = pop(0.45, p, 0.4)
    if pp > 0.03:
        bx, by = W/2, 900
        s = min(1.0, pp)
        rr(d, (bx-260*s, by-60*s, bx+260*s, by+60*s), 40, fill=INK)
        tw(d, (bx, by), "S'ABONNER  +", ANTON(int(58*min(1, s))), CREAM, anchor="mm")
    rnd = random.Random(9)
    cols = [RED, YELLOW, BLUE, TEAL]
    for i in range(26):
        ph = rnd.random(); spd = rnd.uniform(0.8, 1.6)
        y = ((t * spd * 420 + ph * 2400) % 2400) - 240
        x = rnd.uniform(60, W-60) + 22 * math.sin(t * 1.4 + ph * 8)
        c = cols[i % 4]
        ang = t * 3 + ph * 6
        dx, dy = 16 * math.cos(ang), 16 * math.sin(ang)
        d.polygon([(x-dx, y-dy), (x+dy, y-dx), (x+dx, y+dy), (x-dy, y+dx)], fill=c)
    tw(d, (W/2, 1120), "partie 2 : le plan d'IKEA en 5 pièges", LORA(44), INK, anchor="mm")

SCENE_FN = {"s1": s1, "s2": s2, "s3": s3, "s4": s4, "s5": s5, "s6": s6, "s7": s7, "s8": s8, "s9": s9}
SCENE_LABEL = {"s1": "LE PLAN", "s2": "2 KM", "s3": "LE CHEMIN", "s4": "LES FLÈCHES",
               "s5": "PIÈCES TÉMOINS", "s6": "LE RESTAURANT", "s7": "LA RÉCOMPENSE",
               "s8": "LE RÉSULTAT", "s9": "À TOI"}

def render_frame(fi):
    t = fi / FPS
    img = Image.new("RGB", (W, H), CREAM)
    layer = Image.new("RGB", (W, H), CREAM)
    dl = ImageDraw.Draw(layer)
    sc = next((s for s in reversed(SCENES) if t >= s["start"] - 0.05), SCENES[0])
    nxt = next((s for s in SCENES if s["start"] > t), None)
    local = t - sc["start"]
    dur = (nxt["start"] - sc["start"]) if nxt else (TOTAL - sc["start"])
    p = clamp01(local / max(0.4, dur))
    idx = SCENES.index(sc) + 1
    SCENE_FN[sc["id"]](dl, p, t, sc)
    z = 1.0 + 0.07 * ease_out(p) + 0.005 * math.sin(t * 1.7)
    if sc["id"] == "s1" and local < 0.7:
        z += 0.30 * (1 - ease_out(clamp01(local / 0.7)))
    dx = int(7 * math.sin(t * 1.7)) + int(5 * math.sin(t * 4.3))
    dy = int(5 * math.sin(t * 1.2 + 1.0))
    shake = max(0.0, 1.0 - local / (0.9 if sc["id"] == "s1" else 0.45))
    if shake > 0:
        amp = 22 if sc["id"] == "s1" else 14
        dx += int(amp * shake * math.sin(t * 61))
        dy += int(amp * 0.7 * shake * math.cos(t * 53))
    if z > 1.001:
        zw, zh = int(W * z), int(H * z)
        zl = layer.resize((zw, zh), Image.BILINEAR)
        img.paste(zl, ((W - zw) // 2 + dx, (H - zh) // 2 + dy))
    else:
        img.paste(layer, (dx, dy))
    d = ImageDraw.Draw(img)
    hud(d, t, idx, SCENE_LABEL[sc["id"]])
    subtitle(d, t, sc)
    avatar(d, t, mode="up" if sc["id"] == "s9" else "talk")
    d.ellipse((60, 1770, 84, 1794), fill=RED)
    tw(d, (100, 1782), "IKEA · partie 1", MONO(28, True), GREY, anchor="lm")
    img.save(f"frames/{fi:05d}.png")

def main():
    os.makedirs("frames", exist_ok=True)
    n = int(TOTAL * FPS)
    print("frames:", n)
    with Pool(5) as pool:
        pool.map(render_frame, range(n), chunksize=20)
    print("done")

if __name__ == "__main__":
    main()
