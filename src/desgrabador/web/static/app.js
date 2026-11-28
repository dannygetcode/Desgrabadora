// Interfaz del Desgrabador: envía trabajos, sigue su progreso por SSE y muestra la transcripción.

const $ = (id) => document.getElementById(id);
const trabajos = new Map(); // id -> { nombre, estado, segmentos, resumen, formatos, error, mensaje, progreso }
let actual = null;
let fuente = "archivo";

const ETAPAS = { obtener: 0.05, preparar: 0.1, transcribir: 0.85 };

function tiempo(segundos) {
  const s = Math.floor(segundos);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), r = s % 60;
  return (h ? `${h}:${String(m).padStart(2, "0")}` : `${m}`) + `:${String(r).padStart(2, "0")}`;
}

function duracion(segundos) {
  const m = Math.floor(segundos / 60), s = Math.round(segundos % 60);
  return m ? `${m} min ${s} s` : `${s} s`;
}

// --- Datos del sistema ---------------------------------------------------------
fetch("/api/info").then((r) => r.json()).then((info) => {
  $("version").textContent = `v${info.version}`;
  $("carpeta").textContent = info.carpeta;
  const estado = $("estado-sistema");
  estado.textContent = info.ffmpeg ? "Listo · procesamiento local" : "Falta FFmpeg: instálalo para transcribir";
  estado.classList.toggle("mal", !info.ffmpeg);
}).catch(() => { $("estado-sistema").textContent = "Sin conexión con el servidor"; });

// --- Formulario ------------------------------------------------------------------
document.querySelectorAll(".pestana").forEach((p) =>
  p.addEventListener("click", () => {
    fuente = p.dataset.fuente;
    document.querySelectorAll(".pestana").forEach((x) => {
      x.classList.toggle("activa", x === p);
      x.setAttribute("aria-selected", x === p);
    });
    $("zona").classList.toggle("oculto", fuente !== "archivo");
    $("campo-enlace").classList.toggle("oculto", fuente !== "enlace");
  }),
);

const zona = $("zona");
const entradaArchivo = $("archivo");
function mostrarArchivo() {
  const f = entradaArchivo.files[0];
  $("zona-texto").innerHTML = f
    ? `<strong></strong><br><span class="enlace-falso">cambiar archivo</span>`
    : `Arrastra un audio o video aquí<br><span class="enlace-falso">o elige un archivo</span>`;
  if (f) $("zona-texto").querySelector("strong").textContent = `${f.name} · ${(f.size / 1048576).toFixed(1)} MB`;
}
entradaArchivo.addEventListener("change", mostrarArchivo);
["dragenter", "dragover"].forEach((ev) => zona.addEventListener(ev, (e) => { e.preventDefault(); zona.classList.add("encima"); }));
["dragleave", "drop"].forEach((ev) => zona.addEventListener(ev, () => zona.classList.remove("encima")));
zona.addEventListener("drop", (e) => {
  e.preventDefault();
  if (e.dataTransfer.files.length) {
    entradaArchivo.files = e.dataTransfer.files;
    mostrarArchivo();
  }
});

$("formulario").addEventListener("submit", async (e) => {
  e.preventDefault();
  const error = $("error-formulario");
  error.textContent = "";
  const datos = new FormData(e.target);
  if (fuente === "archivo") {
    datos.delete("enlace");
    if (!entradaArchivo.files.length) return (error.textContent = "Elige un archivo de audio o video.");
  } else {
    datos.delete("archivo");
    if (!$("enlace").value.trim()) return (error.textContent = "Pega un enlace.");
  }
  if (!datos.getAll("formatos").length) return (error.textContent = "Elige al menos un formato.");

  const boton = $("enviar");
  boton.disabled = true;
  boton.textContent = fuente === "archivo" ? "Subiendo…" : "Enviando…";
  try {
    const r = await fetch("/api/trabajos", { method: "POST", body: datos });
    const cuerpo = await r.json();
    if (!r.ok) throw new Error(cuerpo.detail || "No se pudo crear el trabajo.");
    trabajos.set(cuerpo.id, { nombre: cuerpo.nombre, estado: "en_cola", segmentos: [], progreso: 0, mensaje: "En cola…" });
    seguir(cuerpo.id);
    abrir(cuerpo.id);
    e.target.reset();
    mostrarArchivo();
  } catch (err) {
    error.textContent = err.message;
  } finally {
    boton.disabled = false;
    boton.textContent = "Transcribir";
  }
});

