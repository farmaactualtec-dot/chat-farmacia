"""Consultas a la web pública tufarmaciaactual.com (Odoo Website).

No usa credenciales ni toca nada de Odoo: lee lo mismo que ve un cliente.
- Buscador: /shop?search= (la misma página de resultados que ve el cliente) y, de respaldo,
  /website/snippet/autocomplete (tolera errores de escritura).
- Ficha: página del producto (precio en US$, principio activo, descripción, categoría).

La web solo publica productos con existencia en el Eurobuilding, así que
"aparece en la web" = "disponible para pedir en línea".
"""
import html as _html
import json
import os
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher

import requests
from bs4 import BeautifulSoup

SITE = os.environ.get("SITE_URL", "https://www.tufarmaciaactual.com").rstrip("/")
CACHE_SEG = int(os.environ.get("CACHE_SEGUNDOS", "600"))  # 10 min: los precios cambian a diario

_http = requests.Session()
_http.headers.update({"User-Agent": "FarmaciaActual-Chat/1.0 (+https://www.tufarmaciaactual.com)"})
_cache: dict = {}


def _get_cache(clave):
    v = _cache.get(clave)
    if v and time.time() - v[0] < CACHE_SEG:
        return v[1]
    return None


def _set_cache(clave, valor):
    if len(_cache) > 2000:  # evita que crezca sin límite
        _cache.clear()
    _cache[clave] = (time.time(), valor)
    return valor


def _limpio(texto):
    """Quita etiquetas HTML y espacios de más."""
    if not texto:
        return ""
    texto = re.sub(r"<[^>]+>", " ", texto)
    return re.sub(r"\s+", " ", _html.unescape(texto)).strip()


def _url_absoluta(ruta):
    if not ruta:
        return ""
    return ruta if ruta.startswith("http") else SITE + ruta


def _es_con_recipe(*textos):
    t = " ".join(x for x in textos if x).lower()
    # Ojo: la categoría «Sin récipe» también contiene la palabra «récipe»
    return any(p in t for p in ("con récipe", "con recipe", "psicotr", "con receta"))


