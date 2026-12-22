#!/usr/bin/env python3
# Escucha de EDDN para el Panel Elite: guarda el estado de una faccion en todos sus sistemas
# y lo ofrece en la red de casa en http://<IP>:8090/faccion.json
# - EDDN en directo (solo galaxia actual, no Legacy)
# - EDSM cada 6 h para los sistemas de los que no llega nada
# Configuracion: config.json junto a este archivo.
VERSION = "v12.19"               # v12.19: resultado de los conflictos por el salto de influencia si no se vio el final (como, salto); por_visitar no se pierde al reiniciar
                                 # v12.18: el relleno avisa si falla (no reutiliza el anterior) y no da por buenas descargas cortadas
                                 # v12.17: guardado seguro con copia .bak, hilos que se relanzan, "ya no está" una sola vez y aviso al volver
                                 # v12.16: servidor.hist = ultimas 144 comprobaciones (12 h) [[t, st], ...], se conserva al reiniciar
                                 # v12.15: estado de los servidores de Frontier (servidor) cada 5 min; avisos 🔧 ⛔ ✅ a Discord y La Crónica
                                 # v12.14.1: aviso 🔴 de RAXXLA solo con códice o cuerpo (las estaciones las bautiza el arquitecto)
                                 # v12.14: ¿Dónde está RAXXLA? (raxxla): raxxla, dark wheel, omphalos y soontill en toda la galaxia; aviso 🔴 si lo puso el juego
                                 # v12.13: conflicto con estado "" (terminado): fase victoria/derrota/empate, terminado, al historial y aviso 🏁
                                 # v12.12: control en riesgo a 7 puntos (riesgo_ventaja), tendencia de 7 dias (sem) y 5 que suben/bajan en la semana
                                 # v12.12: por_visitar (sistemas sin datos recientes: bastiones nivel 1, nivel 2..., arquitectos de CDSN y al final los historicos "heredado *") y línea en el resumen
                                 # v12.11: retirada solo por debajo del 2,5 % (por encima se cancela); aviso de retirada cancelada
                                 # v12.10: mercados con 12 productos (antes 5) en «vende» y «barato»: más rutas comerciales
                                 # v12.9: copia de seguridad diaria de config.json y sistemas.txt en cdsn-datos/respaldo (nunca las claves)
                                 # v12.8: tick_prox = tick de la galaxia + 24 h (la prevision por sistemas lo adelantaba)
                                 # v12.7: operaciones.txt (sin POSIBLE ATAQUE en nuestras operaciones), faccion.json mas ligero
                                 #        (vecinos: solo expansiones que alcanzan un sistema nuestro y 7 dias) y tick_prox unico
                                 # v12.6: mineria (anillos, hotspots y precio de los minerales en tus estaciones)
# v12.5: historial.json (influencia de los rivales, zonas de conflicto y portanaves, 60 dias)
                                 #        y relleno diario de madrugada (6:30 hora de la Orange Pi, menos el dia del semanal)
                                 # v12.4: el relleno lee tambien los atraques (Docked): mas visitas, como cuenta el escucha en vivo
                                 # v12.3: relleno semanal los jueves a las 7:10 UTC (8:10 en invierno en España), durante el mantenimiento de los servidores
                                 # v12.2: un sistema con CDSN al 0,0 % cuenta como "ya no esta" (antes se quedaba con 0 %)
                                 # v12.1: faccion.json con los sistemas ordenados por importancia (el radar ESP32 coge los 140 primeros)
                                 # v12: sistemas_inara.csv (export de Inara en cdsn-datos): busca en EDSM los sistemas de CDSN que EDDN aun no ha visto
                                 # v11.9: arquitectos.txt (cdsn-datos): añade solo los sistemas nuevos de CDSN como "heredado", con fecha
                                 # v11.8.1: v11.8.1: "termino su expansion" solo cuando acaba en todos los sistemas donde se vio
                                 # v11.8: La Cronica mas limpia: una noticia por faccion en expansion (solo en la web, seccion vecindario),
                                 #        aviso al terminar y al llegar a un sistema nuestro, y resumen diario nuevo
                                 # v11.7.2: v11.7.2: los avisos de Discord no pueden mencionar a nadie (@everyone, @here, roles...)
                                 # v11.7.1: faccion.json siempre sube con su hora y se recuerda el ultimo dato de EDDN al reiniciar
                                 # v11.7: hemeroteca de las noticias fijas (noticia_fija.txt de cdsn-datos)
                                 # v11.6: noticias (cada aviso de Discord se guarda para La Cronica de Sion de la web)
                                 # v11.5: relleno semanal (viernes 7:00, ultimos 8 dias) y a mano creando el archivo relleno_ya
                                 # v11.4.1: el relleno tambien mete la influencia en los huecos del historico;
                                 #          visitas y saltos sin fechas basura (solo +-36 h) y sin dias de mas de 60/28
                                 # v11.4: relleno automatico cada 15 dias con el archivo de EDDN (edgalaxydata.space)
                                 # v11.3: faccion.json compacto en GitHub, historico de influencia de 60 cambios y mapa de horas de 28 dias,
                                 #        visitas (trafico) de 60 dias
                                 # v11.2: CDSN con 0 % de influencia (EDSM la sigue listando) cuenta como "ya no esta"
                                 # v11.1: obras (construction sites) en nuestros sistemas: aviso al aparecer y al terminarse
                                 # v11: expansiones y retiradas de alrededor, felicidad, estado de estaciones,
                                 #      cambios de poblacion y seguridad, saltos por hora (14 dias) y asentamientos
                                 # v10: dia y fase de cada conflicto, resultado diario, en juego, historial de conflictos,
                                 #      quien sube cuando bajamos, vigilancia de rivales y avisos de conflicto a Discord
                                 # v9: posibles ataques por pico de visitas (aviso por Discord e historial)
                                 # v8: rivales, estaciones, mercado, atraques, saltos, rutas, expansion y codice
import base64, calendar, hashlib, json, math, os, threading, time, traceback, urllib.error, urllib.request, urllib.parse, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = {"faccion": "Caballeros de Sion", "puerto": 8090, "edsm_horas": 6, "github": "ortemedder/cdsn-datos",
       "github_min": 15, "resumen_hora": 21, "expansion_ly": 20, "vecinos_ly": 30,
       "relleno_dia": 3, "relleno_hora": 7, "relleno_min": 10, "relleno_atras": 8, "relleno_utc": True,
       "relleno_atraques": True, "relleno_senales": True,
       "diario_hora": 6, "diario_min": 30, "diario_atras": 2,
       "visitar_h": 84, "web_github": "ortemedder/cdsn-web", "riesgo_ventaja": 7}   # v12.12: horas sin datos para "por visitar" (84 h = DATO OBSOLETO de la web)   # v12.5: relleno diario a las 6:30 (hora de la Orange Pi), ultimos 2 dias; diario_hora -1 = nunca   # v12.3: relleno los jueves (0 lunes .. 6 domingo; -1 nunca) a las 7:10 UTC (mantenimiento), ultimos 8 dias
CFG_ERROR = ""                                       # v12.17: un config.json con errores se dice al arrancar
try:
    with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
        CFG.update(json.load(f))
except FileNotFoundError:
    pass
except (OSError, ValueError) as e:
    CFG_ERROR = str(e)
FAC = CFG["faccion"]
DATA_FILE = os.path.join(HERE, "faccion.json")
SYS_FILE = os.path.join(HERE, "sistemas.txt")
lock = threading.Lock()
DB = {"ver": VERSION, "faccion": FAC, "sistemas": {}, "eddn": {"ok": False, "ultimo": 0, "msgs": 0, "mios": 0}, "t": 0}
dirty = [False]

def log(*a):
    print(time.strftime("%d/%m %H:%M:%S"), *a, flush=True)

# ---------- v12.17: guardado seguro ----------
DISCO = threading.Lock()                             # dos hilos no escriben a la vez el mismo .tmp

def guarda(ruta, txt):
    """Escribe en un .tmp, lo asegura en la tarjeta (fsync) y lo cambia de golpe."""
    with DISCO:
        with open(ruta + ".tmp", "w", encoding="utf-8") as f:
            f.write(txt)
            f.flush()
            os.fsync(f.fileno())
        os.replace(ruta + ".tmp", ruta)

def lee_json(ruta, remoto=""):
    """El archivo; si esta dañado o falta, su copia .bak; si hay archivos pero ninguno vale, la copia de GitHub
    (remoto). Sin ninguna se para (systemd lo relanza): asi nunca se sube un archivo vacio encima del bueno.
    Sin 'remoto' se sigue en vacio. None = no habia nada (instalacion nueva)."""
    hay = False
    for r_ in (ruta, ruta + ".bak"):
        try:
            with open(r_, encoding="utf-8") as f:
                j = json.load(f)
            if not isinstance(j, dict):
                raise ValueError("no es un objeto JSON")
            if r_ != ruta:
                log("Recuperado de la copia:", r_)
            return j
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            hay = True
            log("No se puede leer", r_, "·", e)
    if not hay or not remoto:
        return None
    try:
        url = f"https://raw.githubusercontent.com/{CFG['github']}/main/{remoto}?{int(time.time())}"
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "PanelEliteRPi-escucha/1.0"}), timeout=60) as r:
            j = json.loads(r.read().decode("utf-8"))
        log("Recuperado de GitHub:", remoto)
        return j
    except Exception as e:
        raise SystemExit(f"{ruta} está dañado y no se puede recuperar de GitHub ({e}): no arranco para no pisar los datos")

def load():
    j = lee_json(DATA_FILE, "faccion.json")
    if j:
        if j.get("faccion") == FAC:
            DB["sistemas"] = j.get("sistemas") or {}
            if j.get("tick_global"): DB["tick_global"] = j["tick_global"]
            if (j.get("eddn") or {}).get("ultimo"): DB["eddn"]["ultimo"] = j["eddn"]["ultimo"]   # v11.7.1
            if j.get("thargoides"): DB["thargoides"] = j["thargoides"]
            for k_ in ("expansion", "codice", "ataques", "conflictos_hist", "rivales", "vecinos", "relleno", "noticias", "fija", "hemeroteca", "vec_av", "resumen_ayer", "raxxla", "servidor", "zona", "por_visitar"):   # v12.19 / v12.15 / v12.14 / v8 / v9 / v10 / v11 / v11.4 / v11.6 / v11.8
                if j.get(k_): DB[k_] = j[k_]
    for v_ in DB["sistemas"].values():                   # v12.2: los que se quedaron con 0 % pasan a "ya no esta"
        if not v_.get("fuera") and v_.get("inf") is not None and v_.get("inf") <= 0:
            v_["fuera"] = True
            log("Ya no está (0 %):", v_.get("sys"))
    limpia_noticias()                                    # v12.19
    conf_repasa()                                        # v12.19
    try:
        with open(SYS_FILE, encoding="utf-8") as f:
            for l in f:
                n = l.strip()
                if n and not n.startswith("#") and n not in DB["sistemas"]:
                    DB["sistemas"][n] = {"sys": n, "t": 0}
    except OSError:
        pass

copia_t = [0]                                        # v12.17: ultima copia .bak de faccion.json (una por hora)

def save():
    with lock:
        DB["t"] = time.time()
        txt = json.dumps(DB, ensure_ascii=False, separators=(",", ":"))
        dirty[0] = False
    guarda(DATA_FILE, txt)
    if time.time() - copia_t[0] > 3600:
        guarda(DATA_FILE + ".bak", txt)
        copia_t[0] = time.time()

def iso2epoch(s):
    try:
        return calendar.timegm(time.strptime(s[:19], "%Y-%m-%dT%H:%M:%S"))
    except (TypeError, ValueError):
        return 0

FEL_ES = {1: "Eufórica", 2: "Contenta", 3: "Descontenta", 4: "Infeliz", 5: "Desesperada"}

def fel(h):
    """v11: felicidad de una faccion ($Faction_HappinessBand2;) -> 1 (euforica) .. 5 (desesperada)"""
    m_ = _re.search(r"Band(\d)", h or "") if h else None
    return int(m_.group(1)) if m_ else None

def update(sysname, t, facs, ctrl_name, src, conflicts=(), extra=None):
    """facs: lista de dicts con Name, Influence (0..1), FactionState, ActiveStates... (formato journal)."""
    facs = sorted(facs, key=lambda x: -(x.get("Influence") or 0))
    me = next((x for x in facs if x.get("Name") == FAC), None)
    if me is not None and round((me.get("Influence") or 0) * 100, 2) <= 0:   # v12.2: tambien 0,00x %
        me = None                                        # v11.2: con 0 % ya no esta en el sistema
    with lock:
        old = DB["sistemas"].get(sysname)
        if old and old.get("t", 0) >= t:                 # ya tengo un dato igual o mas nuevo:
            fill = {}                                    # solo se completa lo que le falte (datos de la v1)
            if old.get("todas") is None and me:
                fill["todas"] = [{"n": x.get("Name"), "inf": round((x.get("Influence") or 0) * 100, 2), "gov": x.get("Government") or "",
                                  "alg": x.get("Allegiance") or "", "act": [y.get("State") for y in x.get("ActiveStates") or [] if y.get("State")],
                                  "pend": [y.get("State") for y in x.get("PendingStates") or [] if y.get("State")],
                                  "jug": x.get("isPlayer"), "fel": fel(x.get("Happiness"))} for x in facs if (x.get("Influence") or 0) > 0]
                fill["ctrl_n"] = ctrl_name or ""
            for k_ in ("pos", "sis", "pp"):
                if not old.get(k_) and (extra or {}).get(k_):
                    fill[k_] = extra[k_]
            if fill:
                old.update(fill); dirty[0] = True
            return False
        if not me:
            if old and old.get("inf") is not None and not old.get("fuera"):   # v12.17: se avisa una sola vez
                DB["sistemas"][sysname] = {"sys": sysname, "t": t, "src": src, "fuera": True, "inf": 0}
                dirty[0] = True
                log("¡", FAC, "ya no está en", sysname, "!")
                discord(f"⚠️ **{FAC}** ya no está en **{sysname}**")
            return False
        inf = round((me.get("Influence") or 0) * 100, 2)
        sec = next((x for x in facs if x.get("Name") != FAC), {})
        st = lambda k: [x.get("State") for x in me.get(k) or [] if x.get("State")]
        con = [{"tipo": c.get("WarType"), "estado": c.get("Status"),
                "contra": (c["Faction2"] if c["Faction1"].get("Name") == FAC else c["Faction1"]).get("Name"),
                "ganados": (c["Faction1"] if c["Faction1"].get("Name") == FAC else c["Faction2"]).get("WonDays"),
                "perdidos": (c["Faction2"] if c["Faction1"].get("Name") == FAC else c["Faction1"]).get("WonDays"),
                "en_juego": (c["Faction1"] if c["Faction1"].get("Name") == FAC else c["Faction2"]).get("Stake") or "",      # v10: lo que perdemos si perdemos
                "en_juego_rival": (c["Faction2"] if c["Faction1"].get("Name") == FAC else c["Faction1"]).get("Stake") or ""}   # v10: lo que ganamos si ganamos
               for c in conflicts or [] if FAC in ((c.get("Faction1") or {}).get("Name"), (c.get("Faction2") or {}).get("Name"))]
        if src != "EDDN" and (old or {}).get("conflictos"):
            con = old["conflictos"]                      # v10: EDSM no trae conflictos; se conservan los de EDDN
        new = {"sys": sysname, "t": t, "src": src, "inf": inf, "ctrl": ctrl_name == FAC,
               "estado": me.get("FactionState") or "None", "activos": st("ActiveStates"), "pendientes": st("PendingStates"),
               "recuperando": st("RecoveringStates"), "segunda": sec.get("Name") or "",
               "segunda_inf": round((sec.get("Influence") or 0) * 100, 2), "conflictos": con,
               "todas": [{"n": x.get("Name"), "inf": round((x.get("Influence") or 0) * 100, 2), "gov": x.get("Government") or "",
                          "alg": x.get("Allegiance") or "", "act": [y.get("State") for y in x.get("ActiveStates") or [] if y.get("State")],
                          "pend": [y.get("State") for y in x.get("PendingStates") or [] if y.get("State")],
                          "jug": x.get("isPlayer"), "fel": fel(x.get("Happiness"))} for x in facs if (x.get("Influence") or 0) > 0],
               "ctrl_n": ctrl_name or "", "fel": fel(me.get("Happiness"))}
        if new["fel"] is None and (old or {}).get("fel"):
            new["fel"] = old["fel"]                      # EDSM no siempre la trae
        for k_ in ("pos", "sis", "pp"):                  # lo que no traiga este dato se conserva del anterior
            v_ = (extra or {}).get(k_) or (old or {}).get(k_)
            if v_:
                new[k_] = v_
        for k_ in ("trafico", "zc", "pn", "tk", "thargoid", "saltos", "rutas", "estaciones", "cseg", "sube_cuando_baja",
                   "hsis", "hdia", "asent", "anillos", "hot"):  # actividad (v11: hsis, hdia, asent; v12.6: anillos, hot): siempre se conserva
            if (old or {}).get(k_):
                new[k_] = old[k_]
        cambio_sis(sysname, old, new, t, src)            # v11: poblacion y seguridad
        if old and old.get("inf") is not None and abs(old["inf"] - inf) >= 0.01:
            new["prev"], new["prev_t"] = old["inf"], old.get("t")
        elif old:
            new["prev"], new["prev_t"] = old.get("prev"), old.get("prev_t")
        # historico de influencia (v5): un punto cada vez que cambia, los ultimos 60 (v11.3)
        h = [list(x) for x in (old or {}).get("hinf") or []]
        if not h and old and old.get("inf") is not None:
            if old.get("prev") is not None and old.get("prev_t"):
                h.append([int(old["prev_t"]), old["prev"]])
            h.append([int(old.get("t") or t), old["inf"]])
        if not h or abs(h[-1][1] - inf) >= 0.01:
            h.append([int(t), inf])
        new["hinf"] = h[-60:]                            # v11.3: 60 cambios (antes 14)
        new["sem"] = sem7(new["hinf"], inf, t)           # v12.12: cambio de influencia en 7 dias
        # rivales (v8): ticks seguidos que sube cada faccion del sistema
        rach = dict((old or {}).get("rach") or {})
        o_inf = {x.get("n"): x.get("inf") or 0 for x in (old or {}).get("todas") or []}
        if o_inf and any(abs(o_inf.get(x["n"], -1) - x["inf"]) >= 0.01 for x in new["todas"]):
            for x in new["todas"]:
                d_ = x["inf"] - o_inf.get(x["n"], x["inf"])
                rach[x["n"]] = rach.get(x["n"], 0) + 1 if d_ >= 0.1 else 0 if d_ <= -0.1 else rach.get(x["n"], 0)
        nombres = {x["n"] for x in new["todas"]}
        new["rach"] = {k: v for k, v in rach.items() if k in nombres}
        new["rivales"] = sorted([{"n": x["n"], "racha": new["rach"][x["n"]], "inf": x["inf"], "dif": round(x["inf"] - inf, 2)}
                                 for x in new["todas"] if x["n"] != FAC and new["rach"].get(x["n"], 0) >= 2], key=lambda r_: -r_["racha"])
        tick_track(sysname, new, src, t)
        msgs = conf_track(sysname, old, new, t, src)    # v10: dia, fase y resultado de cada conflicto
        msgs += quien_sube(sysname, old, new, o_inf, t, src)   # v10: quien sube cuando bajamos y rivales vigilados
        if src == "EDDN" and o_inf and old.get("t") and 0 < t - old["t"] < 3 * 86400 and time.time() - t < 6 * 3600:   # v11.8: faccion nueva en un sistema nuestro
            for x in new["todas"]:
                if x["n"] not in o_inf and x["n"] != FAC:
                    tras = " tras su expansión" if x["n"] in (DB.get("vec_av") or {}) else ""
                    msgs.append(f"🛬 **{x['n']}** llega a **{sysname}**{tras} ({x['inf']:.1f} %)".replace(".", ","))
        hist_rivales(sysname, new["todas"], t)          # v12.5
        DB["sistemas"][sysname] = new
        dirty[0] = True
    for m_ in msgs:
        log(m_.replace("**", "")); discord(m_)
    avisos(sysname, old, new)
    return True