// --- Seguimiento por SSE ------------------------------------------------------------
function seguir(id) {
  const t = trabajos.get(id);
  const fuenteEventos = new EventSource(`/api/trabajos/${id}/eventos`);
  fuenteEventos.onmessage = (m) => {
    const e = JSON.parse(m.data);
    if (e.tipo === "estado") {
      t.estado = e.estado;
      t.mensaje = e.estado === "en_cola" && e.posicion > 1 ? `En cola (posición ${e.posicion})` : "Preparando…";
    } else if (e.tipo === "progreso") {
      t.mensaje = e.mensaje;
      t.progreso = progresoTotal(e.etapa, e.progreso);
    } else if (e.tipo === "segmento") {
      t.segmentos.push(e);
      t.progreso = progresoTotal("transcribir", e.progreso);
      if (id === actual) agregarLinea(e, true);
    } else if (e.tipo === "fin") {
      Object.assign(t, { estado: "listo", nombre: e.nombre, resumen: e.resumen, formatos: e.formatos, progreso: 1 });
      fuenteEventos.close();
    } else if (e.tipo === "error") {
      Object.assign(t, { estado: "error", error: e.mensaje });
      fuenteEventos.close();
    }
    pintarHistorial();
    if (id === actual) pintarCabecera();
  };
  fuenteEventos.onerror = () => { if (t.estado === "listo" || t.estado === "error") fuenteEventos.close(); };
}

function progresoTotal(etapa, avance) {
  let base = 0;
  for (const [nombre, peso] of Object.entries(ETAPAS)) {
    if (nombre === etapa) return base + peso * avance;
    base += peso;
  }
  return etapa === "exportar" || etapa === "listo" ? 1 : base;
}

// --- Vista del documento -----------------------------------------------------------
function abrir(id) {
  actual = id;
  $("vacio").classList.add("oculto");
  $("vista").classList.remove("oculto");
  const lista = $("transcripcion");
  lista.replaceChildren();
  trabajos.get(id).segmentos.forEach((s) => agregarLinea(s, false));
  pintarCabecera();
  pintarHistorial();
}

function agregarLinea(s, nueva) {
  const li = document.createElement("li");
  li.className = "linea" + (nueva ? " nueva" : "");
  const marca = document.createElement("button");
  marca.className = "marca-tiempo";
  marca.type = "button";
  marca.textContent = tiempo(s.inicio);
  marca.title = "Copiar la marca de tiempo";
  marca.addEventListener("click", () => navigator.clipboard?.writeText(tiempo(s.inicio)));
  const texto = document.createElement("p");
  texto.className = "texto-linea";
  texto.textContent = s.texto;
  li.append(marca, texto);
  $("transcripcion").append(li);
}

function pintarCabecera() {
  const t = trabajos.get(actual);
  $("titulo-doc").textContent = t.nombre;
  const datos = $("datos");
  datos.replaceChildren();
  const filas = t.resumen
    ? [["Duración", duracion(t.resumen.duracion)], ["Idioma", t.resumen.idioma], ["Proceso", `${t.resumen.proceso} s`],
       ["Velocidad", `${t.resumen.velocidad}× tiempo real`]]
    : [["Estado", t.estado === "error" ? "Error" : "Procesando"]];
  for (const [k, v] of filas) {
    const div = document.createElement("div");
    div.innerHTML = "<dt></dt><dd></dd>";
    div.children[0].textContent = k;
    div.children[1].textContent = v;
    datos.append(div);
  }

  const progreso = $("progreso");
  progreso.classList.toggle("terminado", t.estado === "listo");
  $("barra").style.width = `${Math.round(t.progreso * 100)}%`;
  $("etapa").textContent = t.estado === "error" ? "" : t.mensaje;

  const acciones = $("acciones");
  acciones.replaceChildren();
  if (t.estado === "listo") {
    const copiar = document.createElement("button");
    copiar.className = "boton-secundario";
    copiar.type = "button";
    copiar.textContent = "Copiar texto";
    copiar.addEventListener("click", async () => {
      await navigator.clipboard?.writeText(t.segmentos.map((s) => s.texto).join("\n"));
      copiar.textContent = "Copiado";
      setTimeout(() => (copiar.textContent = "Copiar texto"), 1500);
    });
    acciones.append(copiar);
    for (const f of t.formatos) {
      const a = document.createElement("a");
      a.className = "boton-secundario formato";
      a.href = `/api/trabajos/${actual}/archivos/${f}`;
      a.textContent = `.${f}`;
      a.title = `Descargar ${f.toUpperCase()}`;
      acciones.append(a);
    }
  }

  document.querySelector(".mensaje-error")?.remove();
  if (t.estado === "error") {
    const p = document.createElement("p");
    p.className = "mensaje-error";
    p.textContent = t.error;
    $("vista").append(p);
  }
}

function pintarHistorial() {
  const lista = $("historial");
  if (!trabajos.size) return;
  lista.replaceChildren();
  for (const [id, t] of [...trabajos].reverse()) {
    const li = document.createElement("li");
    const b = document.createElement("button");
    b.type = "button";
    b.className = "item-historial" + (id === actual ? " actual" : "");
    const meta = t.estado === "listo" ? duracion(t.resumen.duracion)
      : t.estado === "error" ? "error" : `${Math.round(t.progreso * 100)} %`;
    b.innerHTML = `<span class="punto ${t.estado}"></span><span class="nombre"></span><span class="meta"></span>`;
    b.children[1].textContent = t.nombre;
    b.children[2].textContent = meta;
    b.addEventListener("click", () => abrir(id));
    li.append(b);
    lista.append(li);
  }
}