def _fonetico(texto):
    """Forma simplificada para comparar palabras mal escritas (lozartan = losartan, bentolin = ventolin)."""
    t = unicodedata.normalize("NFD", (texto or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    for a, b in (("ph", "f"), ("h", ""), ("v", "b"), ("z", "s"), ("ce", "se"), ("ci", "si"),
                 ("qu", "k"), ("c", "k"), ("y", "i"), ("x", "s")):
        t = t.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", t)


def coincide(termino, producto):
    """¿El producto se parece de verdad a lo buscado? El buscador de la web es tolerante y a veces
    devuelve cosas que no tienen nada que ver (bentolin -> Differin)."""
    buscadas = [w for w in re.findall(r"[a-z]{4,}", _fonetico(termino))]
    if not buscadas:
        return True
    texto = f"{producto.get('nombre') or ''} {producto.get('principio_activo') or ''}"
    palabras = re.findall(r"[a-z]{3,}", _fonetico(texto))
    return any(b in p or SequenceMatcher(None, b, p).ratio() > 0.8 for b in buscadas for p in palabras)


def buscar(termino: str, limite: int = 12) -> dict:
    """Busca en la tienda en línea como lo haría un cliente.

    1) Página de resultados /shop?search= (busca por nombre y por principio activo).
    2) Si no hay nada, el buscador rápido de la web, que tolera errores de escritura.
    """
    termino = (termino or "").strip()[:80]
    if not termino:
        return {"termino": termino, "total": 0, "productos": []}
    clave = ("buscar", termino.lower(), limite)
    if (c := _get_cache(clave)) is not None:
        return c

    total, productos = _buscar_en_tienda(termino, limite)
    if not productos:
        total, productos = _buscar_autocompletar(termino, limite)
    return _set_cache(clave, {"termino": termino, "total": total, "productos": productos})


def _precio(nodo):
    return _limpio(nodo.get_text(" ")) if nodo else None


def _buscar_en_tienda(termino, limite):
    r = _http.get(f"{SITE}/shop", params={"search": termino}, timeout=20)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")

    total = None
    m = re.search(r"(\d+)\s+productos?\s+encontrados", soup.get_text(" "))
    if m:
        total = int(m.group(1))

    productos = []
    for card in soup.select(".tp-product-item[data-product-template-id]")[:limite]:
        titulo = card.select_one(".tp-product-title a") or card.select_one("a[itemprop=name]")
        if not titulo:
            continue
        img = card.select_one("img.tp-product-image") or card.select_one("img")
        alt = img.get("alt", "") if img else ""
        activo = re.match(r"\s*\[([^\]]+)\]", alt)
        categoria = card.select_one(".tp-product-content a[href*='/shop/category']")
        bloque_precio = card.select_one(".product_price")
        actual = bloque_precio.select_one("[data-oe-expression*='price_reduce'], .text-primary") if bloque_precio else None
        antes = bloque_precio.select_one("del, [class*='line-through']") if bloque_precio else None
        cat = _limpio(categoria.get_text()) if categoria else ""
        productos.append({
            "nombre": titulo.get("title") or _limpio(titulo.get_text()),
            "url": _url_absoluta(titulo.get("href")),
            "imagen": _url_absoluta(re.sub(r"/image_1024/.*", "/image_256", img.get("src", ""))) if img else "",
            "precio_usd": (_precio(card.select_one(".fa-usd-price")) or "").replace("\xa0", " ") or None,
            "precio_bs": _precio(actual),
            "precio_antes_bs": _precio(antes),
            "categorias": [cat] if cat else [],
            "principio_activo": activo.group(1).strip() if activo else None,
            "requiere_recipe": _es_con_recipe(cat),
        })
    return (total if total is not None else len(productos)), productos


def _buscar_autocompletar(termino, limite):
    payload = {
        "jsonrpc": "2.0",
        "method": "call",
        "params": {
            "search_type": "products",
            "term": termino,
            "order": "name asc",
            "limit": limite,
            "max_nb_chars": 200,
            "options": {
                "displayDescription": True,
                "displayDetail": True,
                "displayExtraDetail": True,
                "displayExtraLink": True,
                "displayImage": True,
                "allowFuzzy": True,
            },
        },
    }
    r = _http.post(f"{SITE}/website/snippet/autocomplete", json=payload, timeout=15)
    r.raise_for_status()
    data = (r.json() or {}).get("result") or {}

    productos = []
    for it in (data.get("results") or [])[:limite]:
        categorias = [
            _limpio(c)
            for c in re.findall(r"<button[^>]*onclick[^>]*>(.*?)</button>", it.get("extra_link") or "", re.S)
        ]
        productos.append({
            "nombre": _limpio(it.get("name")),
            "url": _url_absoluta(it.get("website_url")),
            "imagen": _url_absoluta((it.get("image_url") or "").replace("image_128", "image_256")),
            "precio_bs": _limpio(it.get("detail")) or None,
            "precio_antes_bs": _limpio(it.get("detail_strike")) or None,
            "categorias": [c for c in categorias if c],
        })

    # El buscador rápido no trae el precio en US$: se completa con la ficha
    with ThreadPoolExecutor(max_workers=4) as ex:
        fichas = list(ex.map(lambda p: _ficha_segura(p["url"]), productos))
    for p, f in zip(productos, fichas):
        p["precio_usd"] = f.get("precio_usd")
        p["principio_activo"] = f.get("principio_activo")
        p["requiere_recipe"] = _es_con_recipe(" ".join(p["categorias"]), f.get("descripcion"), f.get("categoria"))
    return data.get("results_count", len(productos)), productos


def _ficha_segura(url):
    try:
        return ficha(url)
    except Exception:
        return {}


def ficha(url: str) -> dict:
    """Lee la ficha pública de un producto de la web."""
    url = _url_absoluta(url)
    if not url.startswith(SITE + "/shop/"):
        return {"error": "Solo se pueden consultar fichas de productos de tufarmaciaactual.com"}
    if (c := _get_cache(("ficha", url))) is not None:
        return c

    r = _http.get(url, timeout=15)
    r.raise_for_status()
    pagina = r.text

    info = {"url": url}
    for bloque in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', pagina, re.S):
        try:
            datos = json.loads(bloque)
        except ValueError:
            continue
        for obj in datos if isinstance(datos, list) else [datos]:
            if not isinstance(obj, dict):
                continue
            if obj.get("@type") == "Product":
                oferta = obj.get("offers") or {}
                if isinstance(oferta, list):
                    oferta = oferta[0] if oferta else {}
                info["nombre"] = obj.get("name")
                if oferta.get("priceCurrency") == "USD" and oferta.get("price") is not None:
                    info["precio_usd"] = f"US$ {float(oferta['price']):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
                info["disponible_en_web"] = "InStock" in str(oferta.get("availability", "InStock"))
                sku = (obj.get("sku") or "").strip()
                if sku and not re.fullmatch(r"[\d\-]+", sku):
                    info["principio_activo"] = sku
            elif obj.get("@type") == "BreadcrumbList":
                migas = [e.get("name") for e in obj.get("itemListElement", []) if isinstance(e, dict)]
                migas = [m for m in migas if m and m not in ("All Products", "Todos los productos")]
                if migas:
                    info["categoria"] = " > ".join(migas)

    soup = BeautifulSoup(pagina, "html.parser")
    desc = soup.find(id="product_full_description")
    if desc:
        info["descripcion"] = _limpio(desc.get_text(" "))[:1500]
    elif (meta := soup.find("meta", attrs={"name": "description"})) and meta.get("content"):
        info["descripcion"] = meta["content"][:500]

    info["requiere_recipe"] = _es_con_recipe(info.get("descripcion"), info.get("categoria"))
    return _set_cache(("ficha", url), info)
