"""Chat de Tu Farmacia Actual con Gemini que consulta la web tufarmaciaactual.com.

Rutas:
  POST /api/chat   {"mensajes": [{"rol": "usuario"|"asistente", "texto": "...", "imagen": "data:image/jpeg;base64,..."}]}
                   (imagen opcional, solo en mensajes del usuario; máx. 4 MB)
                   -> {"respuesta": "...", "productos": [...hasta 6...], "mas": {"total": N, "url": "..."} | null}
  GET  /widget.js  el botón flotante + ventana de chat para pegar en la web
  GET  /           página de prueba con el widget
  GET  /salud      chequeo para Railway
"""
import base64
import logging
import os
import re
import time
from urllib.parse import quote
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor

from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from google import genai
from google.genai import types

import tienda
from prompt import INSTRUCCIONES

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("chat")

MODELO_PREFERIDO = os.environ.get("GEMINI_MODEL", "")  # vacío = elegir solo el Flash-Lite más nuevo disponible
MODELO = MODELO_PREFERIDO or "auto"
MAX_TURNOS = 12            # mensajes de historial que se envían a Gemini
MAX_CARACTERES = 600       # por mensaje del cliente
MAX_IMAGEN_BYTES = 4 * 1024 * 1024
TIPOS_IMAGEN = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}
MAX_PASOS_HERRAMIENTAS = 4
MAX_TARJETAS = 6           # tarjetas de producto que se muestran en el chat
LIMITE_POR_IP = int(os.environ.get("LIMITE_MENSAJES_10MIN", "25"))

ORIGENES = [o.strip() for o in os.environ.get(
    "ALLOWED_ORIGINS",
    "https://www.tufarmaciaactual.com,https://tufarmaciaactual.com",
).split(",") if o.strip()]

