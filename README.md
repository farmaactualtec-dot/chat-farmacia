# Chat de Tu Farmacia Actual (Gemini + tufarmaciaactual.com)

Asistente que responde preguntas sobre medicamentos, buscando en vivo en la tienda en línea
(lo mismo que ve un cliente): nombre, precio en US$ y Bs, si es con récipe y el enlace a la ficha.
No usa usuario de Odoo ni modifica nada: solo lee la web pública.

```
Cliente en la web ──> widget.js (botón flotante) ──> este servidor (Railway) ──> Gemini
                                                          │
                                                          └──> tufarmaciaactual.com/shop?search=…
```

La clave de Gemini vive solo en Railway; nunca queda expuesta en la web.

## Archivos

| Archivo | Qué hace |
|---|---|
| `app.py` | Servidor Flask: `/api/chat`, `/widget.js`, página de prueba `/` y `/salud` |
| `tienda.py` | Busca en la web (página de resultados de la tienda y, de respaldo, el buscador rápido) y lee fichas |
| `prompt.py` | **Reglas y tono del asistente** (lo que se edita para ajustar cómo responde) |
| `static/widget.js` | Botón y ventana de chat con los colores de la marca |
| `static/demo.html` | Página para probar antes de ponerlo en la web |

## 1. Sacar la clave de Gemini

1. Entra a https://aistudio.google.com/apikey con la cuenta de Google de la farmacia.
2. «Create API key» y cópiala.
3. Recomendado: activa la facturación (plan pago) en ese proyecto. En el plan gratuito Google puede
   usar las conversaciones para mejorar sus productos, y aquí la gente escribe sobre su salud.
   Con Flash el costo por conversación es de centavos.

## 2. Publicarlo en Railway

1. Sube esta carpeta a un repo nuevo de GitHub (p. ej. `farmaactualtec-dot/chat-farmacia`)
   o, desde la carpeta, `railway init` y `railway up`.
2. En Railway → el servicio → **Variables**, agrega:
   - `GEMINI_API_KEY` = la clave del paso 1
   - (opcionales, ver `.env.example`) `GEMINI_MODEL`, `ALLOWED_ORIGINS`, `LIMITE_MENSAJES_10MIN`
3. Railway detecta Python y usa el `Procfile`. En **Settings → Networking → Generate Domain** crea la URL
   pública, por ejemplo `https://chat-farmacia-production.up.railway.app`.
4. Prueba: abre esa URL (sale la página de prueba con el chat) y `…/salud` debe responder `{"ok": true}`.

## 3. Ponerlo en tufarmaciaactual.com (Odoo 19)

1. En Odoo, abre el **Sitio web** y pulsa **Editar**.
2. Pestaña **Tema** → sección **Avanzado** → **Inyección de código** (Code Injection).
3. En el campo **`</body>`** pega (cambiando la URL por la de Railway):

```html
<script src="https://TU-APP.up.railway.app/widget.js" defer></script>
```

4. Guarda. El botón «Habla con la doctora Daniela» aparece abajo a la derecha en todas las páginas.

Opciones del script:
- `data-posicion="izquierda"` lo pasa al lado izquierdo.
- `data-abajo="110"` sube o baja el botón en el teléfono (por defecto queda encima de la barra inferior y de «Filtros»).

Para quitarlo, basta con borrar esa línea.

## Ajustes frecuentes

- **Tono, reglas o datos de la farmacia** (delivery, pagos, políticas): `prompt.py`.
- **Modelo**: variable `GEMINI_MODEL` (por defecto `gemini-flash-latest`, que siempre apunta al Flash más nuevo).
- **Límite de mensajes por persona**: `LIMITE_MENSAJES_10MIN` (25 por defecto) para cuidar el gasto.
- Los resultados se guardan 10 minutos en memoria para no cargar la web; los precios siguen la tasa del día.

## Qué hace y qué no hace el asistente

Hace: buscar si un producto está en la web, dar precio en US$ y Bs, presentaciones, decir si es con
récipe, explicar en términos generales para qué se usa un medicamento conocido, y mandar al WhatsApp,
a «Lo buscamos por ti» o al presupuesto cuando corresponde.

- **Equivalentes de otra marca:** si piden una marca que no está (p. ej. Atamel), busca por el principio
  activo (acetaminofén) y ofrece lo que sí hay, aclarando que es otra marca y que lo confirme con su
  médico o farmacéutico.
- **Fotos:** el cliente puede enviar una foto de la caja, el blíster o el récipe (botón de la cámara).
  La foto se reduce en el teléfono a 1024 px, va a Gemini para identificar el producto y no se guarda
  en el servidor.

No hace: diagnosticar, dar dosis, sugerir cambiar o suspender tratamientos, ni decir cuántas unidades
quedan. Ante una emergencia, manda a la emergencia más cercana o al 911.

Los mensajes no se guardan en el servidor; en los registros solo queda qué búsquedas hizo el asistente.
- **`/diagnostico`** pide la cabecera `X-Diagnostico-Token` con el valor de la variable `DIAGNOSTICO_TOKEN`. Sin la variable está apagado (gasta una llamada a Gemini).