# ---------- tick de cada sistema (v4) ----------
# El BGS solo cambia la influencia en el tick. Si entre dos datos de EDDN cambian las influencias
# del sistema, el tick fue entre el ultimo dato igual ("igual") y el primero distinto (t).
# Se guardan las horas de los ultimos ticks bien acotados (ventana <= 6 h) y se calcula la hora habitual.
TICK_VENTANA = 6 * 3600          # ventanas cortas: cuentan como tick "bien acotado"
TICK_VENTANA_MAX = 20 * 3600     # ventanas de hasta 20 h: se cruzan entre dias para estrechar la hora

def _firma(todas):
    txt = ";".join(f"{x.get('n')}:{(x.get('inf') or 0):.1f}" for x in sorted(todas or [], key=lambda x: x.get("n") or ""))
    return hashlib.md5(txt.encode("utf-8")).hexdigest()[:8]

def _prevision(tk):
    """Cruza las ventanas de los ultimos dias (hora del dia) y se queda con el tramo en el que coinciden mas."""
    vent = tk.get("vent") or []
    if not vent:
        return None, None
    cuenta = [0.0] * 1440                                 # minutos del dia (UTC); las ventanas cortas pesan mas
    for a, b in vent:
        m0, largo = int(a % 86400) // 60, max(1, int(b - a) // 60)
        for k in range(min(largo, 1440)):
            cuenta[(m0 + k) % 1440] += 60.0 / largo
    top = max(cuenta)
    mejor, ini, run = (0, 0), None, 0                     # tramo mas largo con el maximo (circular)
    for k in range(2880):
        if cuenta[k % 1440] >= top - 1e-9:
            if ini is None: ini = k
            run = k - ini + 1
            if run > mejor[0] and run <= 1440: mejor = (run, ini)
        else:
            ini = None
    run, ini = mejor
    tod = ((ini + run / 2) % 1440) * 60                    # centro del tramo, en segundos UTC
    disp = int(run / 2)                                    # +- minutos
    base = (tk.get("ult") or vent[-1][1]) + 6 * 3600       # el siguiente, despues del ultimo visto
    nxt = (base // 86400) * 86400 + tod
    while nxt < base:
        nxt += 86400
    return int(nxt), disp

def tick_track(sysname, new, src, t):
    tk = dict(new.get("tk") or {})
    if src == "EDDN":                                     # EDSM no vale: su hora es la del ultimo informe
        firma = _firma(new.get("todas"))
        if tk.get("firma") and tk["firma"] != firma and tk.get("igual"):
            desde = tk["igual"]; ventana = t - desde
            tk["ult"], tk["desde"] = t, desde
            if ventana <= TICK_VENTANA_MAX:                # ventana para cruzar con otros dias
                vent = [v for v in tk.get("vent") or [] if t - v[1] < 14 * 86400]
                vent.append([int(desde), int(t)])
                tk["vent"] = vent[-7:]
            if ventana <= TICK_VENTANA:
                est = int(desde + ventana / 2)
                hist = [h for h in tk.get("hist") or [] if t - h < 14 * 86400]
                if not hist or est - hist[-1] > 12 * 3600:      # un tick por dia como mucho
                    hist.append(est)
                tk["hist"], tk["est"] = hist[-7:], est
            else:
                tk["est"] = None
            log(f"TICK {sysname}: entre {time.strftime('%d/%m %H:%M', time.localtime(desde))} y {time.strftime('%H:%M', time.localtime(t))}")
        tk["firma"], tk["igual"] = firma, t
    new["tk"] = tk
    # datos para los paneles: ultimo tick, margen (min) y proximo previsto
    if tk.get("ult"):
        new["tick_ult"] = tk.get("est") or tk["ult"]
        new["tick_marg"] = int((tk["ult"] - tk["desde"]) / 120) if tk.get("desde") else None
    prox, disp = _prevision(tk)
    if prox:
        new["tick_prox"], new["tick_disp"], new["tick_n"] = prox, disp, len(tk.get("hist") or [])

def _a_epoch(v):
    """La API puede dar texto ISO, un numero o un objeto: se acepta cualquiera."""
    if isinstance(v, dict):
        for k in ("lastGalaxyTick", "tick", "timestamp", "time", "date"):
            if v.get(k):
                return _a_epoch(v[k])
        return 0
    if isinstance(v, (int, float)):
        return int(v / 1000 if v > 1e12 else v)
    if isinstance(v, str):
        v = v.strip().strip('"')
        return int(float(v)) if v.replace(".", "").isdigit() else iso2epoch(v.replace(" ", "T"))
    return 0

def tick_unico():
    """v12.7/v12.8: proximo tick, uno solo para la web, el parte y el Almirantazgo.
    El de la galaxia (tick.edcd.io) + 24 h; la prevision por sistemas solo si aun no hay tick de la galaxia."""
    ahora, mejor, disp, fuente = time.time(), 0, None, "galaxia"
    if DB.get("tick_global"):
        mejor = DB["tick_global"] + 86400
    else:
        fuente = "sistemas"
        for v in DB["sistemas"].values():
            p, d = v.get("tick_prox"), v.get("tick_disp")
            if not p or d is None or d > 180 or v.get("fuera"):
                continue
            while p < ahora - 1800:
                p += 86400
            if not mejor or p < mejor:
                mejor, disp = p, d
    while mejor and mejor < ahora - 1800:
        mejor += 86400
    if mejor and (DB.get("tick_prox") != int(mejor) or DB.get("tick_fuente") != fuente):
        DB["tick_prox"], DB["tick_disp"], DB["tick_fuente"] = int(mejor), disp, fuente
        dirty[0] = True

def tick_global_loop():                                  # tick de la galaxia (comunidad EDCD), de respaldo
    time.sleep(5)
    log("Tick global: consultando tick.edcd.io")
    while True:
        try:
            req = urllib.request.Request("https://tick.edcd.io/api/tick", headers={"User-Agent": "PanelEliteRPi-escucha/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                crudo = r.read().decode()
            try:
                tg = _a_epoch(json.loads(crudo))
            except ValueError:
                tg = _a_epoch(crudo)
            if not tg:
                log("Tick global: respuesta no reconocida:", crudo[:120])
            elif tg != DB.get("tick_global"):
                with lock:
                    DB["tick_global"] = tg; dirty[0] = True
                log("Tick global:", time.strftime("%d/%m %H:%M", time.localtime(tg)))
                conf_tick(tg)                            # v10: pasa un dia en los conflictos activos
        except Exception as e:
            log("Tick global:", e)
        time.sleep(1800)

# ---------- v12.15: estado de los servidores de Frontier ----------
SRV_URL = "https://ed-server-status.orerve.net/"
SRV_FALLOS = [0, 0]                                      # fallos seguidos, hora del primero
SRV_HIST = 144                                           # v12.16: 12 h, una cada 5 min

def _srv_hist(S, t, st):
    """v12.16: anota una comprobacion en S["hist"] (la mas antigua primero). Llamar con lock."""
    if st not in ("ok", "mant", "caido"):
        return
    h = S.get("hist") if isinstance(S.get("hist"), list) else []
    h.append([t, st])
    S["hist"] = h[-SRV_HIST:]

def _hm(t):
    return time.strftime("%H:%M", time.localtime(t))

def _dura(seg):
    m_ = max(0, int(seg // 60))
    return f"{m_ // 60} h {m_ % 60} min" if m_ >= 60 else f"{m_} min"

def servidor_uno():
    """Una consulta. Devuelve el aviso que toca mandar (o None)."""
    now = int(time.time())
    try:
        req = urllib.request.Request(SRV_URL, headers={"User-Agent": "PanelEliteRPi-escucha/1.0", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=8) as r:   # timeout corto: la web de Frontier no frena nada
            j = json.loads(r.read(20000).decode("utf-8", "replace"))
        status = str(j.get("status") or "").strip()
        ok_ = status.lower() == "good" or str(j.get("code")) == "1"   # funcionando: {"status": "Good", "message": "", "code": 1}
        st, msg = ("ok" if ok_ else "mant"), str(j.get("message") or ("" if ok_ else status))[:300]
        SRV_FALLOS[0] = 0
    except Exception as e:
        if SRV_FALLOS[0] == 0:
            SRV_FALLOS[1] = now
        SRV_FALLOS[0] += 1
        if SRV_FALLOS[0] < 3:                            # hasta 3 fallos seguidos no se da por caido
            with lock:
                S = DB.setdefault("servidor", {})
                S["t"] = now; dirty[0] = True
                _srv_hist(S, now, S.get("st"))           # v12.16: hasta el 3.er fallo sigue valiendo el estado anterior
            return None
        st, msg = "caido", str(e)[:200]
    with lock:
        S = DB.setdefault("servidor", {})
        ant_st = S.get("st")
        S["t"], S["msg"] = now, msg
        _srv_hist(S, now, st)                            # v12.16
        if ant_st == st:
            dirty[0] = True
            return None
        desde = SRV_FALLOS[1] if st == "caido" else now
        if ant_st:
            S["ant"] = {"st": ant_st, "desde": S.get("desde") or desde, "fin": desde}
        S["st"], S["desde"] = st, desde
        if st == "ok":
            caida = S.pop("caida", None) or (S.get("ant") or {}).get("desde", desde)
        elif ant_st in (None, "ok") or not S.get("caida"):
            S["caida"] = desde                           # inicio de la racha sin servidores (mant + caido seguidos)
        dirty[0] = True
    log(f"Servidores de Frontier: {ant_st or '?'} -> {st} ({msg})")
    if st == "mant":
        return f"🔧 Frontier en mantenimiento ({_hm(desde)}). Mensaje: «{msg}»"
    if st == "caido":
        return f"⛔ Los servidores de Frontier no responden desde {_hm(desde)}"
    if ant_st in ("mant", "caido"):
        return f"✅ Servidores de Elite de vuelta ({_hm(desde)}) · caídos {_dura(desde - caida)}"
    return None                                          # primer arranque con todo bien: sin aviso

def servidor_loop():
    time.sleep(10)
    while True:
        try:
            a_ = servidor_uno()
            if a_:
                discord(a_)                              # discord() tambien la guarda para La Cronica
        except Exception as e:
            log("Servidores de Frontier:", e)
        time.sleep(300)

# ---------- avisos a Discord (opcional: discord_webhook.txt junto a este archivo) ----------
ES = {"Expansion": "Expansión", "War": "Guerra", "CivilWar": "Guerra civil", "Election": "Elecciones", "Retreat": "Retirada",
      "Boom": "Auge", "Bust": "Crisis", "Famine": "Hambruna", "Outbreak": "Epidemia", "Lockdown": "Confinamiento",
      "CivilUnrest": "Disturbios", "PirateAttack": "Ataque pirata", "Drought": "Sequía", "Blight": "Plaga",
      "InfrastructureFailure": "Fallo de infraestructura", "NaturalDisaster": "Desastre natural", "TerroristAttack": "Atentado",
      "CivilLiberty": "Libertad civil", "Investment": "Inversión", "PublicHoliday": "Festividad"}
DQ = []

DQL = threading.Lock()                           # cerrojo propio de la cola de Discord

NQ = []                                          # v11.6: noticias nuevas, pendientes de pasar a DB["noticias"]

def discord(txt):
    try:                                                  # v12.7: en un sistema con operacion propia, se dice
        op = next((es_op(n) for n in _re.findall(r"\*\*(.+?)\*\*", txt) if es_op(n)), None)
        if op:
            txt += f"\n🛡 Operación propia en **{op['sys']}**: {op['txt']}"
    except Exception:
        pass
    with DQL:
        DQ.append([txt, time.time(), 0])                 # texto, cuando se creo, cuando reintentar
        NQ.append([txt, int(time.time())])               # v11.6: tambien va a La Cronica de Sion (web)

def cronica(txt):
    """v11.8: noticia solo para La Cronica de Sion (no va a Discord)."""
    with DQL:
        NQ.append([txt, int(time.time())])

# ---------- v11.6: noticias para La Cronica de Sion ----------
# Cada aviso se guarda (los 300 ultimos) con su hora, seccion, si es urgente y el sistema al que se refiere.
SECC = [("📌", "cronica"), ("🚨", "conflictos"), ("⚔", "conflictos"), ("✉", "conflictos"), ("🏁", "conflictos"), ("🟢", "conflictos"),
        ("🕵", "conflictos"), ("⬆", "conflictos"), ("✅", "conflictos"), ("📉", "conflictos"),
        ("🛸", "vecindario"), ("🛬", "expansion"), ("🏃", "expansion"), ("📣", "expansion"), ("🆕", "expansion"), ("⚠", "expansion"),
        ("🏗", "obras"), ("🎉", "obras"), ("🏚", "estaciones"), ("🏳", "estaciones"), ("🏴", "estaciones"), ("🏕", "estaciones"),
        ("😟", "poblacion"), ("👥", "poblacion"), ("🔻", "poblacion"), ("🔺", "poblacion"), ("📈", "actividad"),
        ("👾", "thargoides"), ("📊", "resumen"), ("🔄", "escucha"), ("🛡", "escucha"), ("🔴", "raxxla"), ("🔧", "escucha"), ("⛔", "escucha")]   # v12.15: 🔧 ⛔ servidores de Frontier

def noticia(txt, t):
    """[t, texto, seccion, urgente, sistema]"""
    linea = txt.split("\n")[0]
    sec = next((k for e, k in SECC if linea.startswith(e)), "otras")
    if linea.startswith("✅ Servidores de Elite"):
        sec = "escucha"                                  # v12.15: la vuelta de los servidores no es un conflicto
    urg = linea.startswith(("🚨", "🛬", "⛔")) or "bajo ataque" in linea or "ya no está" in linea or "SISTEMA EN DERROTA" in linea
    if sec == "poblacion" and linea.startswith("🔻") and "ventaja" in linea:
        sec = "conflictos"                               # ventaja baja
    nombres = _re.findall(r"\*\*(.+?)\*\*", linea)
    sis = next((n for n in nombres if n in DB["sistemas"]), "")
    r = [t, linea[:300], sec, 1 if urg else 0, sis]
    cuerpo = txt.split("\n", 1)[1].strip() if "\n" in txt else ""
    if cuerpo:
        r.append(cuerpo[:2000])                          # v11.8: el resto de lineas (el resumen diario)
    return r

def limpia_noticias():
    """v12.19: al arrancar, quita los "ya no está" repetidos de un sistema (antes de la v12.17 se publicaban varias veces)."""
    fuera, N = set(), []
    for x in DB.get("noticias") or []:
        txt, sis = x[1], x[4] if len(x) > 4 else ""
        if sis and txt.startswith("⚠️") and "ya no está en" in txt:
            if sis in fuera:
                continue
            fuera.add(sis)
        elif sis and txt.startswith("🆕"):                # aparece o vuelve: el siguiente "ya no está" es nuevo
            fuera.discard(sis)
        N.append(x)
    if len(N) != len(DB.get("noticias") or []):
        log("Noticias repetidas quitadas:", len(DB["noticias"]) - len(N))
        DB["noticias"] = N
        dirty[0] = True

def pasa_noticias():
    """Se llama sin el cerrojo cogido: mueve las noticias nuevas a DB["noticias"]."""
    with DQL:
        nuevas, NQ[:] = NQ[:], []
    if not nuevas:
        return
    L = [noticia(txt, t) for txt, t in nuevas]
    with lock:
        N = DB.setdefault("noticias", [])
        N.extend(L)
        del N[:-300]
        dirty[0] = True

def _dq_send(url, txt):
    """0 = enviado, segundos = reintentar tras esos segundos, -1 = no reintentar"""
    req = urllib.request.Request(url, data=json.dumps({"content": txt[:1900], "allowed_mentions": {"parse": []}}).encode(),   # v11.7.2: sin menciones
                                 headers={"Content-Type": "application/json", "User-Agent": "PanelEliteRPi-escucha/1.1"})
    try:
        urllib.request.urlopen(req, timeout=15).read()
        return 0
    except urllib.error.HTTPError as e:
        if e.code == 429:                                # Discord pide esperar
            try:
                w = float(json.loads(e.read().decode() or "{}").get("retry_after") or 0)
            except Exception:
                w = 0
            w = w or float(e.headers.get("Retry-After") or 5)
            log(f"Discord: limitado, espero {w:.0f} s")
            return max(1, w)
        if e.code in (401, 403, 404):
            log(f"Discord: el webhook no vale (HTTP {e.code}); revisa discord_webhook.txt")
            return -1
        log("Discord:", e)
        return 60
    except Exception as e:
        log("Discord:", e)
        return 60

def discord_loop():
    f = os.path.join(HERE, "discord_webhook.txt")
    while True:
        time.sleep(3)
        with DQL:
            if not DQ:
                continue
            for i, x in enumerate(DQ):                   # avisos antiguos en formato texto
                if isinstance(x, str):
                    DQ[i] = [x, time.time(), 0]
            now = time.time()
            DQ[:] = [x for x in DQ if now - x[1] < 3600 or log("Discord: aviso descartado tras 1 h sin poder enviarlo")]
            if not DQ or DQ[0][2] > now:
                continue
            item = DQ[0]
        try:
            url = open(f).read().strip()
        except OSError:
            url = ""
        if not url:
            with DQL:
                DQ.clear()                               # sin webhook: no se manda nada
            continue
        r = _dq_send(url, item[0])
        with DQL:
            if r == 0 or r < 0:
                if item in DQ:
                    DQ.remove(item)
                if r == 0:
                    log("Discord: enviado ·", item[0].split("\n")[0][:60])
            else:
                item[2] = time.time() + r                # el resto espera detras, en orden

def avisos(sysname, old, new):
    if old and old.get("fuera"):                         # v12.17: CDSN vuelve a un sistema que habia perdido
        discord(f"🆕 **{FAC}** vuelve a **{sysname}** ({new['inf']:.1f} %)")
        return
    if not old or old.get("inf") is None or old.get("t", 0) == 0:
        if old is None and new.get("src") == "EDDN":
            discord(f"🆕 **{FAC}** aparece en **{sysname}** ({new['inf']:.1f} %)")
        return
    gap_o = old["inf"] - (old.get("segunda_inf") or 0)
    gap_n = new["inf"] - (new.get("segunda_inf") or 0)
    if new.get("ctrl") and gap_n < CFG["riesgo_ventaja"] <= gap_o:   # v12.12: 7 puntos (antes 5)
        discord(f"🔻 **{sysname}**: ventaja de solo {gap_n:.1f} puntos sobre {new.get('segunda')}".replace(".", ","))
    vivos = lambda v: [c for c in v.get("conflictos") or [] if not c.get("terminado")]   # v12.13
    if vivos(old) and not new.get("conflictos"):
        c = vivos(old)[0]
        g_, p_ = c.get("ganados") or 0, c.get("perdidos") or 0
        with lock:                                       # v12.19: el mismo resultado que el historial
            h_ = next((h for h in DB.get("conflictos_hist") or [] if h.get("sys") == sysname and h.get("contra") == c.get("contra")
                       and h.get("fin") == int(new.get("t") or 0)), {})
        res = h_.get("res") or ("ganado" if g_ > p_ else "perdido" if p_ > g_ else "empate")
        txt = {"ganado": "GANADO", "perdido": "PERDIDO", "desconocido": "resultado desconocido"}.get(res, res)
        if h_.get("como") == "salto":
            txt += f" por el salto de influencia, {h_['salto']:+.1f}".replace(".", ",")
        discord(f"🏁 **{sysname}**: terminó el conflicto contra **{c.get('contra')}** (último marcador visto {g_}-{p_}, {txt})")
    if vivos(new) and not vivos(old):
        c = vivos(new)[0]
        tipo = {"war": "Guerra", "civilwar": "Guerra civil", "election": "Elecciones"}.get((c.get("tipo") or "").lower(), "Conflicto")
        discord(f"{'✉️' if (c.get('tipo') or '').lower() == 'election' else '⚔️'} **{sysname}**: {tipo} contra **{c.get('contra')}**")
    for r_ in new.get("rivales") or []:                  # v8: rival que sube 3 ticks seguidos
        if r_["racha"] == 3 and (old.get("rach") or {}).get(r_["n"], 0) == 2 and r_["dif"] > -15:
            discord(f"⬆️ **{sysname}**: **{r_['n']}** lleva 3 ticks seguidos subiendo ({r_['inf']:.1f} %, {r_['dif']:+.1f} sobre nosotros)".replace(".", ","))
    # v11: otra faccion en retirada = hueco para nosotros; v12.11: solo cuenta por debajo del 2,5 % (con más, la retirada se cancela)
    en_ret = lambda x: "Retreat" in (x.get("act") or []) + (x.get("pend") or []) and (x.get("inf") or 0) < 2.5
    o_ret = {x.get("n") for x in old.get("todas") or [] if en_ret(x)}
    n_ret = {x.get("n") for x in new.get("todas") or [] if en_ret(x)}
    for x in new.get("todas") or []:
        if x["n"] != FAC and x["n"] in n_ret and x["n"] not in o_ret and new.get("src") == "EDDN":
            discord(f"🏃 **{sysname}**: **{x['n']}** en retirada ({x['inf']:.1f} %) · si sigue por debajo del 2,5 % unos 5 días, sale y queda hueco".replace(".", ","))
        elif (x["n"] != FAC and x["n"] in o_ret and x["n"] not in n_ret and new.get("src") == "EDDN"
              and "Retreat" in (x.get("act") or []) + (x.get("pend") or [])):
            discord(f"✅ **{sysname}**: **{x['n']}** sube al {x['inf']:.1f} %: su retirada se cancela y se queda".replace(".", ","))
    fo, fn = old.get("fel"), new.get("fel")              # v11: felicidad de CDSN
    if fo and fn and fn >= 3 > fo:
        discord(f"😟 **{sysname}**: la población de **{FAC}** está {FEL_ES.get(fn, fn).lower()} (antes {FEL_ES.get(fo, fo).lower()})")
    for k, lab in (("pendientes", "pendiente"), ("activos", "activo")):
        for st_ in set(new.get(k) or []) - set(old.get(k) or []):
            if st_ in ("Retreat", "Expansion", "War", "CivilWar", "Election"):
                discord(f"{'🚨' if st_ == 'Retreat' else '📣'} **{sysname}**: {ES.get(st_, st_)} {lab}")

def sem7(h, inf, t=None):
    """v12.12: puntos que ha cambiado la influencia en 7 dias (None si no hay datos de hace una semana)."""
    lim = (t or time.time()) - 7 * 86400
    base = [x[1] for x in h or [] if x[0] <= lim]
    return round(inf - base[-1], 2) if base and inf is not None else None

def resumen():
    """v11.8: resumen del dia, corto (antes era la lista de todos los sistemas)."""
    f1 = lambda x: f"{x:.1f}".replace(".", ",")
    with lock:
        S = [dict(v) for v in DB["sistemas"].values() if v.get("inf") and not v.get("fuera")]
        ay = DB.get("resumen_ayer") or {}
        A = {k: dict(v) for k, v in (DB.get("vec_av") or {}).items()}
        RET = sorted({(x["n"], n) for n, v in (DB.get("vecinos") or {}).items() for x in v.get("ret") or [] if (x.get("inf") or 0) < 2.5})
    nc, ns = sum(1 for v in S if v.get("ctrl")), len(S)
    dif = lambda a, b: f" ({'+' if a - b > 0 else ''}{a - b} desde ayer)" if b is not None and a != b else ""
    L = [f"📊 **Resumen del día** · **{FAC}** · {nc} controlados{dif(nc, ay.get('ctrl'))} · {ns} sistemas{dif(ns, ay.get('n'))}"]
    tr = sorted([(v["inf"] - v["prev"], v["sys"]) for v in S if v.get("prev") is not None and time.time() - (v.get("t") or 0) < 86400
                 and abs(v["inf"] - v["prev"]) >= 0.1], reverse=True)
    if tr and tr[0][0] > 0:
        L.append("▲ Suben: " + " · ".join(f"{n} +{f1(d)}" for d, n in tr[:3] if d > 0))
    if tr and tr[-1][0] < 0:
        L.append("▼ Bajan: " + " · ".join(f"{n} {f1(d)}" for d, n in sorted(tr)[:3] if d < 0))
    sm = sorted([(x, v["sys"]) for v in S for x in [sem7(v.get("hinf"), v["inf"])] if x is not None and abs(x) >= 0.1], reverse=True)   # v12.12
    if sm and sm[0][0] > 0:
        L.append("📈 En 7 días suben: " + " · ".join(f"{n} +{f1(d)}" for d, n in sm[:5] if d > 0))
    if sm and sm[-1][0] < 0:
        L.append("📉 En 7 días bajan: " + " · ".join(f"{n} {f1(d)}" for d, n in sorted(sm)[:5] if d < 0))
    C = []
    for v in S:
        for c in v.get("conflictos") or []:
            if c.get("terminado"):                       # v12.13
                continue
            tipo = {"war": "guerra", "civilwar": "guerra civil", "election": "elecciones"}.get((c.get("tipo") or "").lower(), "conflicto")
            if c.get("estado") == "pending":
                C.append(f"{v['sys']} ({tipo} pendiente contra {c.get('contra')})")
            else:
                C.append(f"{v['sys']} ({tipo} contra {c.get('contra')}" + (f", día {c['dia']}/{DIAS_CONF}" if c.get("dia") else "")
                         + f", {c.get('ganados') or 0}-{c.get('perdidos') or 0})")
    L.append("⚔ Conflictos: " + ("; ".join(C) if C else "ninguno"))
    rv = CFG["riesgo_ventaja"]
    ven = sorted((v["inf"] - (v.get("segunda_inf") or 0), v["sys"]) for v in S if v.get("ctrl") and v["inf"] - (v.get("segunda_inf") or 0) < rv)
    if ven:
        L.append(f"⚠ Ventaja de menos de {rv} puntos: " + ", ".join(f"{n} ({f1(g)})" for g, n in ven[:6]) + (f" y {len(ven) - 6} más" if len(ven) > 6 else ""))
    rr = sorted((v["inf"], v["sys"]) for v in S if v["inf"] < 5)
    if rr:
        L.append("🚨 Riesgo de retirada (menos del 5 %): " + ", ".join(f"{n} ({f1(i)} %)" for i, n in rr[:6]) + (f" y {len(rr) - 6} más" if len(rr) > 6 else ""))
    ex = sorted((v["inf"], v["sys"]) for v in S if v["inf"] >= 70)
    if ex:
        L.append("🛸 Cerca de expandirnos (70 % o más): " + ", ".join(f"{n} ({f1(i)} %)" for i, n in sorted(ex, reverse=True)[:6]) + (f" y {len(ex) - 6} más" if len(ex) > 6 else ""))
    if A:
        L.append(f"🔭 Vecindario: {len(A)} {'facción' if len(A) == 1 else 'facciones'} en expansión cerca · " + "; ".join(
            f"{n} (puede llegar a {', '.join(o for o, _ in sorted(a['obj'].items(), key=lambda x: x[1])[:3])})" for n, a in sorted(A.items())[:8])
            + (f" y {len(A) - 8} más" if len(A) > 8 else ""))
    PV = DB.get("por_visitar") or []                     # v12.12
    if PV:
        n1 = sum(1 for x in PV if x[1] == 1); n2 = sum(1 for x in PV if x[1] > 1); nc_ = sum(1 for x in PV if not x[1] and x[3]); nh_ = sum(1 for x in PV if not x[1] and not x[3])
        L.append(f"🧭 Por visitar (más de {CFG['visitar_h']} h sin datos): " + " · ".join(t_ for t_ in (f"◆ {n1}" if n1 else "", f"◇ {n2}" if n2 else "", f"👤 {nc_}" if nc_ else "", f"🏛 {nh_}" if nh_ else "") if t_)
                 + " → " + ", ".join(x[0] for x in PV[:5]) + (f" y {len(PV) - 5} más" if len(PV) > 5 else ""))   # los historicos van al final
    if RET:
        L.append("🏃 Retiradas cerca: " + ", ".join(f"{f} en {n}" for f, n in RET[:6]) + (f" y {len(RET) - 6} más" if len(RET) > 6 else ""))
    with lock:
        DB["resumen_ayer"] = {"ctrl": nc, "n": ns, "t": int(time.time())}
        dirty[0] = True
    discord("\n".join(L))

def resumen_loop():
    hecho = None
    while True:
        time.sleep(60)
        lt = time.localtime()
        if lt.tm_hour == CFG["resumen_hora"] and hecho != lt.tm_yday:
            hecho = lt.tm_yday
            u_ = (DB.get("resumen_ayer") or {}).get("t")
            ul = time.localtime(u_) if u_ else None
            if ul and ul[:3] == lt[:3] and ul.tm_hour >= CFG["resumen_hora"]:   # v12.17: ya se mando antes de reiniciar
                continue
            resumen()

# ---------- v12.1: orden de importancia para el radar ESP32 (solo le caben 140) ----------
# 1) conflicto, retirada, influencia baja o posible ataque; 2) controlados; 3) el resto. Dentro de cada grupo, mas influencia primero.
# Solo cambia el orden de las claves en el JSON subido: la web y el panel ordenan por su cuenta.
_GRAVES = {"War", "CivilWar", "Election", "Retreat"}
def orden_sistemas(S):
    at = set(((DB.get("ataques") or {}).get("act") or {}).keys())
    def prio(it):
        n, v = it
        if v.get("fuera") or v.get("inf") is None:
            return (3, 0)
        est = set(v.get("activos") or []) | set(v.get("pendientes") or [])
        grave = any(not c.get("terminado") for c in v.get("conflictos") or []) or bool(est & _GRAVES) or n in at or (v.get("inf") or 0) < 5
        return (0 if grave else 1 if v.get("ctrl") else 2, -(v.get("inf") or 0))
    return dict(sorted(S.items(), key=prio))

# ---------- subida a GitHub (todos los paneles leen de ahi) ----------
hist_up = [0, None]                                  # v12.5: hora y huella de la ultima subida de historial.json

def gh_loop():
    tf = os.path.join(HERE, "github_token.txt")
    last_h, last_t = None, 0
    api = f"https://api.github.com/repos/{CFG['github']}/contents/faccion.json"
    time.sleep(60)
    while True:
        try:
            token = open(tf).read().strip()
        except OSError:
            token = ""
        if token:
            with lock:
                h = hashlib.md5((json.dumps(DB["sistemas"], sort_keys=True) + str(DB.get("tick_global")) + str(DB.get("tick_prox")) + json.dumps(DB.get("thargoides"), sort_keys=True)
                                 + json.dumps(DB.get("expansion"), sort_keys=True) + json.dumps(DB.get("codice"), sort_keys=True)
                                 + json.dumps(DB.get("ataques"), sort_keys=True) + json.dumps(DB.get("conflictos_hist"), sort_keys=True)
                                 + json.dumps(DB.get("rivales"), sort_keys=True) + json.dumps(DB.get("vecinos"), sort_keys=True)
                                 + json.dumps(DB.get("noticias")) + json.dumps(DB.get("raxxla")) + str((DB.get("servidor") or {}).get("st")) + json.dumps(DB.get("fija")) + json.dumps(DB.get("hemeroteca"))).encode()).hexdigest()
                DB["t"] = time.time()                    # v11.7.1: siempre con la hora de la subida
                body = json.dumps(dict(DB, sistemas=orden_sistemas(DB["sistemas"])), ensure_ascii=False, separators=(",", ":"))   # v11.3: compacto; v12.1: ordenado
            if h != last_h or time.time() - last_t > 6 * 3600:
                hdr = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                       "User-Agent": "PanelEliteRPi-escucha/1.0", "X-GitHub-Api-Version": "2022-11-28"}
                try:
                    sha = None
                    try:
                        with urllib.request.urlopen(urllib.request.Request(api, headers=hdr), timeout=20) as r:
                            sha = json.loads(r.read().decode()).get("sha")
                    except urllib.error.HTTPError as e:
                        if e.code != 404:
                            raise
                    put = {"message": "Datos " + time.strftime("%d/%m/%Y %H:%M"),
                           "content": base64.b64encode(body.encode("utf-8")).decode()}
                    if sha:
                        put["sha"] = sha
                    req = urllib.request.Request(api, data=json.dumps(put).encode(), headers=hdr, method="PUT")
                    urllib.request.urlopen(req, timeout=30).read()
                    last_h, last_t = h, time.time()
                    log("GitHub: faccion.json subido")
                except Exception as e:
                    log("GitHub:", e)
            if time.time() - hist_up[0] > 3600:          # v12.5: historial.json, como mucho una vez por hora
                try:
                    body_h = hist_texto()
                    hh = hashlib.md5(body_h.split(',"t":')[0].encode()).hexdigest()
                    if hh != hist_up[1]:
                        hdr = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                               "User-Agent": "PanelEliteRPi-escucha/1.0", "X-GitHub-Api-Version": "2022-11-28"}
                        api_h = f"https://api.github.com/repos/{CFG['github']}/contents/historial.json"
                        sha = None
                        try:
                            with urllib.request.urlopen(urllib.request.Request(api_h, headers=hdr), timeout=20) as r:
                                sha = json.loads(r.read().decode()).get("sha")
                        except urllib.error.HTTPError as e:
                            if e.code != 404:
                                raise
                        put = {"message": "Historial " + time.strftime("%d/%m/%Y %H:%M"),
                               "content": base64.b64encode(body_h.encode("utf-8")).decode()}
                        if sha:
                            put["sha"] = sha
                        req = urllib.request.Request(api_h, data=json.dumps(put).encode(), headers=hdr, method="PUT")
                        urllib.request.urlopen(req, timeout=60).read()
                        hist_up[1] = hh
                        log(f"GitHub: historial.json subido ({len(body_h) // 1024} KB)")
                    hist_up[0] = time.time()
                except Exception as e:
                    log("GitHub historial:", e)
        time.sleep(CFG["github_min"] * 60)


# ---------- actividad (v3): trafico, zonas de conflicto, portanaves y Powerplay de alrededor ----------
import math, re as _re
FAC_B = FAC.encode("utf-8")
NAMES = {"b": [], "t": 0}
TRAF_FILE = os.path.join(HERE, "trafico.json")
TRAF = {k: {d: set(v) for d, v in dd.items()} for k, dd in (lee_json(TRAF_FILE) or {}).items()}
CALLSIGN = _re.compile(r"\b([A-Z0-9]{3}-[A-Z0-9]{3})\b")
ZONA_LY = 20.0

def mis_sistemas():
    if time.time() - NAMES["t"] > 60:
        with lock:
            NAMES["b"] = [(n.encode("utf-8"), n) for n, v in DB["sistemas"].items() if not v.get("fuera")]
            NAMES["tg"] = [n.encode("utf-8") for n in DB.get("thargoides") or {}]
            NAMES["mid"] = {e.get("mid"): (n, en) for n, v in DB["sistemas"].items() if not v.get("fuera")
                            for en, e in (v.get("estaciones") or {}).items() if e.get("mid")}
        NAMES["t"] = time.time()
    return NAMES["b"]

def cerca(pos):
    if not pos:
        return False
    with lock:
        P_ = [v.get("pos") for v in DB["sistemas"].values() if v.get("pos") and not v.get("fuera")]
    return any(math.dist(pos, q) <= ZONA_LY for q in P_ if None not in q)

def traf_save():
    try:
        with lock:                                       # v12.17: que no cambie mientras se copia
            txt = json.dumps({k: {d: sorted(v) for d, v in dd.items()} for k, dd in TRAF.items()})
        guarda(TRAF_FILE, txt)
        guarda(TRAF_FILE + ".bak", txt)
    except OSError as e:
        log("trafico:", e)

# ---------- v12.5: historial.json (se sube aparte a GitHub, para no engordar faccion.json ni el radar) ----------
# rivales:    {sistema: {faccion: [[hora, %], ...]}}   un punto cada vez que cambia, 60 dias (+ el valor de antes)
# zonas:      {sistema: {"aaaa-mm-dd": ["High", "Med", "Low"]}}   niveles de zona de conflicto vistos ese dia
# portanaves: {sistema: {"XXX-XXX": {"n": nombre, "d": primera vez, "u": ultima vez}}}
HIST_FILE = os.path.join(HERE, "historial.json")
HIST_DIAS = 60
HIST = lee_json(HIST_FILE, "historial.json") or {}
for _k in ("rivales", "zonas", "portanaves"):
    HIST.setdefault(_k, {})
hist_dirty = [False]

def hist_rivales(sysname, todas, t):
    """Se llama con el cerrojo cogido, con las facciones de un dato nuevo del sistema."""
    hr = HIST["rivales"].setdefault(sysname, {})
    for x in todas or []:
        if x.get("n") == FAC or not x.get("inf"):
            continue
        h = hr.setdefault(x["n"], [])
        if not h or (abs(h[-1][1] - x["inf"]) >= 0.01 and t > h[-1][0]):
            h.append([int(t), x["inf"]]); hist_dirty[0] = True

def hist_zona(sysname, lv, ts):
    z = HIST["zonas"].setdefault(sysname, {}).setdefault(_dia(ts), [])
    if lv not in z:
        z.append(lv); z.sort(key=["High", "Med", "Low"].index); hist_dirty[0] = True

def hist_pn(sysname, cs, nombre, ts):
    hp = HIST["portanaves"].setdefault(sysname, {})
    o = hp.get(cs)
    if not o:
        hp[cs] = {"n": nombre, "d": int(ts), "u": int(ts)}
    elif ts > o["u"] or ts < o["d"]:
        o["d"], o["u"] = min(o["d"], int(ts)), max(o["u"], int(ts))
    else:
        return
    hist_dirty[0] = True

def hist_limpia():
    """Se llama con el cerrojo cogido: fuera lo de mas de 60 dias (de los rivales se deja el valor de antes)."""
    desde = time.time() - HIST_DIAS * 86400
    lim = _dia(desde)
    for n, hr in HIST["rivales"].items():
        for f_, h in list(hr.items()):
            viejo = [p for p in h if p[0] < desde]
            if len(viejo) > 1:
                hr[f_] = viejo[-1:] + [p for p in h if p[0] >= desde]
            if hr[f_][-1][0] < desde:                    # faccion sin datos en 60 dias (se fue del sistema)
                hr.pop(f_)
    for n, hz in HIST["zonas"].items():
        for d in [d for d in hz if d <= lim]:
            hz.pop(d)
    for n, hp in HIST["portanaves"].items():
        for cs in [cs for cs, v in hp.items() if v["u"] < desde]:
            hp.pop(cs)
    for k in ("rivales", "zonas", "portanaves"):
        HIST[k] = {n: v for n, v in HIST[k].items() if v}

def hist_texto():
    with lock:
        hist_limpia()
        return json.dumps(dict(HIST, t=int(time.time())), ensure_ascii=False, separators=(",", ":"))

def hist_save():
    try:
        txt = hist_texto()
        guarda(HIST_FILE, txt)
        guarda(HIST_FILE + ".bak", txt)
        hist_dirty[0] = False
    except OSError as e:
        log("historial:", e)

# ---------- guerra thargoide (v7) ----------
# Los FSDJump/Location/CarrierJump traen "ThargoidWar" si el sistema esta en guerra con los thargoides.
# Sistemas propios: campo "thargoid" en el sistema. Sistemas a menos de 20 al: DB["thargoides"].
TG_ES = {"Thargoid_Probing": "Alerta", "Thargoid_Harvest": "Invasión", "Thargoid_Controlled": "Controlado",
         "Thargoid_Stronghold": "Fortaleza titán", "Thargoid_Recovery": "Recuperación"}

def _tg_dato(tw, t):
    return {"estado": tw.get("CurrentState") or "", "exito": tw.get("NextStateSuccess") or "",
            "fallo": tw.get("NextStateFailure") or "", "logrado": bool(tw.get("SuccessStateReached")),
            "prog": round((tw.get("WarProgress") or 0) * 100, 1), "puertos": tw.get("RemainingPorts"),
            "quedan": tw.get("EstimatedRemainingTime") or "", "t": t}

def _mas_cerca(pos):
    """(distancia, sistema propio mas cercano) o None"""
    with lock:
        P_ = [(n, v["pos"]) for n, v in DB["sistemas"].items() if v.get("pos") and not v.get("fuera") and None not in v["pos"]]
    return min(((math.dist(pos, q), n) for n, q in P_), default=None)

def thargoides(sname, m, mine, t):
    tw = m.get("ThargoidWar") or {}
    est = tw.get("CurrentState") or ""
    pos = m.get("StarPos")
    lab = TG_ES.get(est, est)
    extra = f" · progreso {tw.get('WarProgress', 0) * 100:.0f} %".replace(".", ",") if est and tw.get("WarProgress") is not None else ""
    aviso = None
    if mine and not mine.get("fuera"):
        with lock:
            o = mine.get("thargoid") or {}
            if o.get("t", 0) > t:
                return                                   # dato mas viejo que el que tengo
            old = o.get("estado") or ""
            if est:
                mine["thargoid"] = _tg_dato(tw, t); dirty[0] = True
            elif o:
                mine.pop("thargoid", None); dirty[0] = True
        if est != old:
            aviso = f"👾 **{sname}**: " + (f"thargoides · {lab}{extra}" if est else "ya no hay thargoides")
    elif sname and pos and None not in pos:
        with lock:
            z = DB.setdefault("thargoides", {})
            o = z.get(sname) or {}
        if o.get("t", 0) > t:
            return
        if not est:
            if o:
                with lock:
                    z.pop(sname, None); dirty[0] = True
                NAMES["t"] = 0
                aviso = f"👾 **{sname}** (a {o.get('ly')} al de {o.get('junto')}): ya no hay thargoides"
        else:
            mc = _mas_cerca(pos)
            if not mc or mc[0] > ZONA_LY:
                return
            with lock:
                z[sname] = dict(_tg_dato(tw, t), pos=pos, junto=mc[1], ly=round(mc[0], 1)); dirty[0] = True
            if not o:
                NAMES["t"] = 0
            if est != (o.get("estado") or ""):
                aviso = f"👾 Thargoides a {mc[0]:.0f} al de **{mc[1]}**: {lab} en **{sname}**{extra}"
    if aviso:
        log(aviso.replace("**", ""))
        discord(aviso)

# ---------- filtro de datos sospechosos (v6) ----------
# Cualquiera puede mandar mensajes a EDDN. Antes de aceptar un dato se comprueba que tenga sentido;
# si es raro se descarta, y si es un salto grande de influencia se espera a que otro piloto lo confirme.
SALTO_MAX = 20.0                 # puntos de influencia de CDSN entre dos datos de menos de 48 h
SOSP = {}                        # sistema -> {"firma", "uid", "t"} dato raro esperando confirmacion
_avisado = {}                    # sistema -> hora del ultimo aviso (uno cada 6 h como mucho)

def aviso_sosp(sname, motivo):
    with lock:
        DB["eddn"]["descartados"] = DB["eddn"].get("descartados", 0) + 1
    log(f"Dato sospechoso en {sname}: {motivo}")
    if time.time() - _avisado.get(sname, 0) > 6 * 3600:
        _avisado[sname] = time.time()
        discord(f"🛡️ **{sname}**: dato de EDDN descartado por sospechoso ({motivo})")

def sospechoso(sname, m, hdr, t, mine):
    """Devuelve el motivo si el dato no es fiable, o None si se puede usar."""
    if t > time.time() + 600:
        return "fecha en el futuro"
    facs = m.get("Factions") or []
    infs = [x.get("Influence") for x in facs]
    if any(not isinstance(v, (int, float)) or v < 0 or v > 1 for v in infs):
        return "influencias fuera de rango"
    if facs and not 0.97 <= sum(infs) <= 1.03:
        return f"las influencias suman {sum(infs) * 100:.0f} %"
    if len({x.get("Name") for x in facs}) != len(facs):
        return "facciones repetidas"
    if not mine or mine.get("fuera"):
        return None
    pos, p0 = m.get("StarPos"), mine.get("pos")
    if pos and p0 and max(abs(a - b) for a, b in zip(pos, p0)) > 1:
        return "el sistema ha cambiado de coordenadas"
    me = next((x for x in facs if x.get("Name") == FAC), None)
    if me is None or mine.get("inf") is None:
        return None
    salto = abs(me["Influence"] * 100 - mine["inf"])
    if salto < SALTO_MAX or t - (mine.get("t") or 0) > 48 * 3600:
        return None
    # salto grande: hace falta que otro piloto mande lo mismo
    firma = _firma([{"n": x.get("Name"), "inf": round((x.get("Influence") or 0) * 100, 2)} for x in facs])
    uid = str(hdr.get("uploaderID") or "")[:12]
    p = SOSP.get(sname)
    if p and p["firma"] == firma and p["uid"] != uid and t - p["t"] < 48 * 3600:
        SOSP.pop(sname, None)
        log(f"{sname}: salto de {salto:.1f} puntos confirmado por otro piloto")
        return None
    if not p or p["firma"] != firma:
        SOSP[sname] = {"firma": firma, "uid": uid, "t": t}
        return f"salto de {salto:.1f} puntos de influencia, esperando a que otro piloto lo confirme"
    return "pendiente de confirmar"

# ---------- mas datos de EDDN (v8) ----------
# Campos nuevos (solo se añaden): en cada sistema "rach"/"rivales", "saltos", "rutas", "estaciones";
# en la raiz "expansion" y "codice"; en cada portanaves "d" (desde cuando esta).
_pico = {}                       # sistema -> hora del ultimo aviso de pico de saltos

def _dia(t):
    return time.strftime("%Y-%m-%d", time.gmtime(t))

def saltos(sname, mine, t):
    """Saltos (FSDJump) que llegan al sistema, por hora UTC; avisa si hay un pico."""
    h = int(t // 3600 * 3600)
    with lock:
        s = {int(k): v for k, v in (mine.get("saltos") or {}).items()}
        s[h] = s.get(h, 0) + 1
        s = dict(sorted(s.items())[-48:])
        mine["saltos"] = {str(k): v for k, v in s.items()}
        hd = {k: list(v) for k, v in (mine.get("hdia") or {}).items()}   # v11: saltos por dia y hora UTC (28 dias desde v11.3)
        L_ = hd.setdefault(_dia(t), [0] * 24); L_[time.gmtime(t).tm_hour] += 1
        lim_ = _dia(time.time() - 28 * 86400)
        mine["hdia"] = dict(sorted((k, v) for k, v in hd.items() if k > lim_)); dirty[0] = True   # v11.3: 28 dias
    cur = s.get(h, 0)
    media = sum(s.get(h - 3600 * k, 0) for k in range(1, 25)) / 24
    if cur == max(10, math.ceil(3 * media)) and time.time() - t < 7200 and time.time() - _pico.get(sname, 0) > 6 * 3600:
        _pico[sname] = time.time()
        discord(f"📈 **{sname}**: {cur} saltos esta hora (lo normal son {media:.0f})")

def rutas(m, t):
    """Rutas trazadas (NavRoute) que pasan por tus sistemas, por dia."""
    vistos = set()
    with lock:
        for k, p in enumerate(m.get("Route") or []):
            n = p.get("StarSystem"); mine = DB["sistemas"].get(n)
            if k == 0 or n in vistos or not mine or mine.get("fuera"):
                continue
            vistos.add(n)
            r_ = dict(mine.get("rutas") or {}); r_[_dia(t)] = r_.get(_dia(t), 0) + 1
            mine["rutas"] = dict(sorted(r_.items())[-8:]); dirty[0] = True

def limpia_eco(x):
    return _re.sub(r"^\$economy_|;$", "", x or "").replace("_", " ")

def _es_portanaves(nm, tipo=""):
    return tipo == "FleetCarrier" or bool(CALLSIGN.fullmatch(nm or ""))

EST_ES = {"UnderRepairs": "En reparación", "Damaged": "Dañada", "Abandoned": "Abandonada", "UnderAttack": "Bajo ataque",
          "Construction": "En construcción", "Evacuated": "Evacuada"}

def _obra(nm, tipo):
    """v11.1: nombre final de la obra ('Planetary Construction Site: X' -> 'X') o None si no es una obra"""
    if "ConstructionDepot" in (tipo or "") or "Construction Site" in (nm or ""):
        return nm.split(":", 1)[1].strip() if ":" in nm else nm
    return None

def estacion(sname, m, mine, t):
    """Docked / Location atracado: dueño, tipo, distancia, plataformas y estado de la estacion."""
    nm = m.get("StationName")
    if not nm or _es_portanaves(nm, m.get("StationType") or ""):
        return
    f = (m.get("StationFaction") or {}).get("Name") or ""
    with lock:
        E = mine.setdefault("estaciones", {})
        o = E.get(nm) or {}
        if o.get("t", 0) > t:
            return
        e = dict(o)
        e.update({"f": f or o.get("f") or "", "tipo": m.get("StationType") or o.get("tipo") or "", "t": t})
        if m.get("event") == "Docked":                    # v11: el estado solo lo trae bien el Docked
            if (m.get("StationState") or "") != (o.get("estado") or ""):
                e["estado_t"] = t
            e["estado"] = m.get("StationState") or ""
        if m.get("StationServices"): e["serv"] = len(m["StationServices"])
        ec = m.get("StationEconomies") or []
        if ec: e["eco"] = ec[0].get("Name_Localised") or limpia_eco(ec[0].get("Name"))
        if m.get("DistFromStarLS") is not None: e["ls"] = round(m["DistFromStarLS"])
        if m.get("LandingPads"): e["pads"] = m["LandingPads"]
        if m.get("MarketID"): e["mid"] = m["MarketID"]
        fin_ = _obra(nm, e.get("tipo"))                  # v11.1: obras
        nueva_obra, terminada = False, None
        if fin_:
            e["obra"] = fin_
            nueva_obra = not o and not any(x.get("obra") == fin_ for k_, x in E.items() if k_ != nm)
        else:
            e.pop("obra", None)
            for k_, x in list(E.items()):                # la estacion terminada sustituye a su obra
                if x.get("obra") == nm and k_ != nm:
                    E.pop(k_, None); terminada = k_
        E[nm] = e; dirty[0] = True
    if nueva_obra and time.time() - t < 3 * 86400:
        txt = f"🏗️ **{sname}**: nueva obra **{fin_}** ({'planetaria' if 'Planetary' in (e.get('tipo') or nm) else 'orbital'})"
        log(txt.replace("**", "")); discord(txt)
    if terminada:
        txt = f"🎉 **{sname}**: terminada la obra **{nm}** · ahora es de **{f or '?'}**"
        log(txt.replace("**", "")); discord(txt)
    if e.get("mid") and not o.get("mid"):
        NAMES["t"] = 0
    eo, en = o.get("estado") or "", e.get("estado") or ""
    if m.get("event") == "Docked" and o and eo != en and (e.get("f") == FAC or en in ("UnderAttack", "Damaged")):
        txt = (f"🏚️ **{sname}**: la estación **{nm}** está {EST_ES.get(en, en).lower()}" if en
               else f"🏗️ **{sname}**: la estación **{nm}** vuelve a la normalidad (antes {EST_ES.get(eo, eo).lower()})")
        log(txt.replace("**", "")); discord(txt)
    of = o.get("f")
    if of and f and of != f and FAC in (of, f):
        txt = (f"🏳️ **{sname}**: **{FAC}** gana la estación **{nm}** (antes de {of})" if f == FAC
               else f"🏴 **{sname}**: **{FAC}** pierde la estación **{nm}** (ahora es de {f})")
        log(txt.replace("**", "")); discord(txt)

def atraque(m, sch, t):
    """Atraques concedidos y denegados por dia en tus estaciones (se buscan por MarketID)."""
    mis_sistemas()
    ref = (NAMES.get("mid") or {}).get(m.get("MarketID"))
    if not ref:
        return
    sname, nm = ref
    with lock:
        e = ((DB["sistemas"].get(sname) or {}).get("estaciones") or {}).get(nm)
        if e is None:
            return
        a = dict(e.get("atq") or {}); d = dict(a.get(_dia(t)) or {"ok": 0, "no": 0})
        if "/dockinggranted/" in sch:
            d["ok"] += 1
        else:
            d["no"] += 1
            neg = dict(e.get("neg") or {}); r_ = m.get("Reason") or "?"; neg[r_] = neg.get(r_, 0) + 1; e["neg"] = neg
        a[_dia(t)] = d
        e["atq"] = dict(sorted(a.items())[-8:]); dirty[0] = True

# v12.6: mineria. Minerales que se miran en el mercado (nombre de EDDN -> nombre en el juego)
MINERALES = {"platinum": "Platinum", "painite": "Painite", "osmium": "Osmium", "lowtemperaturediamond": "LTD",
             "rhodplumsite": "Rhodplumsite", "serendibite": "Serendibite", "monazite": "Monazite",
             "musgravite": "Musgravite", "grandidierite": "Grandidierite", "benitoite": "Benitoite",
             "alexandrite": "Alexandrite", "opal": "Void Opals", "tritium": "Tritium", "bromellite": "Bromellite"}
ANILLO = {"eRingClass_Metalic": "Metálico", "eRingClass_MetalRich": "Rico en metales",
          "eRingClass_Icy": "Hielo", "eRingClass_Rocky": "Rocoso"}
RESERVA = {"PristineResources": "Virgen", "MajorResources": "Grande", "CommonResources": "Común",
           "LowResources": "Baja", "DepletedResources": "Agotada"}

def mineria(sname, m, mine, t):
    """Anillos (Scan) y hotspots de los anillos (SAASignalsFound) de tus sistemas. Son datos fijos:
    se guardan una vez y solo se cambian si llega algo nuevo. anillos[anillo] = {c, res, t}, hot[anillo] = {mineral: n}."""
    with lock:
        if m.get("event") == "Scan":
            rings = [r for r in m.get("Rings") or [] if r.get("Name") and "Belt" not in r["Name"]]
            if not rings:
                return
            an = mine.setdefault("anillos", {})
            res = RESERVA.get(m.get("ReserveLevel") or "")
            nuevo = False
            for r in rings:
                cl = ANILLO.get(r.get("RingClass") or "")
                if not cl:
                    continue
                v = {"c": cl, "t": t}
                if res:
                    v["res"] = res
                if an.get(r["Name"], {}).get("c") != cl or (res and an.get(r["Name"], {}).get("res") != res):
                    nuevo = True
                an[r["Name"]] = {**an.get(r["Name"], {}), **v}
            if nuevo:
                dirty[0] = True
        else:
            body = m.get("BodyName") or ""
            if "Ring" not in body:
                return                                     # solo los anillos (los planetas son de exobiologia)
            sig = {(s_.get("Type") or "").replace("$SAA_SignalType_", "").strip("$;"): s_.get("Count", 1)
                   for s_ in m.get("Signals") or [] if s_.get("Type")}
            sig = {MINERALES.get(k.lower().replace(" ", ""), k): n for k, n in sig.items() if k}
            if not sig:
                return
            hot = mine.setdefault("hot", {})
            if {k: v for k, v in hot.get(body, {}).items() if k != "t"} != sig:
                hot[body] = {**sig, "t": t}
                dirty[0] = True

def mercado(m, mine, t, sch):
    """Mercado (mejores ventas, precios disparados, chollos), naves del astillero y n.º de modulos."""
    nm = m.get("stationName")
    if not nm or _es_portanaves(nm):
        return
    with lock:
        e = mine.setdefault("estaciones", {}).setdefault(nm, {"t": 0})
        if m.get("marketId") and not e.get("mid"):
            e["mid"] = m["marketId"]; NAMES["t"] = 0
        if "/commodity/" in sch:
            if (e.get("mer") or {}).get("t", 0) > t:
                return
            C = [c for c in m.get("commodities") or [] if c.get("name")]
            dem = [c for c in C if (c.get("demand") or 0) > 0 and c.get("sellPrice")]
            alta = [c for c in dem if c.get("meanPrice") and c["sellPrice"] >= 1.3 * c["meanPrice"]]
            bar = [c for c in C if (c.get("stock") or 0) > 0 and c.get("buyPrice") and c.get("meanPrice") and c["buyPrice"] <= 0.7 * c["meanPrice"]]
            mi_ = [{"n": MINERALES[c["name"].lower()], "p": c["sellPrice"], "d": c.get("demand")}   # v12.6
                   for c in dem if c["name"].lower() in MINERALES]
            e["mer"] = {"t": t, "n": len(C), "min": sorted(mi_, key=lambda x: -x["p"]),
                        "vende": [{"n": c["name"], "p": c["sellPrice"], "d": c.get("demand")} for c in sorted(dem, key=lambda c: -c["sellPrice"])[:12]],
                        "alta": [{"n": c["name"], "p": c["sellPrice"], "m": c["meanPrice"]} for c in sorted(alta, key=lambda c: -c["sellPrice"] / c["meanPrice"])[:5]],
                        "barato": [{"n": c["name"], "p": c["buyPrice"], "m": c["meanPrice"], "s": c.get("stock")} for c in sorted(bar, key=lambda c: c["buyPrice"] / c["meanPrice"])[:12]]}
        elif "/shipyard/" in sch:
            e["naves"], e["naves_t"] = sorted(m.get("ships") or []), t
        elif "/outfitting/" in sch:
            e["mods"], e["mods_t"] = len(m.get("modules") or []), t
        dirty[0] = True

def expansion(sname, m, t):
    """Sistemas habitados cerca de los tuyos, sin CDSN y con menos de 7 facciones."""
    pos, facs = m.get("StarPos"), m.get("Factions") or []
    if not sname or not pos or None in pos:
        return
    mc = _mas_cerca(pos)
    if not mc or mc[0] > CFG["expansion_ly"]:
        return
    with lock:
        z = DB.setdefault("expansion", {})
        o = z.get(sname) or {}
        if o.get("t", 0) > t:
            return
        if len(facs) >= 7 or any(x.get("Name") == FAC for x in facs) or not m.get("Population"):
            if z.pop(sname, None):
                dirty[0] = True
            return
        z[sname] = {"pos": pos, "ly": round(mc[0], 1), "junto": mc[1], "nfac": len(facs), "pob": m.get("Population"),
                    "ctrl_n": (m.get("SystemFaction") or {}).get("Name") or "", "t": t}
        dirty[0] = True

def _cx(s):
    s = _re.sub(r"^\$Codex_(Ent_|Category_|SubCategory_)?", "", s or "")
    return _re.sub(r"(_Name)?;$", "", s).replace("_", " ").strip()

def codice(m, t):
    """Entradas del codice a menos de 20 al de tus sistemas (las 30 ultimas)."""
    pos, sysn = m.get("StarPos"), m.get("System")
    if not pos or not sysn or None in pos:
        return
    mc = _mas_cerca(pos)
    if not mc or mc[0] > ZONA_LY:
        return
    n = _cx(m.get("Name"))
    with lock:
        L = [x for x in DB.get("codice") or [] if not (x.get("sys") == sysn and x.get("n") == n)]
        L.append({"sys": sysn, "n": n, "cat": _cx(m.get("Category")), "sub": _cx(m.get("SubCategory")),
                  "cuerpo": m.get("BodyName") or "", "junto": mc[1], "ly": round(mc[0], 1), "t": t})
        DB["codice"] = sorted(L, key=lambda x: -(x.get("t") or 0))[:30]; dirty[0] = True

# ---------- v12.14: ¿Dónde está RAXXLA? (La Crónica, en honor a MK1 EL PADRINO) ----------
# En toda la galaxia, sin distinguir mayusculas: raxxla, dark wheel, omphalos, soontill.
# DB["raxxla"] = {n: total desde el inicio, sem: ultimos 7 dias, lista: [50 mas recientes], dias: {AAAA-MM-DD: cuantas}}
# Un mismo nombre en el mismo sistema cuenta una vez al dia. Codice y cuerpo (nombre del juego): aviso 🔴 (v12.14.1: estaciones no).
RAX_B = _re.compile(rb"raxxla|dark[ _]?wheel|omphalos|soontill", _re.I)
RAX_RE = _re.compile(r"raxxla|dark[ _]?wheel|omphalos|soontill", _re.I)
RAX_JUEGO = {"codice": "entrada del códice", "cuerpo": "cuerpo"}   # v12.14.1: sin estaciones (nombre del arquitecto)
_rax_vistos = {}                                         # (sistema, nombre, dia) ya contados

def _rax_cand(m, sch):
    """[(tipo, nombre, hora)] de los campos donde se busca la palabra."""
    c = []
    if "/fsssignaldiscovered/" in sch:
        for sg in m.get("signals") or []:
            nm, ts = sg.get("SignalName") or "", iso2epoch(sg.get("timestamp"))
            if sg.get("SignalType") == "FleetCarrier" or (sg.get("IsStation") and CALLSIGN.search(nm)):
                c.append(("portanaves", nm, ts))
            elif sg.get("IsStation"):
                c.append(("estacion", nm, ts))
            else:
                c.append(("señal", nm, ts))
        return c
    if "/codexentry/" in sch:
        c += [("codice", m.get("Name_Localised") or _cx(m.get("Name")), 0), ("codice", m.get("NearestDestination"), 0)]
    if m.get("CarrierName"):                             # fcmaterials
        c.append(("portanaves", m["CarrierName"], 0))
    for k_ in ("StationName", "stationName"):
        nm = m.get(k_)
        if nm:
            c.append(("portanaves" if _es_portanaves(nm, m.get("StationType") or "") else "estacion", nm, 0))
    if "/approachsettlement/" in sch:
        c.append(("estacion", m.get("Name"), 0))
    for k_ in ("BodyName", "Body"):
        c.append(("cuerpo", m.get(k_), 0))
    return c

def raxxla(pkt):
    d = json.loads(pkt)
    sch = d.get("$schemaRef", "")
    gv = (d.get("header") or {}).get("gameversion") or ""
    if gv.startswith("3.") or "legacy" in gv.lower() or "/test" in sch:
        return
    m = d.get("message") or {}
    sysn = m.get("StarSystem") or m.get("systemName") or m.get("System") or ""
    pos = m.get("StarPos")
    pos = [round(x, 2) for x in pos] if pos and None not in pos else None
    t0 = iso2epoch(m.get("timestamp")) or int(time.time())
    avisos_ = []
    for tipo, nm, ts in _rax_cand(m, sch):
        mt = RAX_RE.search(nm or "")
        if not mt:
            continue
        pal = "dark wheel" if mt.group(0).lower().startswith("dark") else mt.group(0).lower()
        t = ts or t0
        if t > time.time() + 3600:
            continue                                     # fechas del futuro: basura
        k = (sysn.lower(), nm.lower(), _dia(t))
        with lock:
            R = DB.setdefault("raxxla", {"n": 0, "sem": 0, "lista": [], "dias": {}})
            if k in _rax_vistos or any((x.get("sys") or "").lower() == k[0] and (x.get("nombre") or "").lower() == k[1]
                                       and _dia(x.get("t") or 0) == k[2] for x in R["lista"]):
                continue
            _rax_vistos[k] = t
            R["n"] = R.get("n", 0) + 1
            R.setdefault("dias", {})[k[2]] = R["dias"].get(k[2], 0) + 1
            R["lista"].append({"id": R["n"], "t": t, "tipo": tipo, "nombre": nm, "sys": sysn, "pos": pos, "pal": pal})
            R["lista"] = sorted(R["lista"], key=lambda x: -(x.get("t") or 0))[:50]
            rax_sem(R); dirty[0] = True
        log(f"RAXXLA #{R['n']}: {tipo} «{nm}» en {sysn} ({pal})")
        if tipo in RAX_JUEGO and time.time() - t < 86400:
            avisos_.append(f"🔴 RAXXLA: anomalía en **{sysn}**: {RAX_JUEGO[tipo]} **{nm}** (palabra «{pal}»)")
    for a_ in avisos_:
        discord(a_)

def rax_sem(R):
    """Con el cerrojo cogido: cuenta de los ultimos 7 dias y limpieza."""
    lim = _dia(time.time() - 6 * 86400)
    R["dias"] = {k: v for k, v in (R.get("dias") or {}).items() if k >= _dia(time.time() - 8 * 86400)}
    R["sem"] = sum(v for k, v in R["dias"].items() if k >= lim)
    hoy = _dia(time.time() - 86400)
    for k in [k for k in _rax_vistos if k[2] < hoy]:
        _rax_vistos.pop(k, None)

# ---------- v11: alrededor y mas detalle ----------
# - "vecinos" (raiz): sistemas a menos de vecinos_ly (30 al) con facciones en expansion o retirada,
#   y a cuales de nuestros sistemas puede llegar cada expansion (menos de 7 facciones, a menos de expansion_ly).
# - "hsis" (sistema): cambios de poblacion y seguridad; "asent" (sistema): asentamientos de Odyssey y su dueño.
SEG_N = {"$SYSTEM_SECURITY_high;": 3, "$SYSTEM_SECURITY_medium;": 2, "$SYSTEM_SECURITY_low;": 1,
         "$GAlAXY_MAP_INFO_state_anarchy;": 0, "$GALAXY_MAP_INFO_state_anarchy;": 0, "$GALAXY_MAP_INFO_state_lawless;": 0}
SEG_ES = {3: "alta", 2: "media", 1: "baja", 0: "sin ley"}
_vec_avisado = {}                # (faccion, sistema) -> hora del ultimo aviso de expansion

def cambio_sis(sysname, old, new, t, src):
    """Se llama con el cerrojo cogido. Apunta los cambios de poblacion y seguridad (los 10 ultimos)."""
    if src != "EDDN" or (old or {}).get("src") != "EDDN":   # EDSM escribe la seguridad de otra forma
        return
    a, b = (old or {}).get("sis") or {}, new.get("sis") or {}
    if not a or not b or (a.get("pob") == b.get("pob") and a.get("seg") == b.get("seg")):
        return
    if b.get("pob") is None or b.get("seg") is None:
        return
    h = [list(x) for x in new.get("hsis") or []]
    if not h and a.get("pob") is not None:
        h.append([int((old or {}).get("t") or t), a.get("pob"), a.get("seg")])
    h.append([int(t), b.get("pob"), b.get("seg")])
    new["hsis"] = h[-10:]
    so, sn = SEG_N.get(a.get("seg")), SEG_N.get(b.get("seg"))
    if so is not None and sn is not None and so != sn:
        discord(f"{'🔻' if sn < so else '🔺'} **{sysname}**: la seguridad pasa de {SEG_ES[so]} a **{SEG_ES[sn]}**")
    if a.get("pob") and b.get("pob") and abs(b["pob"] - a["pob"]) >= 0.05 * a["pob"]:
        discord(f"👥 **{sysname}**: la población cambia un {100 * (b['pob'] - a['pob']) / a['pob']:+.0f} %".replace(".", ","))

def asentamiento(sname, m, mine, t):
    """ApproachSettlement: asentamientos de Odyssey en nuestros sistemas y su dueño."""
    nm = m.get("Name_Localised") or m.get("Name") or ""
    f = (m.get("StationFaction") or {}).get("Name") or ""
    if not nm or nm.startswith("$") or not f:
        return                                           # ruinas, sitios guardianes... (sin dueño)
    with lock:
        A = mine.setdefault("asent", {})
        o = A.get(nm) or {}
        if o.get("t", 0) > t:
            return
        A[nm] = {"f": f, "cuerpo": m.get("BodyName") or o.get("cuerpo") or "", "mid": m.get("MarketID") or o.get("mid"),
                 "eco": limpia_eco((m.get("StationEconomy") or "")) or o.get("eco") or "", "t": t}
        if len(A) > 40:                                  # los 40 mas recientes
            for k in sorted(A, key=lambda k: A[k].get("t") or 0)[:-40]:
                A.pop(k, None)
        dirty[0] = True
    of = o.get("f")
    if of and of != f and FAC in (of, f):
        txt = (f"🏕️ **{sname}**: **{FAC}** gana el asentamiento **{nm}** (antes de {of})" if f == FAC
               else f"🏕️ **{sname}**: **{FAC}** pierde el asentamiento **{nm}** (ahora es de {f})")
        log(txt.replace("**", "")); discord(txt)

def vecinos(sname, m, t, propio=False):
    """Facciones en expansion o retirada en un sistema (nuestro o a menos de vecinos_ly)."""
    pos, facs = m.get("StarPos"), m.get("Factions") or []
    if not sname or not pos or None in pos:
        return
    if propio:
        ly, junto = 0.0, sname
    else:
        mc = _mas_cerca(pos)
        if not mc or mc[0] > CFG["vecinos_ly"]:
            return
        ly, junto = mc
    est = lambda x, s_: "act" if s_ in [y.get("State") for y in x.get("ActiveStates") or []] else \
                        "pend" if s_ in [y.get("State") for y in x.get("PendingStates") or []] else ""
    exp = [{"n": x["Name"], "inf": round((x.get("Influence") or 0) * 100, 1), "est": est(x, "Expansion")}
           for x in facs if x.get("Name") and x["Name"] != FAC and est(x, "Expansion")]
    ret = [{"n": x["Name"], "inf": round((x.get("Influence") or 0) * 100, 1), "est": est(x, "Retreat")}
           for x in facs if x.get("Name") and x["Name"] != FAC and est(x, "Retreat")
           and (x.get("Influence") or 0) * 100 < 2.5]                 # v12.11: por encima del 2,5 % la retirada se cancela
    msgs = []
    with lock:
        V = DB.setdefault("vecinos", {})
        o = V.get(sname) or {}
        if o.get("t", 0) > t:
            return
        A = DB.setdefault("vec_av", {})                   # v11.8: expansiones ya publicadas, una por faccion
        en_exp = {e_["n"] for e_ in exp}
        for x in facs:                                    # v11.8.1: la expansion es de cada sistema: termina cuando acaba en todos donde se vio
            n_ = x.get("Name")
            a_ = A.get(n_)
            if a_ and n_ not in en_exp and sname in a_["orig"] and t > a_["ult"] and time.time() - t < 6 * 3600:
                a_["orig"].remove(sname); dirty[0] = True
                if not a_["orig"]:
                    A.pop(n_)
                    msgs.append(f"🛸 **{n_}** terminó su expansión")
        if not exp and not ret:
            if V.pop(sname, None):
                dirty[0] = True
            exp = None                                    # v11.8: sin nada que guardar, pero se publica lo que haya terminado
    if exp is None:
        for m_ in msgs:
            log(m_.replace("**", "")); cronica(m_)
        return
    with lock:
        for e_ in exp:                                    # a que sistemas nuestros puede llegar
            obj = []
            for n, v in DB["sistemas"].items():
                if n == sname or v.get("fuera") or not v.get("pos") or None in v["pos"]:
                    continue
                d_ = math.dist(pos, v["pos"])
                noms = {x.get("n") for x in v.get("todas") or []}
                if d_ <= CFG["expansion_ly"] and len(noms) < 7 and e_["n"] not in noms:
                    obj.append([n, round(d_, 1)])
            e_["obj"] = sorted(obj, key=lambda x: x[1])[:12]
        exp_g = [e_ for e_ in exp if e_["obj"] or propio]  # v12.7: en faccion.json solo las que alcanzan un sistema nuestro
        if exp_g or ret:
            V[sname] = {"pos": pos, "ly": round(ly, 1), "junto": junto, "propio": propio, "nfac": len(facs),
                        "exp": exp_g, "ret": ret, "t": t}
        else:
            V.pop(sname, None)
        dirty[0] = True
        for e_ in exp:                                    # v11.8: una sola noticia por faccion (antes una por sistema de origen)
            a_ = A.get(e_["n"])
            if a_:
                if t > a_["ult"]:
                    a_["ult"] = int(t)
                if sname not in a_["orig"]:
                    a_["orig"] = (a_["orig"] + [sname])[-30:]
                for n, d in e_["obj"]:
                    if n not in a_["obj"]:
                        a_["obj"][n] = d
                continue
            if not e_["obj"] or time.time() - t > 6 * 3600:
                continue
            A[e_["n"]] = {"ini": int(t), "ult": int(t), "orig": [sname], "obj": {n: d for n, d in e_["obj"]}}
            donde = "" if propio else f" (vista en **{sname}**, a {ly:.0f} al de **{junto}**)"
            msgs.append(f"🛸 **{e_['n']}** está en expansión{donde} · puede llegar a "
                        + ", ".join(f"{n} ({d:.0f} al)" for n, d in e_["obj"][:5])
                        + (f" y {len(e_['obj']) - 5} más" if len(e_["obj"]) > 5 else ""))
    for m_ in msgs:
        log(m_.replace("**", "")); cronica(m_)           # v11.8: lo de otras facciones solo en La Cronica (no Discord)

def process(pkt):
    if RAX_B.search(pkt):                                # v12.14: ¿Dónde está RAXXLA? (toda la galaxia)
        try:
            raxxla(pkt)
        except Exception as e:
            log("RAXXLA:", e)
    hit = next((n for b_, n in mis_sistemas() if b_ in pkt), None)
    pp_ = b'"ControllingPower"' in pkt or b'"Powers"' in pkt
    tg_ = b'"ThargoidWar"' in pkt or any(b_ in pkt for b_ in NAMES.get("tg") or [])
    otros_ = b'"Factions"' in pkt or b"/codexentry/" in pkt or b"/docking" in pkt      # v8
    if not hit and FAC_B not in pkt and not pp_ and not tg_ and not otros_:
        return                                           # rapido: no es de ningun sistema que interese
    d = json.loads(pkt)
    sch = d.get("$schemaRef", "")
    hdr = d.get("header") or {}
    gv = hdr.get("gameversion") or ""
    if gv.startswith("3.") or "legacy" in gv.lower() or "/test" in sch:
        return                                           # galaxia antigua (Horizons 3.8) o pruebas
    m = d.get("message") or {}
    sname = m.get("StarSystem") or m.get("systemName")
    t = iso2epoch(m.get("timestamp")) or int(time.time())
    if "/dockinggranted/" in sch or "/dockingdenied/" in sch:   # v8: atraques en tus estaciones
        atraque(m, sch, t); return
    if "/codexentry/" in sch:                             # v8: descubrimientos del codice cerca
        codice(m, t); return
    if "/navroute/" in sch:                               # v8: rutas que pasan por tus sistemas
        if hit: rutas(m, t)
        return
    with lock:
        mine = DB["sistemas"].get(sname) if sname else None
    # trafico: comandantes distintos por dia (id anonimo de EDDN)
    if mine and not mine.get("fuera") and hdr.get("uploaderID") and abs(time.time() - t) < 36 * 3600:   # v11.4.1: sin fechas basura
        day = time.strftime("%Y-%m-%d", time.gmtime(t))
        uid = str(hdr["uploaderID"])[:12]
        with lock:                                       # v12.17: TRAF solo se toca con el cerrojo
            dd = TRAF.setdefault(sname, {})
            ids = dd.setdefault(day, set())
            if uid not in ids:
                ids.add(uid)
                for old_ in sorted(dd)[:-9]:             # 9 dias: hoy, ayer y 7 para la media del pico
                    dd.pop(old_, None)
                tr_ = dict(mine.get("trafico") or {})    # v11.3: los numeros se guardan 60 dias (los ids solo 9)
                tr_.update({k: len(v) for k, v in dd.items()})
                lim_ = _dia(time.time() - 60 * 86400)
                mine["trafico"] = dict(sorted((k, v) for k, v in tr_.items() if k > lim_))
                dirty[0] = True
    if "/approachsettlement/" in sch:                    # v11: asentamientos de Odyssey
        if mine and not mine.get("fuera"): asentamiento(sname, m, mine, t)
        return
    # senales: zonas de conflicto y portanaves
    if mine and "/fsssignaldiscovered/" in sch:
        for sg in m.get("signals") or []:
            nm = sg.get("SignalName") or ""
            ts = iso2epoch(sg.get("timestamp")) or t
            with lock:
                if "Warzone_PointRace" in nm:
                    lv = "High" if "High" in nm else "Med" if "Med" in nm else "Low"
                    zc = {z["n"]: z for z in mine.get("zc") or [] if time.time() - z["t"] < 86400}
                    zc[nm] = {"n": nm, "i": lv, "t": ts}
                    mine["zc"] = sorted(zc.values(), key=lambda z: -z["t"])[:8]
                    hist_zona(sname, lv, ts)             # v12.5
                    dirty[0] = True
                elif sg.get("SignalType") == "FleetCarrier" or (sg.get("IsStation") and CALLSIGN.search(nm)):
                    cs = CALLSIGN.search(nm)
                    if cs:
                        pn = {k: v for k, v in (mine.get("pn") or {}).items() if time.time() - v["t"] < 7 * 86400}
                        pn[cs.group(1)] = {"n": nm.replace(cs.group(1), "").strip(), "t": ts,
                                           "d": (pn.get(cs.group(1)) or {}).get("d") or ts}   # v8: desde cuando esta
                        mine["pn"] = pn
                        hist_pn(sname, cs.group(1), pn[cs.group(1)]["n"], ts)   # v12.5
                        dirty[0] = True
        return
    vivo = mine and not mine.get("fuera")
    if vivo and any(x in sch for x in ("/commodity/", "/shipyard/", "/outfitting/")):
        mercado(m, mine, t, sch); return                  # v8: mercado, astillero y equipamiento
    if "/journal/" in sch and m.get("event") == "Docked":
        if vivo: estacion(sname, m, mine, t)              # v8: dueño y datos de la estacion
        return
    if vivo and "/journal/" in sch and m.get("event") in ("Scan", "SAASignalsFound"):
        mineria(sname, m, mine, t); return                # v12.6: anillos y hotspots
    if "/journal/" not in sch or m.get("event") not in ("FSDJump", "Location", "CarrierJump"):
        return
    if vivo and m.get("event") == "Location" and m.get("Docked"):
        estacion(sname, m, mine, t)
    if vivo and m.get("event") == "FSDJump" and abs(time.time() - t) < 36 * 3600:
        saltos(sname, mine, t)                            # v8: saltos por hora
    if not vivo and m.get("Factions") and FAC_B not in pkt:
        expansion(sname, m, t)                            # v8: candidatos para expandirse
        vecinos(sname, m, t)                              # v11: expansiones y retiradas de alrededor
    thargoides(sname, m, mine, t)                         # guerra thargoide (v7)
    # Powerplay de los sistemas a menos de 20 al de los tuyos
    if (m.get("ControllingPower") or m.get("Powers")) and cerca(m.get("StarPos")):
        with lock:
            DB.setdefault("zona", {})[sname] = {"pos": m.get("StarPos"), "pot": m.get("ControllingPower"), "est": m.get("PowerplayState"),
                                                 "prog": m.get("PowerplayStateControlProgress"), "pots": m.get("Powers") or [], "t": t}
            dirty[0] = True
    if FAC_B not in pkt or not m.get("Factions"):
        return
    motivo = sospechoso(sname, m, hdr, t, mine)
    if motivo:
        if motivo != "pendiente de confirmar":
            aviso_sosp(sname, motivo)
        return
    ex = {"pos": m.get("StarPos"),
          "sis": {"pob": m.get("Population"), "eco": m.get("SystemEconomy"), "eco2": m.get("SystemSecondEconomy"),
                  "seg": m.get("SystemSecurity"), "gov": m.get("SystemGovernment"), "alg": m.get("SystemAllegiance")},
          "pp": {"pot": m.get("ControllingPower"), "est": m.get("PowerplayState"), "prog": m.get("PowerplayStateControlProgress"),
                 "ref": m.get("PowerplayStateReinforcement"), "soc": m.get("PowerplayStateUndermining"),
                 "pots": m.get("Powers") or []}}
    if update(sname, t, m["Factions"], (m.get("SystemFaction") or {}).get("Name"), "EDDN", m.get("Conflicts"), ex):
        DB["eddn"]["mios"] += 1; DB["eddn"]["ultimo"] = time.time()
        vecinos(sname, m, t, propio=True)                 # v11: otras facciones que se expanden desde aqui
        s_ = DB["sistemas"][sname]
        log(f"EDDN {sname}: {s_['inf']:.1f}% {'(controla)' if s_['ctrl'] else ''} {' '.join(s_['activos'] + s_['pendientes'])}")

# ---------- EDDN ----------
def eddn_loop():
    import zmq
    ctx = zmq.Context()
    while True:
        sub = ctx.socket(zmq.SUB)
        sub.setsockopt(zmq.SUBSCRIBE, b"")
        sub.setsockopt(zmq.RCVTIMEO, 600000)             # 10 min sin nada: se reconecta
        sub.connect("tcp://eddn.edcd.io:9500")
        log("EDDN conectado")
        DB["eddn"]["ok"] = True
        try:
            while True:
                raw = sub.recv()
                DB["eddn"]["msgs"] += 1
                try:
                    process(zlib.decompress(raw))
                except Exception as e:                   # un mensaje raro no corta la escucha
                    with lock:
                        DB["eddn"]["malos"] = DB["eddn"].get("malos", 0) + 1
                    if DB["eddn"]["malos"] % 100 == 1:
                        log("EDDN mensaje:", e)
        except Exception as e:
            log("EDDN:", e)
        DB["eddn"]["ok"] = False
        try:
            sub.close(0)
        except Exception:
            pass
        time.sleep(30)

# ---------- EDSM (rellena huecos) ----------
def edsm_one(name):
    url = "https://www.edsm.net/api-system-v1/factions?" + urllib.parse.urlencode({"systemName": name})
    req = urllib.request.Request(url, headers={"User-Agent": "PanelEliteRPi-escucha/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        j = json.loads(r.read().decode() or "{}")
    fs = j.get("factions") or []
    if not fs:
        return
    t = max(f.get("lastUpdate") or 0 for f in fs)
    conv = lambda L: [{"State": x.get("state")} for x in L or []]
    facs = [{"Name": f.get("name"), "Influence": f.get("influence") or 0, "FactionState": f.get("state"),
             "Government": f.get("government"), "Allegiance": f.get("allegiance"), "isPlayer": f.get("isPlayer"), "Happiness": f.get("happiness"),
             "ActiveStates": conv(f.get("activeStates")), "PendingStates": conv(f.get("pendingStates")),
             "RecoveringStates": conv(f.get("recoveringStates"))} for f in fs]
    ex = None
    if not (DB["sistemas"].get(name) or {}).get("pos"):    # coordenadas y datos del sistema, una sola vez
        try:
            u2 = "https://www.edsm.net/api-v1/system?" + urllib.parse.urlencode(
                {"systemName": name, "showCoordinates": 1, "showInformation": 1})
            with urllib.request.urlopen(urllib.request.Request(u2, headers={"User-Agent": "PanelEliteRPi-escucha/1.0"}), timeout=20) as r:
                j2 = json.loads(r.read().decode() or "{}")
            c, inf_ = j2.get("coords") or {}, j2.get("information") or {}
            ex = {"pos": [c.get("x"), c.get("y"), c.get("z")] if c else None,
                  "sis": {"pob": inf_.get("population"), "eco": inf_.get("economy"), "eco2": inf_.get("secondEconomy"),
                          "seg": inf_.get("security"), "gov": inf_.get("government"), "alg": inf_.get("allegiance")} if inf_ else None}
        except Exception as e:
            log("EDSM sistema", name, e)
    if update(name, t, facs, (j.get("controllingFaction") or {}).get("name"), "EDSM", (), ex):
        log(f"EDSM {name}: actualizado")

def edsm_loop():
    time.sleep(20)
    while True:
        for name in list(DB["sistemas"]):
            v_ = DB["sistemas"][name]
            if time.time() - (v_.get("t") or 0) > 3 * 3600 or v_.get("todas") is None or not v_.get("pos"):
                try:
                    edsm_one(name)
                except Exception as e:
                    log("EDSM", name, e)
                time.sleep(3)                            # sin prisa: EDSM pide no saturar
        time.sleep(CFG["edsm_horas"] * 3600)

# ---------- servidor para el panel ----------
class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] not in ("/", "/faccion.json"):
            self.send_error(404); return
        with lock:
            body = json.dumps(DB, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass

# ---------- v9: posibles ataques (mismas reglas que la web y el radar) ----------
# Pico de visitas: hoy o ayer al menos 5 pilotos y el triple de la media de los 7 dias anteriores.
# Si ademas nuestra influencia baja 1 punto o mas desde ayer: POSIBLE ATAQUE.
# DB["ataques"] = {"act": {sistema: {...}}, "hist": [ataques terminados, el mas reciente primero]}
def _pico_vis(v):
    tr = v.get("trafico") or {}
    d = lambda n: tr.get(time.strftime("%Y-%m-%d", time.gmtime(time.time() - n * 86400)), 0)
    for k in (0, 1):
        m = sum(d(i) for i in range(k + 1, k + 8)) / 7
        if d(k) >= 5 and d(k) >= 3 * max(m, 1):
            return d(k), m, "ayer" if k else "hoy"
    return None

def revisa_ataques():
    c1 = lambda x: f"{x:.1f}".replace(".", ",")
    msgs, now = [], time.time()
    with lock:
        A = DB.setdefault("ataques", {"act": {}, "hist": []})
        act, hist = A.setdefault("act", {}), A.setdefault("hist", [])
        vistos = set()
        for n, v in DB["sistemas"].items():
            if v.get("fuera") or v.get("inf") is None:
                continue
            p = _pico_vis(v)
            baja = v["prev"] - v["inf"] if v.get("prev") is not None else 0
            if p and baja >= 1 and not es_op(n) and not [c for c in v.get("conflictos") or [] if c.get("estado") in ("active", "pending")]:   # v10: con conflicto manda el marcador; v12.7: ni en operacion propia
                vistos.add(n)
                a = act.get(n)
                if not a:                                # ataque nuevo
                    act[n] = {"ini": int(now), "v": p[0], "m": round(p[1], 1), "dia": p[2], "antes": v["prev"],
                              "min": v["inf"], "inf": v["inf"], "ctrl": bool(v.get("ctrl"))}
                    q_ = v.get("sube_cuando_baja") or {}
                    if q_.get("n") and now - (q_.get("t") or 0) < 2 * 86400:
                        act[n]["quien"] = q_["n"]
                    msgs.append(f"🚨 **POSIBLE ATAQUE** en **{n}**: {p[0]} pilotos {p[2]} (media {c1(p[1])}) "
                                f"y la influencia baja {c1(baja)} puntos ({c1(v['inf'])} %)"
                                + (f" · sube **{q_['n']}** (+{c1(q_['d'])})" if act[n].get("quien") else ""))
                else:
                    a["v"] = max(a["v"], p[0]); a["inf"] = v["inf"]; a["min"] = min(a["min"], v["inf"])
        for n in [n for n in act if n not in vistos]:    # ya no hay pico o ya no baja: termina
            a = act.pop(n); v = DB["sistemas"].get(n) or {}
            fin = v.get("inf", a["inf"])
            dif = fin - a["antes"]
            res = "recuperada" if dif >= -0.5 else "perdida"
            hist.insert(0, {"sys": n, "ini": a["ini"], "fin": int(now), "v": a["v"], "m": a["m"], "antes": a["antes"],
                            "min": a["min"], "inf": fin, "dif": round(dif, 1), "res": res, "ctrl": a.get("ctrl", False),
                            "quien": a.get("quien") or ""})
            msgs.append(f"{'✅' if res == 'recuperada' else '📉'} Fin del posible ataque en **{n}**: influencia {c1(a['antes'])} → {c1(fin)} % "
                        f"({'+' if dif >= 0 else ''}{c1(dif)}), {'recuperada' if res == 'recuperada' else 'no se ha recuperado'}")
        del hist[30:]                                     # los 30 ultimos
        if msgs:
            dirty[0] = True
    for m_ in msgs:
        log(m_.replace("**", "")); discord(m_)

# ---------- v10: conflictos dia a dia ----------
# EDDN solo da los dias GANADOS de cada faccion (WonDays). El dia del conflicto (1..7) lo cuenta el escucha:
# - si lo vio pendiente y luego activo: dia exacto (empieza en 1 y suma 1 en cada tick global)
# - si lo descubre ya activo: dia minimo = ganados + perdidos + 1 ("dia_exacto": false)
# El resultado de cada dia (G ganado, P perdido, = sin resultado, ? sin datos) se mira con el primer dato despues del tick.
# Gana quien llegue a 4 dias; si nadie llega en 7 dias, gana quien tenga mas (igual = empate).
DIAS_CONF = 7
FASE_TXT = {"pendiente": "PENDIENTE", "victoria": "VICTORIA SEGURA", "sin_remedio": "SISTEMA EN DERROTA (sin remedio)",
            "decisivo": "DÍA DECISIVO", "a_un_dia": "A UN DÍA DE GANAR", "defensa": "DEFENSA EN CURSO",
            "derrota": "SISTEMA EN DERROTA", "disputado": "DISPUTADO", "igualado": "DISPUTADO (igualado)"}
FASE_AVISA = ("decisivo", "derrota", "sin_remedio", "a_un_dia", "victoria")   # avisos a Discord al entrar en estas fases

def final_conf(g, p, dia):
    """Como acabaria el conflicto con g-p al terminar el dia 'dia': victoria, derrota, empate o sigue."""
    if g >= 4: return "victoria"
    if p >= 4: return "derrota"
    if dia >= DIAS_CONF: return "victoria" if g > p else "derrota" if p > g else "empate"
    return "sigue"

def fase_conf(g, p, dia):
    """Fase para los avisos (mismas reglas que el radar y la web). dia = el que se esta jugando (1..7)."""
    quedan = DIAS_CONF + 1 - dia                          # dias que quedan, contando el de hoy
    if p + quedan < g: return "victoria"
    if g + quedan < p: return "sin_remedio"
    if p == 3 or (dia >= DIAS_CONF and abs(g - p) <= 1): return "decisivo"
    if g == 3 and p <= 1: return "a_un_dia"
    if g > p: return "defensa"
    if g < p: return "derrota"
    return "disputado" if g == 0 and dia <= 3 else "igualado"

def juego_conf(g, p, dia):
    """Que se juega hoy: 'GANAR = victoria · PERDER = empate' (solo lo que cambia el final)."""
    r = lambda x: {"victoria": "victoria", "derrota": "derrota", "empate": "empate", "sigue": "sigue"}[x]
    a, b, c = final_conf(g + 1, p, dia), final_conf(g, p + 1, dia), final_conf(g, p, dia)
    return f"GANAR = {r(a)} · PERDER = {r(b)}" + (f" · SIN RESULTADO = {r(c)}" if dia >= DIAS_CONF else "")

def conf_track(sysname, old, new, t, src):
    """Se llama con el cerrojo cogido. Rellena dia/fase/resultados en new['conflictos'] y devuelve avisos."""
    msgs, seg = [], {k: dict(v) for k, v in ((old or {}).get("cseg") or {}).items()}
    hoy = []
    for c in new.get("conflictos") or []:
        r_ = c.get("contra") or "?"; hoy.append(r_)
        s_ = seg.setdefault(r_, {"tipo": c.get("tipo"), "ini": None, "pend": None, "exacto": False, "dia": 0,
                                 "res": [], "ref": [0, 0], "tick": None, "eval": None, "fase": None})
        g, p = c.get("ganados") or 0, c.get("perdidos") or 0
        if c.get("estado") in ("active", "pending") and s_.get("cerrado"):   # v12.13: otro conflicto nuevo contra el mismo rival
            s_ = seg[r_] = {"tipo": c.get("tipo"), "ini": None, "pend": None, "exacto": False, "dia": 0,
                            "res": [], "ref": [0, 0], "tick": None, "eval": None, "fase": None}
        if c.get("estado") not in ("active", "pending"):  # v12.13: estado "" = terminado (marcador final)
            m_ = conf_fin(sysname, old, new, c, s_, r_, g, p, t, src)
            if m_:
                msgs.append(m_)
            continue
        if src == "EDDN" and c.get("estado") == "pending":
            s_["pend"] = s_.get("pend") or int(t)
        elif src == "EDDN" and c.get("estado") == "active":
            if not s_.get("ini"):                         # empieza (o lo descubrimos ya empezado)
                s_["ini"], s_["exacto"] = int(t), bool(s_.get("pend"))
                s_["dia"] = 1 if s_["exacto"] else min(DIAS_CONF, g + p + 1)
                s_["ref"], s_["tick"], s_["res0"] = [g, p], DB.get("tick_global"), s_["dia"]
                if r_ not in (DB.get("rivales") or {}) or "conflicto" not in DB["rivales"][r_].get("motivo", ""):
                    vigila(r_, sysname, t, "conflicto")
            elif s_.get("eval") and t > s_["eval"]:       # primer dato despues del tick: resultado del dia anterior
                dg, dp = g - s_["ref"][0], p - s_["ref"][1]
                res = "G" if dg > 0 and dp <= 0 else "P" if dp > 0 and dg <= 0 else "=" if not dg and not dp else "?"
                s_["res"] = (s_.get("res") or []) + [res]; s_["ref"], s_["eval"] = [g, p], None
                tipo = {"war": "Guerra", "civilwar": "Guerra civil", "election": "Elecciones"}.get((c.get("tipo") or "").lower(), "Conflicto")
                lab = {"G": "✅ ganado", "P": "❌ perdido", "=": "➖ sin resultado", "?": "❔ no se sabe"}[res]
                msgs.append(f"{'✉️' if (c.get('tipo') or '') == 'election' else '⚔️'} **{sysname}**: {tipo} contra **{r_}** · "
                            f"día {s_['dia'] - 1}/{DIAS_CONF} {lab} · van {g}-{p}")
        if src == "EDDN" and c.get("estado") == "active":
            s_["inf"] = new.get("inf")                    # v12.19: influencia congelada durante el conflicto
        s_.update({"tipo": c.get("tipo"), "g": g, "p": p, "mio": c.get("en_juego") or "", "suyo": c.get("en_juego_rival") or ""})
        if c.get("estado") == "active" and s_.get("ini"):
            fase = fase_conf(g, p, s_["dia"])
            c.update({"dia": s_["dia"], "dia_exacto": s_["exacto"], "desde": s_["ini"], "fase": fase,
                      "juego": juego_conf(g, p, s_["dia"]), "res": s_.get("res") or [], "res_desde": s_.get("res0") or 1})
            if fase != s_.get("fase") and fase in FASE_AVISA:
                txt = c["juego"] if fase == "decisivo" else ""
                msgs.append(f"{'🚨' if fase in ('decisivo', 'derrota', 'sin_remedio') else '🟢'} **{sysname}**: **{FASE_TXT[fase]}** contra **{r_}** · "
                            f"día {s_['dia']}/{DIAS_CONF}{'' if s_['exacto'] else ' (aprox.)'} · {g}-{p}"
                            + (f" · {txt}" if txt else "") + (f" · en juego: {s_['mio']}" if s_["mio"] and fase != "victoria" else ""))
            s_["fase"] = fase
        elif c.get("estado") == "pending":
            c.update({"fase": "pendiente", "desde": s_.get("pend")})
            s_["fase"] = "pendiente"
    if src == "EDDN":
        for r_ in [r_ for r_ in seg if r_ not in hoy]:   # conflicto terminado (o pendiente que no llego a empezar)
            s_ = seg.pop(r_)
            if not s_.get("ini") or s_.get("cerrado"):    # v12.13: ya pasó al historial al verlo terminado
                continue
            g, p = s_.get("g") or 0, s_.get("p") or 0
            ant = s_["inf"] if s_.get("inf") is not None else (old or {}).get("inf")
            res, como, sal = res_salto(g, p, s_.get("dia"), ant, new.get("inf"))   # v12.19
            H = DB.setdefault("conflictos_hist", [])
            H.insert(0, {"sys": sysname, "contra": r_, "tipo": s_.get("tipo"), "ini": s_["ini"], "fin": int(t), "dias": s_.get("dia"),
                         "dia_exacto": s_.get("exacto"), "g": g, "p": p, "res": res, "res_dias": s_.get("res") or [],
                         "res_desde": s_.get("res0") or 1, "en_juego": s_.get("mio") or "", "en_juego_rival": s_.get("suyo") or "",
                         "ctrl": bool((old or {}).get("ctrl")), "inf_antes": ant, "inf_despues": new.get("inf"),
                         "como": como, "salto": sal})
            del H[50:]                                    # los 50 ultimos
    new["cseg"] = seg
    return msgs

def res_salto(g, p, dia, antes, despues):
    """v12.19: resultado de un conflicto cuyo final no se vio -> (res, como, salto).
    La influencia está congelada durante el conflicto y al acabar salta: victoria unos +4, empate unos +2, derrota unos -4.
    como: "visto" = marcador final · "salto" = deducido por el salto · "marcador" = solo el último marcador visto (puede haber cambiado)."""
    sal = round(despues - antes, 2) if antes is not None and despues is not None else None
    if max(g, p) >= 4:
        return "ganado" if g > p else "perdido", "visto", sal
    if sal is not None:                                   # fuera de 4,7 puede haber subidas de los dias siguientes: solo si el marcador lo apoya
        if sal >= 3 and (g > p or sal <= 4.7):
            return "ganado", "salto", sal
        if sal <= -3 and (p > g or sal >= -4.7):
            return "perdido", "salto", sal
        if 1.5 <= sal <= 2.5 and g == p:
            return "empate", "salto", sal
    res = "ganado" if g > p else "perdido" if p > g else "desconocido" if g == 3 or (dia or 0) >= DIAS_CONF else "empate"
    return res, "marcador", sal

# v12.19: empates cuyo final (0-0, estado "") sí llegó, pero antes de la v12.13 y no se apuntó. (sistema, dia del fin) -> resultado
CONF_CORRIGE = {("LHS 5116", "2026-12-11"): "empate", ("Haraka", "2026-12-10"): "empate"}

def conf_repasa():
    """v12.19: al arrancar, pone 'como' y 'salto' (y el resultado) a los conflictos del historial que no lo tienen."""
    for h in DB.get("conflictos_hist") or []:
        if h.get("como"):
            continue
        fijo = CONF_CORRIGE.get((h.get("sys"), time.strftime("%Y-%m-%d", time.gmtime(h.get("fin") or 0))))
        if h.get("fin_visto"):
            h["como"] = "visto"
        elif fijo:
            h.update({"res": fijo, "como": "visto"})
        else:
            h["res"], h["como"], h["salto"] = res_salto(h.get("g") or 0, h.get("p") or 0, h.get("dias"), h.get("inf_antes"), h.get("inf_despues"))
        dirty[0] = True

def res_fin(g, p):
    """v12.13: resultado de un conflicto terminado con su marcador final (4 dias gana; si nadie llega, el que tenga mas)."""
    return "victoria" if g >= 4 or (p < 4 and g > p) else "derrota" if p >= 4 or p > g else "empate"

def conf_fin(sysname, old, new, c, s_, r_, g, p, t, src):
    """v12.13: EDDN da el conflicto con estado "" (terminado). Lo marca, lo pasa al historial una vez y devuelve el aviso."""
    fase = res_fin(g, p)
    if s_.get("cerrado"):                                 # ya visto: se repite lo guardado (EDSM o datos repetidos)
        fin = s_.get("fin") or int(t)
    else:
        fin = int(t)
    dias = s_.get("dia") or min(DIAS_CONF, max(1, g + p))
    c.update({"terminado": True, "fase": fase, "fin": fin, "dia": dias, "dia_exacto": bool(s_.get("exacto")),
              "desde": s_.get("ini") or s_.get("pend"), "juego": "", "res": s_.get("res") or [], "res_desde": s_.get("res0") or 1})
    if s_.get("cerrado") or src != "EDDN":
        return None
    H = DB.setdefault("conflictos_hist", [])
    if any(h.get("sys") == sysname and h.get("contra") == r_ and h.get("fin_visto") and fin - (h.get("fin") or 0) < 8 * 86400 for h in H):
        s_.update({"cerrado": True, "fin": fin, "fase": fase})   # ya estaba en el historial (p. ej. tras reiniciar)
        return None
    seguido = bool(s_.get("ini"))
    H.insert(0, {"sys": sysname, "contra": r_, "tipo": c.get("tipo"), "ini": s_.get("ini") or fin - dias * 86400, "fin": fin,
                 "dias": dias, "dia_exacto": bool(s_.get("exacto")), "g": g, "p": p,
                 "res": {"victoria": "ganado", "derrota": "perdido"}.get(fase, "empate"), "res_dias": s_.get("res") or [],
                 "res_desde": s_.get("res0") or 1, "en_juego": c.get("en_juego") or s_.get("mio") or "",
                 "en_juego_rival": c.get("en_juego_rival") or s_.get("suyo") or "", "ctrl": bool((old or {}).get("ctrl")),
                 "inf_antes": (old or {}).get("inf"), "inf_despues": new.get("inf"),
                 "fase": fase, "fin_visto": True, "seguido": seguido, "como": "visto"})
    del H[50:]
    s_.update({"cerrado": True, "fin": fin, "fase": fase, "tipo": c.get("tipo"), "g": g, "p": p})
    tipo = {"war": "la guerra", "civilwar": "la guerra civil", "election": "las elecciones"}.get((c.get("tipo") or "").lower(), "el conflicto")
    lab = {"victoria": "VICTORIA", "derrota": "DERROTA", "empate": "EMPATE"}[fase]
    ej = (f" · ganamos: {c.get('en_juego_rival')}" if fase == "victoria" and c.get("en_juego_rival")
          else f" · perdemos: {c.get('en_juego')}" if fase == "derrota" and c.get("en_juego") else "")
    return f"🏁 **{sysname}**: terminó {tipo} contra **{r_}** · {g}-{p} · **{lab}**{ej}"

def conf_tick(tg):
    """Tick global nuevo: los conflictos activos pasan al dia siguiente."""
    with lock:
        for n, v in DB["sistemas"].items():
            seg = v.get("cseg") or {}
            for r_, s_ in seg.items():
                if not s_.get("ini") or s_.get("tick") == tg or s_.get("cerrado"):   # v12.13: los terminados no pasan de dia
                    continue
                if tg <= s_["ini"] - 6 * 3600 or (s_.get("tick") and tg < s_["tick"]):
                    continue                              # tick viejo
                if tg < s_["ini"]:                        # es el tick que lo empezo (llego tarde a tick.edcd.io)
                    s_["tick"] = tg; continue
                if s_.get("eval"):                        # un dia entero sin datos
                    s_["res"] = (s_.get("res") or []) + ["?"]
                s_["eval"], s_["tick"] = tg, tg
                s_["dia"] = min(DIAS_CONF, (s_.get("dia") or 1) + 1)
                for c in v.get("conflictos") or []:      # el panel ve el dia nuevo enseguida
                    if c.get("contra") == r_ and c.get("estado") == "active":
                        g, p = c.get("ganados") or 0, c.get("perdidos") or 0
                        c.update({"dia": s_["dia"], "fase": fase_conf(g, p, s_["dia"]), "juego": juego_conf(g, p, s_["dia"])})
                dirty[0] = True

# ---------- v10: quien sube cuando bajamos y vigilancia de rivales ----------
# Cuando nuestra influencia baja 1 punto o mas, se apunta la faccion que mas sube en ese sistema (sube_cuando_baja)
# y se anade a DB["rivales"]. Si un rival vigilado sube 2 puntos o mas en OTRO de nuestros sistemas, aviso a Discord.
_vig_avisado = {}                # (rival, sistema) -> hora del ultimo aviso

def vigila(n, sysname, t, motivo):
    R = DB.setdefault("rivales", {})
    r_ = R.setdefault(n, {"veces": 0, "sis": [], "motivo": "", "ini": int(t)})
    r_["veces"] += 1; r_["ult"] = int(t)
    if sysname not in r_["sis"]:
        r_["sis"] = (r_["sis"] + [sysname])[-10:]
    if motivo not in r_["motivo"]:
        r_["motivo"] = (r_["motivo"] + ", " + motivo).strip(", ")

def quien_sube(sysname, old, new, o_inf, t, src):
    """Se llama con el cerrojo cogido. Devuelve avisos."""
    msgs = []
    if src != "EDDN" or not o_inf or not old or old.get("inf") is None:
        return msgs
    dif = {x["n"]: x["inf"] - o_inf[x["n"]] for x in new.get("todas") or [] if x["n"] != FAC and x["n"] in o_inf}
    if old["inf"] - new["inf"] >= 1 and dif:
        n, d = max(dif.items(), key=lambda kv: kv[1])
        if d >= 0.5:
            new["sube_cuando_baja"] = {"n": n, "d": round(d, 2), "baja": round(old["inf"] - new["inf"], 2), "t": int(t)}
            vigila(n, sysname, t, "sube cuando bajamos")
    R = DB.get("rivales") or {}
    for n, d in dif.items():
        r_ = R.get(n)
        if not r_ or d < 2 or sysname in r_.get("sis", []) or time.time() - _vig_avisado.get((n, sysname), 0) < 86400:
            continue
        _vig_avisado[(n, sysname)] = time.time()
        inf_r = next((x["inf"] for x in new["todas"] if x["n"] == n), 0)
        msgs.append(f"🕵️ **{n}** (vigilada: {r_.get('motivo')} en {', '.join(r_.get('sis', [])[:3])}) sube {d:+.1f} en **{sysname}** "
                    f"({inf_r:.1f} %, nosotros {new['inf']:.1f} %)".replace(".", ","))
    return msgs

# ---------- v11.4: relleno automatico con el archivo de EDDN ----------
# Cada semana (relleno_dia, jueves) a la relleno_hora:relleno_min (7:10 UTC, v12.3), o cuando se crea el archivo relleno_ya, lanza relleno_eddn.py
# (en la misma carpeta) con prioridad baja para los ultimos relleno_atras (8) dias, y mezcla el resultado en memoria sin parar:
# visitas y mapa de horas, el numero mas alto de cada dia; historico de influencia, los cambios anteriores al primero.
def mezcla_relleno(R):
    """Se llama con el cerrojo cogido. Devuelve (dias de visitas mejorados, dias del mapa de horas, puntos de influencia)."""
    nt = nh = ni = 0
    for n, s in DB["sistemas"].items():
        r = (R.get("sistemas") or {}).get(n)
        if not r or s.get("fuera"):
            continue
        tr = dict(s.get("trafico") or {})
        for d, ids in (r.get("trafico") or {}).items():
            if d in TRAF.get(n, {}):                       # dias con ids guardados: se juntan, y cuentan los de los dos
                TRAF[n][d] |= set(ids)
                cnt = len(TRAF[n][d])
            else:
                cnt = len(ids)
            if cnt > tr.get(d, 0):
                tr[d] = cnt; nt += 1
        lim_ = _dia(time.time() - 60 * 86400)
        s["trafico"] = dict(sorted((k, v) for k, v in tr.items() if k > lim_))
        hd = {k: list(v) for k, v in (s.get("hdia") or {}).items()}
        for d, h in (r.get("hdia") or {}).items():
            o = hd.get(d) or [0] * 24
            nuevo = [max(x, y) for x, y in zip(o, h)]
            if nuevo != o:
                hd[d] = nuevo; nh += 1
        lim_ = _dia(time.time() - 28 * 86400)
        s["hdia"] = dict(sorted((k, v) for k, v in hd.items() if k > lim_))
        h = [list(x) for x in s.get("hinf") or []]
        pts = r.get("inf") or []
        if pts:                                            # se juntan por orden de hora (tambien en los huecos)
            fin = h[-1][0] if h else 10 ** 12
            todo = sorted(h + [[int(t), v] for t, v in pts if t < fin])
            limpio = []
            for p in todo:
                if not limpio or abs(p[1] - limpio[-1][1]) >= 0.01:
                    limpio.append(p)
            if h and limpio[-1] != h[-1]:
                limpio.append(list(h[-1]))
            limpio = limpio[-60:]
            ni += len([p for p in limpio if p not in h])
            s["hinf"] = limpio
    dirty[0] = True
    return nt, nh, ni

RELLENO_YA = os.path.join(HERE, "relleno_ya")         # v11.5: si existe este archivo, se rellena enseguida (y se borra)

def relleno(dias, motivo):
    import subprocess
    script = os.path.join(HERE, "relleno_eddn.py")
    if not os.path.exists(script):
        log("Relleno: falta relleno_eddn.py en", HERE); return
    salida = os.path.join(HERE, "relleno_auto.json")
    log(f"Relleno ({motivo}): descargando los últimos {dias} días del archivo de EDDN")
    t0 = time.time()
    try:
        cmd = ["nice", "-n", "19", "python3", script, "descargar", "--dias", str(dias), "--rehacer",
               "--salida", salida, "--lista", DATA_FILE]
        if CFG.get("relleno_atraques", True):               # v12.4: tambien los Docked (mas descarga, ~el doble de tiempo)
            cmd.append("--atraques")
        if CFG.get("relleno_senales", True):                # v12.5: zonas de conflicto y portanaves
            cmd.append("--senales")
        if os.path.exists(salida):                       # v12.18: nunca se aprovecha el resultado de otro dia
            os.remove(salida)
        p_ = subprocess.run(cmd, cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=6 * 3600)
        if p_.returncode != 0:
            ult = p_.stdout.decode("utf-8", "replace").strip().split("\n")[-1]
            raise RuntimeError(ult[-150:] or f"relleno_eddn.py acabó con código {p_.returncode}")
        with open(salida, encoding="utf-8") as f:
            R = json.load(f)
    except Exception as e:
        log("Relleno:", e)
        with lock:
            DB["relleno"] = dict(DB.get("relleno") or {}, error=str(e)[:200], t_error=int(time.time()))
        discord(f"⚠️ Relleno con el archivo de EDDN: ha fallado ({str(e)[:150]})")
        return
    nr = nz = npn = 0
    with lock:
        nt, nh, ni = mezcla_relleno(R)
        try:                                             # v12.5: rivales, zonas y portanaves -> historial.json
            import importlib.util
            sp_ = importlib.util.spec_from_file_location("relleno_eddn", script)
            re_ = importlib.util.module_from_spec(sp_); sp_.loader.exec_module(re_)
            vivos = {n for n, v in DB["sistemas"].items() if not v.get("fuera")}
            nr, nz, npn = re_.mezcla_historial(HIST, R, vivos)
            hist_dirty[0] = True
        except Exception as e:
            log("Relleno, historial:", e)
        DB["relleno"] = {"t": int(time.time()), "motivo": motivo, "dias": len(R.get("hechos") or []), "visitas": nt,
                         "horas": nh, "influencia": ni, "min": round((time.time() - t0) / 60),
                         "rivales": nr, "zonas": nz, "portanaves": npn}
    traf_save(); hist_save()
    txt = (f"🔄 Relleno con el archivo de EDDN ({motivo}): {len(R.get('hechos') or [])} días en {round((time.time() - t0) / 60)} min · "
           f"{nt} días de visitas mejorados · {nh} días del mapa de horas · {ni} puntos de influencia · "
           f"{nr} puntos de rivales · {nz} días con zonas de conflicto · {npn} portanaves")
    if R.get("fallos"):
        txt += f" · {len(R['fallos'])} día(s) sin descargar"
    log(txt)
    if motivo != "diario" or ni:                         # v12.5: el diario solo avisa si tapa un hueco del escucha
        discord(txt)

def relleno_loop():
    hecho = None                                         # dia en que ya se hizo el relleno programado
    hecho_d = None                                       # v12.5: dia en que ya se hizo el diario
    while True:
        time.sleep(30)
        if os.path.exists(RELLENO_YA):                   # a mano:  touch relleno_ya   (o con un numero de dias dentro)
            try:
                txt = open(RELLENO_YA).read().strip()
                os.remove(RELLENO_YA)
            except OSError:
                txt = ""
            dias = int(txt) if txt.isdigit() and 0 < int(txt) <= 60 else CFG.get("relleno_atras", 8)
            relleno(dias, "a mano")
            continue
        lt = time.gmtime() if CFG.get("relleno_utc", True) else time.localtime()   # v12.3: hora UTC (la del mantenimiento)
        if CFG.get("relleno_dia", 3) == lt.tm_wday and lt.tm_hour == CFG.get("relleno_hora", 7) and lt.tm_min >= CFG.get("relleno_min", 10) and hecho != lt.tm_yday:
            hecho = lt.tm_yday
            relleno(CFG.get("relleno_atras", 8), "semanal")
            continue
        ll = time.localtime()                            # v12.5: diario de madrugada, hora de la Orange Pi (Espana)
        if (CFG.get("diario_hora", 6) >= 0 and ll.tm_hour == CFG.get("diario_hora", 6) and ll.tm_min >= CFG.get("diario_min", 30)
                and hecho_d != ll.tm_yday and ll.tm_wday != CFG.get("relleno_dia", 3)):
            hecho_d = ll.tm_yday
            relleno(CFG.get("diario_atras", 2), "diario")

# ---------- v11.7: hemeroteca de las noticias fijas ----------
# El almirante escribe la noticia fija a mano en noticia_fija.txt (repo cdsn-datos). Cada 15 min se mira:
# si cambia o se quita, la anterior pasa a DB["hemeroteca"] con sus fechas (las 100 ultimas, la mas nueva primero).
def lee_fija(txt):
    """[[titular, texto], ...]: sin las lineas con #, y --- separa noticias (igual que la web)."""
    out = []
    for b in _re.split(r"(?m)^---\s*$", txt or ""):
        b = "\n".join(l for l in b.split("\n") if not l.strip().startswith("#")).strip()
        if b:
            tit, _, resto = b.partition("\n")
            out.append([tit.strip(), resto.strip()])
    return out

# ---------- v12.7: operaciones propias (operaciones.txt de cdsn-datos; mismo formato que la web y alertas.py) ----------
OPS = {}                                         # {sistema_en_minusculas: {"sys","txt","hasta"}} solo las vigentes

def lee_ops(txt, ajustes=None):
    out, ahora = {}, time.time()
    if (ajustes or {}).get("operaciones") is False:      # interruptor general del Almirantazgo
        return out
    for l in (txt or "").splitlines():
        if "=" not in l or l.lstrip().startswith("#") or l.lstrip().lower().startswith("[off]"):
            continue
        a, b = [x.strip() for x in l.split("=", 1)]
        if not a or not b:
            continue
        hasta = ahora + 7 * 86400                         # sin fecha: 7 dias (la web cuenta desde el cambio del archivo)
        m = _re.search(r"[·\-,;]?\s*hasta\s+(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?\s*$", b, _re.I)
        if m:
            d, me, y = int(m.group(1)), int(m.group(2)), m.group(3)
            y = int(y) if y else time.gmtime().tm_year
            y = y + 2000 if y < 100 else y
            try:
                f = calendar.timegm((y, me, d, 22, 59, 0)) # 23:59 hora de España (invierno)
                if not m.group(3) and f < ahora - 180 * 86400:
                    f = calendar.timegm((y + 1, me, d, 22, 59, 0))
                hasta = f
            except (ValueError, OverflowError):
                pass
            b = b[:m.start()].strip(" ·-,;")
        if hasta < ahora:
            continue
        out[a.lower()] = {"sys": a, "txt": b, "hasta": int(hasta)}
    return out

def es_op(sysname):
    o = OPS.get((sysname or "").lower())
    return o if o and o["hasta"] > time.time() else None

def ops_loop():
    base = f"https://raw.githubusercontent.com/{CFG['github']}/main/"
    time.sleep(60)
    while True:
        try:
            q = "?" + str(int(time.time()))
            hd = {"User-Agent": "PanelEliteRPi-escucha/1.0"}
            try:
                with urllib.request.urlopen(urllib.request.Request(base + "ajustes.json" + q, headers=hd), timeout=20) as r:
                    aj = json.loads(r.read().decode("utf-8"))
            except Exception:
                aj = {}
            with urllib.request.urlopen(urllib.request.Request(base + "operaciones.txt" + q, headers=hd), timeout=20) as r:
                N = lee_ops(r.read().decode("utf-8"), aj)
            if set(N) != set(OPS):
                log("Operaciones propias:", ", ".join(x["sys"] for x in N.values()) or "ninguna")
            OPS.clear(); OPS.update(N)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                OPS.clear()
            else:
                log("Operaciones:", e)
        except Exception as e:
            log("Operaciones:", e)
        time.sleep(600)

def fija_loop():
    url = f"https://raw.githubusercontent.com/{CFG['github']}/main/noticia_fija.txt"
    time.sleep(90)
    while True:
        try:
            req = urllib.request.Request(url + "?" + str(int(time.time())), headers={"User-Agent": "PanelEliteRPi-escucha/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                N = lee_fija(r.read().decode("utf-8"))
            msgs = []
            with lock:
                F = DB.get("fija") or {"n": [], "desde": 0}
                if N != F.get("n"):
                    H = DB.setdefault("hemeroteca", [])
                    for tit, txt in F.get("n") or []:                    # las que se quitan o cambian, a la hemeroteca
                        if [tit, txt] not in N:
                            H.insert(0, {"tit": tit, "txt": txt, "desde": F.get("desde") or int(time.time()), "hasta": int(time.time())})
                    del H[100:]
                    nuevas = [x for x in N if x not in (F.get("n") or [])]
                    DB["fija"] = {"n": N, "desde": int(time.time()) if nuevas or not F.get("desde") else F["desde"]}
                    dirty[0] = True
                    msgs = [f"📌 Nueva noticia fija en La Crónica de Sion: **{t}**" for t, _ in nuevas]
            for m_ in msgs:
                log(m_.replace("**", "")); discord(m_)
        except urllib.error.HTTPError as e:
            if e.code != 404:
                log("Noticia fija:", e)
        except Exception as e:
            log("Noticia fija:", e)
        time.sleep(900)

# ---------- v12.12: sistemas por visitar ----------
# Prioridad (la misma que la web): bastiones de imprescindibles.txt por nivel (1, 2...) y despues los sistemas
# cuyo arquitecto (arquitectos.txt) es miembro de CDSN (miembros.txt de cdsn-web). Solo leer: nunca se tocan esos archivos.
PRIO = {"imp": {}, "cmdr": {}, "hist": set(), "t": 0}   # hist: "heredado *" = nuestros antes de los arquitectos (poca importancia, al final)

def _raw(repo, nom):
    req = urllib.request.Request(f"https://raw.githubusercontent.com/{repo}/main/{nom}", headers={"User-Agent": "PanelEliteRPi-escucha/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")

def prio_carga():
    imp, nv = {}, 1
    for l in _raw(CFG["github"], "imprescindibles.txt").split("\n"):
        x = l.strip()
        if not x or x.startswith("#"):
            continue
        m = _re.match(r"^\[\s*nivel\s*(\d+)\s*\]$", x, _re.I)
        if m:
            nv = int(m.group(1)); continue
        imp[x.lower()] = nv
    miem = {l.strip().lower(): l.strip() for l in _raw(CFG["web_github"], "miembros.txt").split("\n") if l.strip() and not l.strip().startswith("#")}
    cmdr, hist = {}, set()
    for l in _raw(CFG["github"], "arquitectos.txt").split("\n"):
        if l.strip().startswith("#") or "=" not in l:
            continue
        n, a = l.split("=", 1)
        a = a.strip()
        if _re.match(r"^heredad\w*\s*\*", a, _re.I):
            hist.add(n.strip().lower())
        if a.lower().strip() in miem:
            cmdr[n.strip().lower()] = miem[a.lower().strip()]
    if imp or cmdr:
        PRIO.update(imp=imp, cmdr=cmdr, hist=hist, t=time.time())
    return len(imp), len(cmdr), len(hist)

def por_visitar():
    """Lista [sistema, nivel de bastion (0 si no es), horas sin datos (None = nunca), CMDR arquitecto de CDSN o "", historico 1/0]."""
    ahora, lim = time.time(), CFG["visitar_h"] * 3600
    out = []
    for n, v in DB["sistemas"].items():
        if v.get("fuera"):
            continue
        s_ = v.get("sys") or n
        nv, c = PRIO["imp"].get(s_.lower(), 0), PRIO["cmdr"].get(s_.lower(), "")
        h = 1 if s_.lower() in PRIO["hist"] else 0
        if not nv and not c and not h:
            continue
        t = v.get("t") or 0
        if t and ahora - t < lim:
            continue
        out.append([s_, nv, int((ahora - t) / 3600) if t else None, c, h])
    out.sort(key=lambda x: (x[1] or (100 if x[3] else 200), -(x[2] if x[2] is not None else 10 ** 6)))
    return out

def visita_loop():
    time.sleep(30)
    while True:
        try:
            a, b, c = prio_carga()
            with lock:
                DB["por_visitar"] = por_visitar()        # v12.19: sin esperar a los 5 min del guardado
            log(f"Por visitar: {a} bastiones, {b} sistemas de arquitectos de CDSN y {c} históricos")
        except Exception as e:
            log("Por visitar:", e)
            time.sleep(600)
            continue
        time.sleep(6 * 3600)

# ---------- v11.9: arquitectos.txt ----------
# El arquitecto no llega por EDDN: el almirante lo escribe a mano en arquitectos.txt (repo cdsn-datos), "Sistema = CMDR".
# Cada 6 h se añaden AL FINAL los sistemas de CDSN que aun no estan, como "heredado", bajo una linea "# Nuevos dd/mm/aaaa".
# Nunca se toca ni se borra una linea que ya este (heredado o con nombre de CMDR).
def arq_nombres(txt):
    out = set()
    for l in (txt or "").split("\n"):
        if l.strip().startswith("#") or "=" not in l:
            continue
        n = l.split("=", 1)[0].strip().lower()
        if n:
            out.add(n)
    return out

# ---------- v12.9: copia de seguridad diaria (04:10 hora de la Orange Pi) en cdsn-datos/respaldo/ ----------
# Solo los ajustes; las claves (github_token.txt, discord_webhook.txt) NUNCA se suben: si se pierden se crean otras.
RESPALDO = ["config.json", "sistemas.txt"]
NUNCA = ("github_token.txt", "discord_webhook.txt")

def respaldo_loop():
    tf = os.path.join(HERE, "github_token.txt")
    hecho = None
    time.sleep(90)
    while True:
        lt = time.localtime()
        if hecho != lt.tm_yday and (lt.tm_hour, lt.tm_min) >= (CFG.get("respaldo_hora", 4), CFG.get("respaldo_min", 10)):
            hecho = lt.tm_yday
            try:
                token = open(tf).read().strip()
            except OSError:
                token = ""
            subidos = []
            for nom in RESPALDO:
                if nom in NUNCA or not token:
                    continue
                f = os.path.join(HERE, nom)
                try:
                    body = open(f, encoding="utf-8").read()
                except OSError:
                    continue
                if any(k in body for k in ("ghp_", "github_pat_", "discord.com/api/webhooks")):   # por si alguien pega una clave dentro
                    log("Respaldo:", nom, "parece tener una clave dentro: no se sube")
                    continue
                api = f"https://api.github.com/repos/{CFG['github']}/contents/respaldo/escucha_{nom}"
                hdr = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                       "User-Agent": "PanelEliteRPi-escucha/1.0", "X-GitHub-Api-Version": "2022-11-28"}
                try:
                    sha, ant = None, None
                    try:
                        with urllib.request.urlopen(urllib.request.Request(api, headers=hdr), timeout=20) as r:
                            j = json.loads(r.read().decode())
                        sha, ant = j.get("sha"), base64.b64decode(j.get("content") or "").decode("utf-8")
                    except urllib.error.HTTPError as e:
                        if e.code != 404:
                            raise
                    if ant == body:                      # sin cambios: no se sube nada
                        continue
                    put = {"message": f"Respaldo del escucha: {nom} " + time.strftime("%d/%m/%Y"),
                           "content": base64.b64encode(body.encode("utf-8")).decode()}
                    if sha:
                        put["sha"] = sha
                    urllib.request.urlopen(urllib.request.Request(api, data=json.dumps(put).encode(), headers=hdr, method="PUT"), timeout=30).read()
                    subidos.append(nom)
                except Exception as e:
                    log("Respaldo:", nom, e)
            log("Respaldo:", ", ".join(subidos) + " subido(s)" if subidos else "sin cambios")
        time.sleep(300)

def arq_loop():
    tf = os.path.join(HERE, "github_token.txt")
    api = f"https://api.github.com/repos/{CFG['github']}/contents/arquitectos.txt"
    time.sleep(120)
    while True:
        try:
            token = open(tf).read().strip()
        except OSError:
            token = ""
        try:
            with lock:
                S = sorted({v.get("sys") or n for n, v in DB["sistemas"].items() if not v.get("fuera")}, key=str.lower)
            if token and len(S) > 10:                    # con pocos sistemas (arranque sin datos) no se toca nada
                hdr = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                       "User-Agent": "PanelEliteRPi-escucha/1.0", "X-GitHub-Api-Version": "2022-11-28"}
                sha, txt = None, ""
                try:
                    with urllib.request.urlopen(urllib.request.Request(api, headers=hdr), timeout=20) as r:
                        j = json.loads(r.read().decode())
                    sha, txt = j.get("sha"), base64.b64decode(j.get("content") or "").decode("utf-8")
                except urllib.error.HTTPError as e:
                    if e.code != 404:
                        raise
                ya = arq_nombres(txt)
                nuevos = [n for n in S if n.lower() not in ya]
                if nuevos:
                    hoy = time.strftime("%d/%m/%Y")
                    if not sha:
                        txt = ("# Arquitectos de los sistemas de CDSN (lo edita el almirante a mano)\n"
                               "# Una linea por sistema:  Sistema = CMDR   (o  Sistema = heredado  si es anterior a la colonizacion)\n"
                               "# El escucha añade al final los sistemas nuevos como heredado; nunca cambia ni borra lo que ya esta.\n"
                               f"\n# Sistemas de CDSN a {hoy}\n")
                    else:
                        txt = txt.rstrip("\n") + f"\n\n# Nuevos {hoy}\n"
                    txt += "".join(f"{n} = heredado\n" for n in nuevos)
                    put = {"message": f"Arquitectos: {len(nuevos)} sistema(s) nuevo(s) {hoy}",
                           "content": base64.b64encode(txt.encode("utf-8")).decode()}
                    if sha:
                        put["sha"] = sha                 # si el almirante lo acaba de editar, falla (409) y se reintenta luego
                    req = urllib.request.Request(api, data=json.dumps(put).encode(), headers=hdr, method="PUT")
                    urllib.request.urlopen(req, timeout=30).read()
                    log(f"Arquitectos: añadidos {len(nuevos)} sistemas nuevos")
        except Exception as e:
            log("Arquitectos:", e)
            time.sleep(600)
            continue
        time.sleep(6 * 3600)

# ---------- v12: sistemas de CDSN que EDDN aun no ha visto ----------
# El almirante exporta de Inara la presencia de la faccion (CSV) y lo sube a cdsn-datos como sistemas_inara.csv.
# Cada 12 h se lee y, para cada sistema que el escucha aun no conoce, se pide a EDSM (como el resto).
# Si EDSM no tiene a la faccion en ese sistema, no se añade (EDDN/EDSM mandan; el CSV solo dice donde mirar).
def inara_loop():
    import csv, io
    url = f"https://raw.githubusercontent.com/{CFG['github']}/main/sistemas_inara.csv"
    time.sleep(150)
    while True:
        try:
            req = urllib.request.Request(url + "?" + str(int(time.time())), headers={"User-Agent": "PanelEliteRPi-escucha/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                txt = r.read().decode("utf-8-sig")
            L = [row[0].strip() for row in csv.reader(io.StringIO(txt)) if row and row[0].strip()]
            if L and L[0].lower().startswith("sistema"):
                L = L[1:]
            with lock:
                ya = {n.lower() for n in DB["sistemas"]}
            nuevos = [n for n in L if n.lower() not in ya]
            if nuevos:
                log(f"Inara: {len(L)} sistemas en el CSV, {len(nuevos)} sin ver por EDDN; se piden a EDSM")
            ok = 0
            for n in nuevos:
                try:
                    edsm_one(n)
                    if n in DB["sistemas"]:
                        ok += 1
                except Exception as e:
                    log("EDSM", n, e)
                time.sleep(3)                            # sin prisa: EDSM pide no saturar
            if nuevos:
                log(f"Inara: añadidos {ok} de {len(nuevos)} sistemas nuevos")
        except urllib.error.HTTPError as e:
            if e.code != 404:
                log("Inara CSV:", e)
        except Exception as e:
            log("Inara CSV:", e)
        time.sleep(12 * 3600)

def saver_loop():
    n_ = 0
    while True:
        time.sleep(10)
        n_ += 1
        if n_ % 30 == 0:                                 # cada 5 min
            traf_save()
            if hist_dirty[0]:
                hist_save()                              # v12.5
            try:
                revisa_ataques()
            except Exception as e:                       # nunca debe tumbar el guardado
                log("ataques:", e)
            with lock:
                z_ = DB.get("zona") or {}
                for k in [k for k, v in z_.items() if time.time() - (v.get("t") or 0) > 7 * 86400]:
                    z_.pop(k, None)
                tz_ = DB.get("thargoides") or {}                 # thargoides de alrededor sin noticias en 7 dias
                for k in [k for k, v in tz_.items() if time.time() - (v.get("t") or 0) > 7 * 86400]:
                    tz_.pop(k, None)
                rv_ = DB.get("rivales") or {}                    # v10: rivales sin noticias en 60 dias
                for k in [k for k, v in rv_.items() if time.time() - (v.get("ult") or 0) > 60 * 86400]:
                    rv_.pop(k, None)
                if DB.get("raxxla"):                             # v12.14: la semana va bajando aunque no llegue nada
                    rax_sem(DB["raxxla"])
                va_ = DB.get("vec_av") or {}                     # v11.8: expansiones publicadas sin noticias en 10 dias
                for k in [k for k, v in va_.items() if time.time() - (v.get("ult") or 0) > 10 * 86400]:
                    va_.pop(k, None)
                vz_ = DB.get("vecinos") or {}                    # v11: expansiones/retiradas sin noticias; v12.7: 7 dias (antes 10)
                for k in [k for k, v in vz_.items() if time.time() - (v.get("t") or 0) > 7 * 86400]:
                    vz_.pop(k, None)
                for k, v in list(vz_.items()):                   # v12.7: fuera las expansiones que no alcanzan ningun sistema nuestro
                    if not v.get("propio"):
                        v["exp"] = [e_ for e_ in v.get("exp") or [] if e_.get("obj")]
                    if not v.get("exp") and not v.get("ret"):
                        vz_.pop(k, None)
                tick_unico()                                     # v12.7
                if PRIO["t"]:
                    DB["por_visitar"] = por_visitar()            # v12.12
                ez_ = DB.get("expansion") or {}                  # v8: candidatos sin noticias en 14 dias
                for k in [k for k, v in ez_.items() if time.time() - (v.get("t") or 0) > 14 * 86400]:
                    ez_.pop(k, None)
        try:
            pasa_noticias()                              # v11.6
        except Exception as e:
            log("noticias:", e)
        if dirty[0]:
            try:
                save()
            except OSError as e:
                log("guardar:", e)

def vigilado(fn):
    """v12.17: si un hilo falla, se apunta el error y se relanza al minuto (antes moria en silencio)."""
    while True:
        try:
            fn()
            return
        except Exception:
            log(f"Fallo en {fn.__name__}, se relanza en 60 s:\n{traceback.format_exc()}")
            time.sleep(60)

if __name__ == "__main__":
    if CFG_ERROR:
        log("config.json con errores, se usan los valores de serie:", CFG_ERROR)
    load()
    log(f"Escucha EDDN {VERSION} · escuchando a '{FAC}' · {len(DB['sistemas'])} sistemas conocidos · puerto {CFG['puerto']}")
    for fn in (eddn_loop, edsm_loop, saver_loop, gh_loop, discord_loop, resumen_loop, tick_global_loop, relleno_loop, fija_loop, arq_loop, inara_loop, ops_loop, respaldo_loop, visita_loop, servidor_loop):
        threading.Thread(target=vigilado, args=(fn,), daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", CFG["puerto"]), H).serve_forever()