app = Flask(__name__, static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 6 * 1024 * 1024
CORS(app, resources={r"/api/*": {"origins": ORIGENES}})

_cliente = None


def cliente():
    global _cliente
    if _cliente is None:
        _cliente = genai.Client(
            api_key=os.environ["GEMINI_API_KEY"],
            http_options=types.HttpOptions(timeout=12_000, retry_options=types.HttpRetryOptions(attempts=1)),
        )
    return _cliente


_modelos_cache = []


def modelos_disponibles():
    """Modelos de la clave que sirven para generar texto (se consulta una sola vez)."""
    if _modelos_cache:
        return _modelos_cache
    out = _modelos_cache
    for m in cliente().models.list():
        metodos = getattr(m, "supported_actions", None) or getattr(m, "supported_generation_methods", None) or []
        if not metodos or "generateContent" in metodos:
            out.append((m.name or "").replace("models/", ""))
    return out


def elegir_modelo():
    """El Flash-Lite estable más nuevo, con los Flash de respaldo (sin 'preview', 'exp', 'tts', 'image')."""
    global MODELO
    if MODELO_PREFERIDO:
        MODELO = MODELO_PREFERIDO
        return MODELO
    nombres = modelos_disponibles()

    def version(n):
        m = re.search(r"gemini-(\d+)(?:\.(\d+))?-flash", n)
        return (int(m.group(1)), int(m.group(2) or 0)) if m else (0, 0)

    excluir = r"preview|exp|tts|image|audio|live|8b|thinking|omni|gemini-2\."
    flash = sorted([n for n in nombres if n.endswith("-flash") and not re.search(excluir, n)], key=version, reverse=True)
    lite = sorted([n for n in nombres if n.endswith("-flash-lite") and not re.search(excluir, n)], key=version, reverse=True)
    global RESPALDOS
    # Primero el liviano: acierta igual y no se satura; los grandes quedan de respaldo (máx. 3 para no hacer esperar)
    orden = lite[:1] + flash[:1] + lite[1:2] + flash[1:2] or nombres[:1]
    MODELO, RESPALDOS = orden[0], orden[1:]
    log.info("Modelo elegido: %s; respaldos: %s", MODELO, RESPALDOS)
    return MODELO


RESPALDOS = [m for m in os.environ.get("GEMINI_FALLBACKS", "").split(",") if m.strip()]


def generar(contenidos):
    """Llama a Gemini; si el modelo está saturado o no existe, prueba los de respaldo.
    El modelo que responde pasa al frente de la lista para los próximos mensajes."""
    global MODELO, RESPALDOS
    ultimo = None
    orden = [MODELO] + [r for r in RESPALDOS if r != MODELO]
    for m in orden:
        try:
            t0 = time.time()
            resp = _llamar(m, contenidos)
            log.info("gemini=%s %.1fs", m, time.time() - t0)
            if m != MODELO:
                log.info("Modelo %s respondió; queda como principal (antes %s)", m, MODELO)
                RESPALDOS = [MODELO] + [r for r in RESPALDOS if r != m]
                MODELO = m
            return resp
        except Exception as e:
            codigo = getattr(e, "code", None) or getattr(e, "status_code", None)
            texto = str(e)
            if codigo in (503, 429, 504, 404) or any(k in texto for k in ("UNAVAILABLE", "RESOURCE_EXHAUSTED", "high demand", "DEADLINE_EXCEEDED", "timed out", "Timeout", "NOT_FOUND")):
                log.warning("Modelo %s no disponible (%s); probando respaldo", m, codigo)
                ultimo = e
                continue
            raise
    raise ultimo


# ---------- Herramientas que Gemini puede usar ----------
HERRAMIENTAS = [types.Tool(function_declarations=[
    types.FunctionDeclaration(
        name="buscar_productos",
        description=("Busca productos publicados en la tienda en línea tufarmaciaactual.com. "
                     "Devuelve nombre, precio en Bs y US$, categoría, principio activo, si requiere récipe y enlace. "
                     "Usar con un nombre comercial, principio activo o palabra clave corta. "
                     "Si la marca exacta no aparece, buscar por el principio activo para ofrecer equivalentes."),
        parameters=types.Schema(
            type="OBJECT",
            properties={"termino": types.Schema(type="STRING", description="Texto a buscar, p. ej. 'losartan' o 'atamel'")},
            required=["termino"],
        ),
    ),
    types.FunctionDeclaration(
        name="ver_producto",
        description="Lee la ficha completa de un producto de la web (descripción, principio activo, precio, categoría).",
        parameters=types.Schema(
            type="OBJECT",
            properties={"url": types.Schema(type="STRING", description="Enlace del producto devuelto por buscar_productos")},
            required=["url"],
        ),
    ),
])]

CONFIG = types.GenerateContentConfig(
    system_instruction=INSTRUCCIONES,
    tools=HERRAMIENTAS,
    temperature=0.1,
    max_output_tokens=2048,
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
)


# Razonamiento bajo = respuestas más rápidas. Si un modelo no lo acepta, se usa sin él.
CONFIG_RAPIDA = CONFIG.model_copy(update={"thinking_config": types.ThinkingConfig(thinking_level="LOW")})
_sin_nivel = set()


def _llamar(modelo, contenidos):
    if modelo not in _sin_nivel:
        try:
            return cliente().models.generate_content(model=modelo, contents=contenidos, config=CONFIG_RAPIDA)
        except Exception as e:
            if getattr(e, "code", None) != 400 or "thinking" not in str(e).lower():
                raise
            _sin_nivel.add(modelo)
    return cliente().models.generate_content(model=modelo, contents=contenidos, config=CONFIG)


def _precargar(llamadas):
    """Busca a la vez todo lo que pidió Gemini; queda en caché y luego se lee en orden."""
    terminos = [str((fc.args or {}).get("termino", "")) for fc in llamadas if fc.name == "buscar_productos"]
    if len(terminos) < 2:
        return

    def una(t):
        try:
            tienda.buscar(t)
        except Exception as e:
            log.warning("Precarga %s falló: %s", t, e)
    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(una, terminos))


