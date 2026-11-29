"""Análisis multi-estrategia en Python puro (sin pandas), para Android."""
import json
import ssl
import urllib.request

try:
    import certifi
    _CTX = ssl.create_default_context(cafile=certifi.where())
except Exception:
    _CTX = ssl.create_default_context()


def descargar(simbolo, intervalo):
    rango = "5d" if intervalo in ("1m", "5m", "15m", "30m") else "3mo"
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           f"{simbolo}?interval={intervalo}&range={rango}")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15, context=_CTX) as r:
        data = json.loads(r.read().decode())
    res = data["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    filas = [(o, h, l, c) for o, h, l, c in
             zip(q["open"], q["high"], q["low"], q["close"])
             if None not in (o, h, l, c)]
    if len(filas) < 60:
        raise ValueError("Pocos datos para este símbolo/intervalo")
    return ([f[0] for f in filas], [f[1] for f in filas],
            [f[2] for f in filas], [f[3] for f in filas])


def ema(v, n):
    k = 2 / (n + 1)
    out = [v[0]]
    for x in v[1:]:
        out.append(x * k + out[-1] * (1 - k))
    return out


def wilder(v, n):
    a = 1 / n
    out = [v[0]]
    for x in v[1:]:
        out.append(out[-1] + a * (x - out[-1]))
    return out


def rsi(c, n=14):
    g, l = [0], [0]
    for i in range(1, len(c)):
        d = c[i] - c[i - 1]
        g.append(max(d, 0))
        l.append(max(-d, 0))
    ag, al = wilder(g, n), wilder(l, n)
    return [100 - 100 / (1 + a / (b if b else 1e-12)) for a, b in zip(ag, al)]


def adx(h, l, c, n=14):
    pl, mi, tr = [0], [0], [h[0] - l[0]]
    for i in range(1, len(c)):
        up, dn = h[i] - h[i - 1], l[i - 1] - l[i]
        pl.append(up if (up > dn and up > 0) else 0)
        mi.append(dn if (dn > up and dn > 0) else 0)
        tr.append(max(h[i] - l[i], abs(h[i] - c[i - 1]), abs(l[i] - c[i - 1])))
    atr, p, m = wilder(tr, n), wilder(pl, n), wilder(mi, n)
    dx = []
    for a, b, d in zip(atr, p, m):
        pdi, mdi = 100 * b / (a or 1e-12), 100 * d / (a or 1e-12)
        dx.append(100 * abs(pdi - mdi) / ((pdi + mdi) or 1e-12))
    return wilder(dx, n)[-1]


def analizar(o, h, l, c):
    votos = []

    e9, e21, e50 = ema(c, 9)[-1], ema(c, 21)[-1], ema(c, 50)[-1]
    if e9 > e21 > e50:
        votos.append(("Tendencia EMA", 1, "EMA 9>21>50 (alcista)"))
    elif e9 < e21 < e50:
        votos.append(("Tendencia EMA", -1, "EMA 9<21<50 (bajista)"))
    else:
        votos.append(("Tendencia EMA", 0, "EMAs mezcladas"))

    linea = [a - b for a, b in zip(ema(c, 12), ema(c, 26))]
    sig = ema(linea, 9)
    hist, hist_p = linea[-1] - sig[-1], linea[-2] - sig[-2]
    if hist > 0 and hist > hist_p:
        votos.append(("MACD", 1, "sobre señal y creciendo"))
    elif hist < 0 and hist < hist_p:
        votos.append(("MACD", -1, "bajo señal y cayendo"))
    else:
        votos.append(("MACD", 0, "sin impulso"))

    r = rsi(c)[-1]
    if r < 30:
        votos.append(("RSI", 1, f"{r:.0f}: sobreventa"))
    elif r > 70:
        votos.append(("RSI", -1, f"{r:.0f}: sobrecompra"))
    else:
        votos.append(("RSI", 0, f"{r:.0f}: neutral"))

    w = c[-20:]
    m = sum(w) / 20
    sd = (sum((x - m) ** 2 for x in w) / 19) ** 0.5
    if c[-1] <= m - 2 * sd:
        votos.append(("Bollinger", 1, "banda inferior"))
    elif c[-1] >= m + 2 * sd:
        votos.append(("Bollinger", -1, "banda superior"))
    else:
        votos.append(("Bollinger", 0, "dentro de bandas"))

    ks = []
    for i in range(len(c) - 3, len(c)):
        lo, hi = min(l[i - 13:i + 1]), max(h[i - 13:i + 1])
        ks.append(100 * (c[i] - lo) / ((hi - lo) or 1e-12))
    k, d = ks[-1], sum(ks) / 3
    if k < 20 and k > d:
        votos.append(("Estocástico", 1, "cruce alcista en sobreventa"))
    elif k > 80 and k < d:
        votos.append(("Estocástico", -1, "cruce bajista en sobrecompra"))
    else:
        votos.append(("Estocástico", 0, "sin cruce"))

    if (c[-2] < o[-2] and c[-1] > o[-1] and c[-1] >= o[-2] and o[-1] <= c[-2]):
        votos.append(("Velas", 1, "envolvente alcista"))
    elif (c[-2] > o[-2] and c[-1] < o[-1] and c[-1] <= o[-2] and o[-1] >= c[-2]):
        votos.append(("Velas", -1, "envolvente bajista"))
    else:
        votos.append(("Velas", 0, "sin patrón"))

    total = sum(v for _, v, _ in votos)
    senal = "CALL (alza)" if total >= 3 else "PUT (baja)" if total <= -3 else "SIN SEÑAL (esperar)"
    fuerza = adx(h, l, c)
    aviso = "Mercado lateral (ADX bajo): señales poco fiables." if fuerza < 20 else ""
    return {"precio": c[-1], "votos": votos, "total": total,
            "senal": senal, "adx": fuerza, "aviso": aviso}


def analizar_simbolo(simbolo, intervalo):
    o, h, l, c = descargar(simbolo, intervalo)
    return analizar(o, h, l, c)
