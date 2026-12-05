/* Chat de Tu Farmacia Actual — widget para pegar en la web.
 * Uso: <script src="https://TU-APP.up.railway.app/widget.js" defer></script>
 * Opcional: data-posicion="izquierda" | data-abajo="110" (px desde abajo en teléfono)
 */
(function () {
  if (window.__faChat) return;
  window.__faChat = true;

  var script = document.currentScript || document.querySelector('script[src*="widget.js"]');
  var API = new URL(script.src).origin + "/api/chat";
  var IZQ = (script.getAttribute("data-posicion") || "") === "izquierda";
  var ABAJO_MOVIL = parseInt(script.getAttribute("data-abajo") || "110", 10);
  var WA = "https://wa.me/584125937251";
  var CLAVE = "fa_chat_v1";

  var AZUL = "#006CD5", OSCURO = "#011E55", TURQ = "#00C4B4";

  var css = `
  :host { all: initial; }
  * { box-sizing: border-box; font-family: Poppins, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  .btn { position: fixed; ${IZQ ? "left" : "right"}: 18px; bottom: 20px; z-index: 2147483000;
    display: flex; align-items: center; gap: 8px; border: 0; cursor: pointer; color: #fff;
    background: linear-gradient(135deg, ${AZUL}, ${OSCURO}); border-radius: 999px; padding: 12px 16px 12px 13px;
    box-shadow: 0 8px 24px rgba(1,30,85,.35); font-size: 14px; font-weight: 600; }
  .btn svg { width: 22px; height: 22px; flex: none; }
  .btn .pt { width: 9px; height: 9px; border-radius: 50%; background: ${TURQ}; box-shadow: 0 0 0 3px rgba(0,196,180,.3); }
  .panel { position: fixed; ${IZQ ? "left" : "right"}: 18px; bottom: 86px; z-index: 2147483001; width: 380px; max-width: calc(100vw - 24px);
    height: 600px; max-height: calc(100vh - 110px); background: #fff; border-radius: 18px; overflow: hidden;
    box-shadow: 0 18px 50px rgba(1,30,85,.28); display: none; flex-direction: column; }
  .panel.abierto { display: flex; }
  .cab { background: linear-gradient(135deg, ${AZUL}, ${OSCURO}); color: #fff; padding: 14px 14px 12px 16px; display: flex; gap: 10px; align-items: center; }
  .cab .av { width: 38px; height: 38px; border-radius: 50%; background: rgba(255,255,255,.15); display: grid; place-items: center; flex: none; }
  .cab .av svg { width: 20px; height: 20px; }
  .cab b { display: block; font-size: 15px; }
  .cab small { font-size: 12px; opacity: .85; }
  .cab .x { margin-left: auto; background: none; border: 0; color: #fff; font-size: 24px; line-height: 1; cursor: pointer; padding: 4px 6px; }
  .msgs { flex: 1; overflow-y: auto; padding: 14px; background: #F4F7FC; display: flex; flex-direction: column; gap: 10px; }
  .m { max-width: 86%; padding: 10px 12px; border-radius: 14px; font-size: 14px; line-height: 1.45; color: #1b2433; white-space: normal; word-wrap: break-word; }
  .m.bot { background: #fff; border: 1px solid #e3e9f3; border-top-left-radius: 4px; align-self: flex-start; }
  .m.yo { background: ${AZUL}; color: #fff; border-top-right-radius: 4px; align-self: flex-end; }
  .m a { color: ${AZUL}; font-weight: 600; }
  .m.yo a { color: #fff; }
  .cards { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; align-self: stretch; }
  .cards .mas { grid-column: 1 / -1; text-align: center; font-size: 12.5px; font-weight: 600; color: ${AZUL}; text-decoration: none; padding: 6px; }
  .card { min-width: 0; background: #fff; border: 1px solid #e3e9f3; border-radius: 12px; padding: 8px; display: flex; flex-direction: column; gap: 4px; text-decoration: none; color: #1b2433; }
  .card img { width: 100%; height: 96px; object-fit: contain; background: #fff; border-radius: 8px; }
  .card .n { font-size: 12px; font-weight: 600; line-height: 1.3; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; min-height: 47px; }
  .card .usd { font-size: 14px; font-weight: 700; color: ${OSCURO}; }
  .card .bs { font-size: 11px; color: #5a6578; }
  .card .antes { font-size: 11px; color: #9aa3b2; text-decoration: line-through; }
  .card .rx { align-self: flex-start; font-size: 10px; font-weight: 600; color: #8a4b00; background: #fff1dc; border-radius: 6px; padding: 2px 6px; }
  .card .ver { margin-top: auto; text-align: center; font-size: 12px; font-weight: 600; color: #fff; background: ${AZUL}; border-radius: 8px; padding: 6px; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chip { border: 1px solid ${AZUL}; color: ${AZUL}; background: #fff; border-radius: 999px; padding: 6px 10px; font-size: 12.5px; cursor: pointer; }
  .esc { align-self: flex-start; background: #fff; border: 1px solid #e3e9f3; border-radius: 14px; padding: 10px 14px; display: flex; gap: 4px; }
  .esc i { width: 7px; height: 7px; border-radius: 50%; background: #9fb0c9; animation: b 1s infinite; }
  .esc i:nth-child(2) { animation-delay: .15s } .esc i:nth-child(3) { animation-delay: .3s }
  @keyframes b { 0%, 80%, 100% { opacity: .3; transform: translateY(0) } 40% { opacity: 1; transform: translateY(-3px) } }
  form { display: flex; gap: 8px; padding: 10px; border-top: 1px solid #e3e9f3; background: #fff; }
  input { flex: 1; min-width: 0; border: 1px solid #cdd7e6; border-radius: 12px; padding: 11px 12px; font-size: 16px; outline: none; color: #1b2433; }
  input:focus { border-color: ${AZUL}; }
  .cam { flex: none; border: 1px solid #cdd7e6; border-radius: 12px; background: #fff; color: ${AZUL}; width: 44px; cursor: pointer; display: grid; place-items: center; }
  .cam svg { width: 21px; height: 21px; }
  .m.yo img { display: block; max-width: 180px; max-height: 180px; border-radius: 10px; margin-bottom: 6px; }
  .prev { display: none; align-items: center; gap: 8px; padding: 8px 10px 0; background: #fff; font-size: 12px; color: #5a6578; }
  .prev.on { display: flex; }
  .prev img { width: 44px; height: 44px; object-fit: cover; border-radius: 8px; border: 1px solid #e3e9f3; }
  .prev button { margin-left: auto; border: 0; background: none; color: ${AZUL}; font-weight: 600; cursor: pointer; font-size: 12px; }
  .env { flex: none; border: 0; border-radius: 12px; background: ${TURQ}; color: #fff; width: 46px; cursor: pointer; display: grid; place-items: center; }
  .env:disabled { opacity: .5; cursor: default; }
  .env svg { width: 20px; height: 20px; }
  .pie { font-size: 10.5px; color: #6b7686; text-align: center; padding: 0 10px 9px; background: #fff; }
  .pie a { color: #1faa53; font-weight: 600; text-decoration: none; }
  @media (max-width: 600px) {
    .btn { bottom: ${ABAJO_MOVIL}px; padding: 12px; }
    .btn .tx { display: none; }
    .panel { left: 0; right: 0; bottom: 0; width: 100vw; max-width: 100vw; height: 100%; height: 100dvh; max-height: 100dvh; border-radius: 0; }
  }`;

  var IC_CHAT = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/><path d="M12 8v6M9 11h6"/></svg>';
  var IC_CAM = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3.5"/></svg>';
  var IC_ENV = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 2 11 13"/><path d="M22 2 15 22l-4-9-9-4z"/></svg>';

  var host = document.createElement("div");
  host.id = "fa-chat";
  var raiz = host.attachShadow({ mode: "open" });
  raiz.innerHTML = '<style>' + css + '</style>' +
    '<button class="btn" aria-label="Habla con la doctora Daniela, asistente virtual de la farmacia"><span class="pt"></span>' + IC_CHAT + '<span class="tx">Habla con la doctora Daniela</span></button>' +
    '<div class="panel" role="dialog" aria-label="Chat de Farmacia Actual">' +
      '<div class="cab"><div class="av">' + IC_CHAT + '</div><div><b>Dra. Daniela De Oliveira</b><small>Asistente virtual · Farmacia Actual</small></div><button class="x" aria-label="Cerrar">×</button></div>' +
      '<div class="msgs" aria-live="polite"></div>' +
      '<div class="prev"><img alt=""><span>Foto lista para enviar</span><button type="button">Quitar</button></div>' +
      '<form><button class="cam" type="button" aria-label="Enviar foto del producto" title="Enviar foto del producto">' + IC_CAM + '</button><input type="file" accept="image/*" hidden><input type="text" maxlength="600" placeholder="Escribe tu pregunta o envía una foto…" aria-label="Tu pregunta"><button class="env" type="submit" aria-label="Enviar">' + IC_ENV + '</button></form>' +
      '<div class="pie">Información general: no sustituye la consulta con tu médico. ¿Prefieres una persona? <a href="' + WA + '" target="_blank" rel="noopener">WhatsApp</a></div>' +
    '</div>';
  document.body.appendChild(host);

  var $ = function (s) { return raiz.querySelector(s); };
  var btn = $(".btn"), panel = $(".panel"), msgs = $(".msgs"), form = $("form"), input = $("input[type=text]"), env = $(".env");
  var cam = $(".cam"), archivo = $("input[type=file]"), prev = $(".prev"), fotoPendiente = null;

  // Reduce la foto en el teléfono antes de enviarla (máx. 1024 px, JPEG)
  function reducirFoto(file) {
    return new Promise(function (ok, fallo) {
      var url = URL.createObjectURL(file), im = new Image();
      im.onload = function () {
        var k = Math.min(1, 1024 / Math.max(im.width, im.height));
        var c = document.createElement("canvas"); c.width = Math.round(im.width * k); c.height = Math.round(im.height * k);
        c.getContext("2d").drawImage(im, 0, 0, c.width, c.height);
        URL.revokeObjectURL(url); ok(c.toDataURL("image/jpeg", 0.85));
      };
      im.onerror = function () { URL.revokeObjectURL(url); fallo(); };
      im.src = url;
    });
  }
  cam.onclick = function () { archivo.click(); };
  archivo.onchange = function () {
    var f = archivo.files && archivo.files[0]; archivo.value = "";
    if (!f) return;
    reducirFoto(f).then(function (d) {
      fotoPendiente = d; prev.querySelector("img").src = d; prev.classList.add("on"); input.focus();
    }).catch(function () { pintarMensaje("asistente", "No pude leer esa imagen. Prueba con una foto JPG o PNG."); abajo(); });
  };
  prev.querySelector("button").onclick = function () { fotoPendiente = null; prev.classList.remove("on"); };

  var historial = [];
  try { historial = JSON.parse(sessionStorage.getItem(CLAVE) || "[]"); } catch (e) { historial = []; }
  function guardar() { try { sessionStorage.setItem(CLAVE, JSON.stringify(historial.slice(-30).map(function (m) { var c = {}; for (var k in m) if (k !== "imagen") c[k] = m[k]; if (m.imagen) c.tuvoFoto = true; return c; }))); } catch (e) {} }

  function esc(t) { return String(t || "").replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); }
  function formato(t) {
    var h = esc(t);
    h = h.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    h = h.replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
    h = h.replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/(^|\s)\*([^*\n]+)\*/g, "$1<i>$2</i>");
    h = h.replace(/^\s*[-•]\s+/gm, "• ").replace(/\n/g, "<br>");
    return h;
  }
  function abajo() { msgs.scrollTop = msgs.scrollHeight; }

  function pintarMensaje(rol, texto, imagen) {
    var d = document.createElement("div");
    d.className = "m " + (rol === "usuario" ? "yo" : "bot");
    d.innerHTML = (imagen ? '<img alt="Foto enviada" src="' + imagen + '">' : "") + formato(texto);
    msgs.appendChild(d);
    return d;
  }
  function pintarProductos(lista, mas) {
    if (!lista || !lista.length) return;
    var c = document.createElement("div");
    c.className = "cards";
    lista.forEach(function (p) {
      var a = document.createElement("a");
      a.className = "card"; a.href = p.url; a.target = "_blank"; a.rel = "noopener";
      a.innerHTML = (p.imagen ? '<img loading="lazy" alt="" src="' + esc(p.imagen) + '">' : "") +
        (p.requiere_recipe ? '<span class="rx">Con récipe</span>' : "") +
        '<span class="n">' + esc(p.nombre) + '</span>' +
        (p.precio_usd ? '<span class="usd">' + esc(p.precio_usd) + '</span>' : "") +
        (p.precio_bs ? '<span class="bs">' + esc(p.precio_bs) + '</span>' : "") +
        (p.precio_antes_bs ? '<span class="antes">Antes ' + esc(p.precio_antes_bs) + '</span>' : "") +
        '<span class="ver">Ver producto</span>';
      c.appendChild(a);
    });
    if (mas && mas.url) {
      var m = document.createElement("a");
      m.className = "mas"; m.href = mas.url; m.target = "_blank"; m.rel = "noopener";
      m.textContent = "Ver los " + mas.total + " resultados en la web →";
      c.appendChild(m);
    }
    msgs.appendChild(c);
  }
  function pintarTodo() {
    msgs.innerHTML = "";
    pintarMensaje("asistente", "¡Hola! 👋 Soy la Dra. Daniela De Oliveira, asistente virtual de Tu Farmacia Actual. Pregúntame si tenemos un medicamento, su precio o sus presentaciones y lo busco en la tienda. También puedes enviarme una foto de la caja 📷");
    if (!historial.length) {
      var ch = document.createElement("div");
      ch.className = "chips";
      ["¿Tienen Mounjaro?", "Algo para la gripe", "¿Hacen delivery?", "Hablar con una persona"].forEach(function (t) {
        var b = document.createElement("button");
        b.className = "chip"; b.type = "button"; b.textContent = t;
        b.onclick = function () {
          if (t === "Hablar con una persona") { window.open(WA, "_blank", "noopener"); return; }
          enviar(t);
        };
        ch.appendChild(b);
      });
      msgs.appendChild(ch);
    }
    historial.forEach(function (m) { pintarMensaje(m.rol, m.tuvoFoto && !m.texto ? "📷 (foto enviada)" : m.texto, m.imagen); pintarProductos(m.productos, m.mas); });
    abajo();
  }

  var ocupado = false;
  function enviar(texto) {
    texto = (texto || "").trim();
    var foto = fotoPendiente;
    if ((!texto && !foto) || ocupado) return;
    ocupado = true; env.disabled = true; input.value = "";
    fotoPendiente = null; prev.classList.remove("on");
    var chips = $(".chips"); if (chips) chips.remove();
    var mio = { rol: "usuario", texto: texto };
    if (foto) mio.imagen = foto;
    historial.push(mio);
    pintarMensaje("usuario", texto || "¿Tienen este producto?", foto);
    var e = document.createElement("div"); e.className = "esc"; e.innerHTML = "<i></i><i></i><i></i>";
    msgs.appendChild(e); abajo();

    fetch(API, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mensajes: historial.map(function (m, i) {
        var o = { rol: m.rol, texto: m.texto };
        if (m.imagen && i === historial.length - 1) o.imagen = m.imagen; // solo la foto actual viaja al servidor
        return o;
      }) })
    }).then(function (r) { return r.json(); }).then(function (d) {
      var r = { rol: "asistente", texto: d.respuesta || "Disculpa, no pude responder. Escríbenos por WhatsApp al +58 412-5937251.", productos: d.productos || [], mas: d.mas || null };
      historial.push(r);
      e.remove(); var nodo = pintarMensaje(r.rol, r.texto); pintarProductos(r.productos, r.mas);
      msgs.scrollTop = Math.max(0, nodo.offsetTop - msgs.offsetTop - 12);
      return true;
    }).catch(function () {
      historial.pop();
      e.remove(); pintarMensaje("asistente", "No tengo conexión en este momento. Intenta de nuevo o escríbenos por WhatsApp al +58 412-5937251.");
    }).then(function (ok) {
      guardar(); ocupado = false; env.disabled = false; if (!ok) abajo();
      if (window.matchMedia("(min-width: 601px)").matches) input.focus();
    });
  }

  function abrir() { panel.classList.add("abierto"); btn.style.display = "none"; if (!msgs.children.length) pintarTodo(); abajo(); if (window.matchMedia("(min-width: 601px)").matches) input.focus(); }
  function cerrar() { panel.classList.remove("abierto"); btn.style.display = ""; }
  btn.onclick = abrir;
  $(".x").onclick = cerrar;
  form.onsubmit = function (ev) { ev.preventDefault(); enviar(input.value); };
})();