def ejecutar(nombre, args, vistos, busquedas):
    """Corre una herramienta y guarda los productos para mostrarlos como tarjetas."""
    try:
        if nombre == "buscar_productos":
            res = tienda.buscar(str(args.get("termino", "")))
            busquedas.append((res["termino"], res["total"], {p["url"] for p in res["productos"]}))
            for p in res["productos"]:
                vistos.setdefault(p["url"], p)
            ids = {url: i for i, url in enumerate(vistos, 1)}
            # A Gemini le basta un resumen; las fotos van directo al widget
            return {"total": res["total"], "productos": [
                {"id": ids[p["url"]], "coincide_con_lo_buscado": tienda.coincide(res["termino"], p),
                 **{k: p.get(k) for k in ("nombre", "url", "precio_usd", "precio_bs", "precio_antes_bs",
                                          "categorias", "principio_activo", "requiere_recipe")}}
                for p in res["productos"]
            ]}
        if nombre == "ver_producto":
            return tienda.ficha(str(args.get("url", "")))
        return {"error": f"Herramienta desconocida: {nombre}"}
    except Exception as e:  # la web caída no debe tumbar el chat
        log.warning("Herramienta %s falló: %s", nombre, e)
        return {"error": "No se pudo consultar la web en este momento."}


def conversar(mensajes):
    contenidos = []
    for m in mensajes[-MAX_TURNOS:]:
        texto = str(m.get("texto", ""))[:MAX_CARACTERES].strip()
        rol = "model" if m.get("rol") == "asistente" else "user"
        partes = []
        if rol == "user" and m.get("imagen"):
            img = _decodificar_imagen(m["imagen"])
            if img:
                partes.append(img)
                texto = texto or "¿Tienen este producto? Búscalo en la web."
        if texto:
            partes.append(types.Part.from_text(text=texto))
        if partes:
            contenidos.append(types.Content(role=rol, parts=partes))
    if not contenidos or contenidos[-1].role != "user":
        raise ValueError("Falta el mensaje del cliente")

    vistos = {}
    busquedas = []  # (término, total) de cada búsqueda hecha
    if MODELO == "auto":
        elegir_modelo()
    for _ in range(MAX_PASOS_HERRAMIENTAS + 1):
        resp = generar(contenidos)
        llamadas = resp.function_calls or []
        if not llamadas:
            break
        contenidos.append(resp.candidates[0].content)  # conserva la firma de razonamiento de Gemini
        _precargar(llamadas)
        partes = []
        for fc in llamadas:
            log.info("herramienta=%s args=%s", fc.name, dict(fc.args or {}))
            partes.append(types.Part.from_function_response(
                name=fc.name, id=fc.id, response={"resultado": ejecutar(fc.name, dict(fc.args or {}), vistos, busquedas)}))
        contenidos.append(types.Content(role="user", parts=partes))

    texto, elegidos = separar_tarjetas(resp.text or "")
    texto = texto or (
        "Disculpa, no pude responder eso ahora. Escríbenos por WhatsApp al +58 412-5937251 y te ayudamos.")

    # Tarjetas: solo las que el asistente eligió. Si no lo indicó, las que nombra en el texto.
    lista = list(vistos.values())
    if elegidos is None:
        productos = [p for p in lista if _lo_nombra(texto, p["nombre"])][:MAX_TARJETAS]
    else:
        productos = [lista[i - 1] for i in elegidos if 1 <= i <= len(lista)][:MAX_TARJETAS]
    mas = None
    # «Ver los N resultados» solo cuando el chat se llenó y la búsqueda es la de esas tarjetas
    urls = {p["url"] for p in productos}
    con_resultados = [b for b in busquedas if urls and urls <= b[2]]
    if con_resultados and len(productos) == MAX_TARJETAS:
        termino, total, _ = con_resultados[-1]
        if total > len(productos):
            mas = {"total": total, "url": f"{tienda.SITE}/shop?search={quote(termino)}"}
    return texto, [{k: p.get(k) for k in ("nombre", "url", "imagen", "precio_usd", "precio_bs",
                                          "precio_antes_bs", "requiere_recipe")} for p in productos], mas


def separar_tarjetas(texto):
    """Quita la línea final «TARJETAS: 1, 3» y devuelve (texto, ids). ids es None si no vino la línea."""
    ids = None
    lineas = []
    for linea in texto.splitlines():
        m = re.match(r"[\s*_`]*TARJETAS[\s*_`]*:(.*)$", linea, re.I)
        if m:
            ids = list(dict.fromkeys(int(n) for n in re.findall(r"\d+", m.group(1))))
        else:
            lineas.append(linea)
    return "\n".join(lineas).strip(), ids


def _decodificar_imagen(data_url):
    """Convierte 'data:image/jpeg;base64,...' en una parte de imagen para Gemini."""
    m = re.match(r"data:(image/[\w.+-]+);base64,(.+)$", str(data_url)[:MAX_IMAGEN_BYTES * 2], re.S)
    if not m or m.group(1).lower() not in TIPOS_IMAGEN:
        return None
    try:
        datos = base64.b64decode(m.group(2), validate=True)
    except (ValueError, TypeError):
        return None
    if not datos or len(datos) > MAX_IMAGEN_BYTES:
        return None
    return types.Part.from_bytes(data=datos, mime_type=m.group(1).lower())


def _lo_nombra(texto, nombre):
    t = texto.lower()
    palabras = [w for w in nombre.lower().split() if len(w) > 2][:2]
    return bool(palabras) and all(w in t for w in palabras)


# ---------- Límite simple por IP (evita abuso y gasto de API) ----------
_hist_ip = defaultdict(deque)


def excede_limite(ip):
    ahora = time.time()
    q = _hist_ip[ip]
    while q and ahora - q[0] > 600:
        q.popleft()
    if len(q) >= LIMITE_POR_IP:
        return True
    q.append(ahora)
    return False


@app.post("/api/chat")
def api_chat():
    ip = (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()
    if excede_limite(ip):
        return jsonify(respuesta="Has enviado muchos mensajes seguidos. Espera unos minutos o escríbenos "
                                 "por WhatsApp al +58 412-5937251.", productos=[]), 429
    datos = request.get_json(silent=True) or {}
    mensajes = datos.get("mensajes")
    if not isinstance(mensajes, list) or not mensajes:
        return jsonify(error="Formato inválido"), 400
    try:
        t0 = time.time()
        texto, productos, mas = conversar(mensajes)
        log.info("ok %.1fs productos=%d", time.time() - t0, len(productos))
        return jsonify(respuesta=texto, productos=productos, mas=mas)
    except ValueError as e:
        return jsonify(error=str(e)), 400
    except Exception:
        log.exception("Error en el chat")
        return jsonify(respuesta="Tuvimos un problema técnico. Escríbenos por WhatsApp al +58 412-5937251 "
                                 "y te atendemos.", productos=[]), 200


@app.get("/widget.js")
def widget():
    r = send_from_directory(app.static_folder, "widget.js", mimetype="application/javascript")
    r.headers["Cache-Control"] = "public, max-age=300"
    r.headers["Access-Control-Allow-Origin"] = "*"
    return r


@app.get("/")
def demo():
    return send_from_directory(app.static_folder, "demo.html")


@app.get("/salud")
def salud():
    return {"ok": True, "modelo": MODELO, "clave_configurada": bool(os.environ.get("GEMINI_API_KEY"))}


@app.get("/diagnostico")
def diagnostico():
    """Prueba cada pieza por separado y dice cuál falla (sin exponer la clave)."""
    out = {"clave_configurada": bool(os.environ.get("GEMINI_API_KEY")), "respaldos": RESPALDOS}
    try:
        out["modelos_disponibles"] = modelos_disponibles()[:40]
        out["modelo"] = elegir_modelo() if MODELO == "auto" else MODELO
    except Exception as e:
        out["modelos_error"] = f"{type(e).__name__}: {str(e)[:300]}"
        out["modelo"] = MODELO
    try:
        res = tienda.buscar("atamel", limite=2)
        out["web"] = {"ok": True, "total": res["total"], "primero": (res["productos"] or [{}])[0].get("nombre")}
    except Exception as e:
        out["web"] = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:200]}"}
    try:
        r = generar([types.Content(role="user", parts=[types.Part.from_text(text="Responde solo: OK")])])
        out["gemini"] = {"ok": True, "respuesta": (r.text or "")[:50], "modelo_usado": getattr(r, "model_version", None)}
    except Exception as e:
        out["gemini"] = {"ok": False, "error": f"{type(e).__name__}: {str(e)[:400]}"}
    return out


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), debug=False)
