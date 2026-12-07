"use strict";
const S = {token: null, rol: null, nombre: null};
const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

async function api(ruta, op = {}) {
  op.headers = Object.assign({}, op.headers, S.token ? {Authorization: "Bearer " + S.token} : {});
  if (op.json !== undefined) { op.body = JSON.stringify(op.json); op.headers["Content-Type"] = "application/json"; }
  const r = await fetch("/api" + ruta, op);
  const tipo = r.headers.get("Content-Type") || "";
  const datos = tipo.includes("json") ? await r.json() : await r.blob();
  return {ok: r.ok, estado: r.status, datos};
}
const etiqueta = n => `<span class="etq ${n.toLowerCase()}">${esc(n)}</span>`;
const tabla = (cab, filas) => `<table><thead><tr>${cab.map(c => `<th scope="col">${esc(c)}</th>`).join("")}</tr></thead><tbody>${filas.join("")}</tbody></table>`;

function mostrar(id) {
  document.querySelectorAll(".vista").forEach(v => v.hidden = v.id !== id);
  document.querySelectorAll("nav button[data-v]").forEach(b => b.classList.toggle("activo", b.dataset.v === id));
  if (id === "v-bandeja") bandeja();
  if (id === "v-modelo") metricas();
}

$("#f-sesion").addEventListener("submit", async e => {
  e.preventDefault();
  const r = await api("/sesion", {method: "POST", json: {usuario: $("#usuario").value, contrasena: $("#contrasena").value}});
  if (!r.ok) { $("#e-sesion").textContent = r.datos.mensaje; return; }
  Object.assign(S, r.datos);
  $("#v-sesion").hidden = true; $("#menu").hidden = false;
  $("#quien").textContent = `${S.nombre} (${S.rol === "JEFE" ? "rol JEFE" : "rol TÉCNICO"})`;
  document.querySelectorAll("nav [data-rol]").forEach(b => b.hidden = b.dataset.rol !== S.rol);
  await formularioTicket(); mostrar("v-ticket");
});
$("#salir").addEventListener("click", () => location.reload());
document.querySelectorAll("nav button[data-v]").forEach(b => b.addEventListener("click", () => mostrar(b.dataset.v)));

const CAMPOS = [["area","Área solicitante"],["sistema","Sistema afectado"],["asunto_limpio","Asunto"],["tipo_equipo","Tipo de equipo"],
  ["procesador","Procesador"],["condicion","Condición del equipo"],["canal","Canal de reporte"],["alcance_usuarios","Alcance de usuarios"],
  ["impacto","Impacto"],["urgencia","Urgencia"]];
async function formularioTicket() {
  const r = await api("/catalogos"); const c = r.datos;
  const ahora = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16);
  $("#f-ticket").innerHTML = CAMPOS.map(([k, t]) => `<div class="${k === "asunto_limpio" ? "ancho" : ""}"><label for="c-${k}">${t}</label>
    <select id="c-${k}" name="${k}" required><option value="">Seleccione…</option>${c[k].map(v => `<option>${esc(v)}</option>`).join("")}</select></div>`).join("")
    + `<div><label for="c-fecha">Fecha y hora de registro</label><input id="c-fecha" name="fecha_registro" type="datetime-local" value="${ahora}" required></div>
       <div class="ancho"><button type="submit">Registrar y predecir</button></div>`;
}
$("#f-ticket").addEventListener("submit", async e => {
  e.preventDefault();
  const d = Object.fromEntries(new FormData(e.target)); d.fecha_registro = d.fecha_registro.replace("T", " ");
  const r = await api("/tickets", {method: "POST", json: d});
  if (!r.ok) { $("#r-ticket").innerHTML = `<p class="error" role="alert">${esc(r.datos.mensaje)}</p>`; return; }
  const x = r.datos, p = x.probabilidades;
  $("#r-ticket").innerHTML = `<div class="resultado"><div><div class="nota">Ticket ${esc(x.id_ticket)} · versión del modelo v${x.version}</div>
     <div class="nivel">Nivel previsto: ${etiqueta(x.nivel)}</div>${x.alerta ? '<p class="error">⚠ Riesgo alto: atender primero</p>' : ""}</div>
     <div class="barras" aria-label="Probabilidades por nivel">${["Alto","Medio","Bajo"].map(n => `<div><span style="width:4.5rem">${n}</span>
     <span class="b" style="width:${p[n] * 2}px"></span><strong>${p[n].toFixed(1)} %</strong></div>`).join("")}</div></div>
     <p class="nota">Variables derivadas: ${Object.entries(x.entrada).filter(([k]) => !CAMPOS.some(c => c[0] === k)).map(([k, v]) => `${k} = ${esc(v)}`).join(" · ")}</p>
     ${x.categorias_no_vistas.length ? `<p class="nota">Valores no vistos en el entrenamiento: ${esc(x.categorias_no_vistas.join(", "))}</p>` : ""}`;
});

async function bandeja() {
  const r = await api("/bandeja");
  $("#t-bandeja").innerHTML = r.datos.length ? tabla(["Ticket","Registro","Área","Sistema","Asunto","Nivel","P(Alto)","Aviso","Cierre (CU-09)"],
    r.datos.map(t => `<tr><td>${esc(t.id_ticket)}</td><td>${esc(t.fecha_registro)}</td><td>${esc(t.area)}</td><td>${esc(t.sistema)}</td>
      <td>${esc(t.asunto_limpio)}</td><td>${t.nivel_predicho ? etiqueta(t.nivel_predicho) : "—"}</td>
      <td class="num">${t.p_alto == null ? "—" : t.p_alto.toFixed(1) + " %"}</td><td>${esc(t.etiqueta)}</td>
      <td class="cierre"><select aria-label="Nivel registrado de ${esc(t.id_ticket)}" data-id="${esc(t.id_ticket)}"><option value="">Nivel…</option>
      <option>Alto</option><option>Medio</option><option>Bajo</option></select><button class="cerrar" data-id="${esc(t.id_ticket)}">Cerrar</button></td></tr>`))
    : "<p>No hay tickets pendientes.</p>";
  document.querySelectorAll("button.cerrar").forEach(b => b.addEventListener("click", async () => {
    const nivel = document.querySelector(`select[data-id="${b.dataset.id}"]`).value;
    const r2 = await api(`/tickets/${encodeURIComponent(b.dataset.id)}/cerrar`, {method: "POST", json: {nivel_registrado: nivel}});
    await bandeja();
    $("#t-bandeja").insertAdjacentHTML("afterbegin", `<p class="${r2.ok ? "ok" : "error"}" role="status">${esc(r2.datos.mensaje)}</p>`);
  }));
}

$("#f-cargar").addEventListener("submit", async e => {
  e.preventDefault(); const fd = new FormData(); fd.append("archivo", $("#archivo").files[0]);
  $("#r-cargar").innerHTML = "<p>Validando…</p>";
  const r = await api("/cargar", {method: "POST", body: fd}), d = r.datos;
  $("#r-cargar").innerHTML = `<p class="${d.valido ? "ok" : "error"}">${esc(d.mensaje)}</p>` +
    (d.valores_fuera_dominio && d.valores_fuera_dominio.length ? tabla(["Fila","Columna","Valor"], d.valores_fuera_dominio.map(v => `<tr><td>${v[0]}</td><td>${esc(v[1])}</td><td>${esc(v[2])}</td></tr>`)) : "");
});

$("#f-perfil").addEventListener("submit", async e => {
  e.preventDefault();
  const r = await api(`/perfil?desde=${$("#p-desde").value}&hasta=${$("#p-hasta").value}&dimension=${$("#p-dim").value}`);
  if (!r.ok) { $("#r-perfil").innerHTML = `<p class="error">${esc(r.datos.mensaje)}</p>`; return; }
  $("#r-perfil").innerHTML = tabla(["Grupo","Tickets","% nivel Alto"], r.datos.map(f => `<tr><td>${esc(f.grupo)}</td><td class="num">${f.tickets}</td><td class="num">${f.pct_alto.toFixed(1)}</td></tr>`));
});

async function metricas() {
  const r = await api("/metricas");
  $("#r-modelo").innerHTML = r.datos.length ? tabla(["Versión","Fecha","α","Estado","Exactitud","F1-macro","Sens. Alto","Log-loss","Cumple RNF-01"],
    r.datos.map(m => `<tr><td>v${m.id_version}</td><td>${esc(m.fecha_entrenamiento)}</td><td class="num">${m.alpha}</td><td>${esc(m.estado)}</td>
      <td class="num">${m.exactitud.toFixed(4)}</td><td class="num">${m.f1_macro.toFixed(4)}</td><td class="num">${m.sensibilidad_alto.toFixed(4)}</td>
      <td class="num">${m.log_loss.toFixed(4)}</td><td>${m.cumple_rnf01 ? "Sí" : "No"}</td></tr>`)) : "<p>Aún no hay versiones entrenadas.</p>";
}
$("#b-entrenar").addEventListener("click", async () => {
  $("#r-modelo").innerHTML = "<p>Entrenando…</p>";
  const r = await api("/reentrenar", {method: "POST"});
  if (!r.ok) { $("#r-modelo").innerHTML = `<p class="error">${esc(r.datos.mensaje)}</p>`; return; }
  await metricas();
  $("#r-modelo").insertAdjacentHTML("afterbegin", `<p class="ok">Versión v${r.datos.id_version} entrenada con α = ${r.datos.alpha}: ${esc(r.datos.estado)}</p>`);
});

$("#f-traza").addEventListener("submit", async e => {
  e.preventDefault();
  const r = await api("/trazabilidad/" + encodeURIComponent($("#t-id").value.trim()));
  if (!r.ok) { $("#r-traza").innerHTML = `<p class="error">${esc(r.datos.mensaje)}</p>`; return; }
  $("#r-traza").innerHTML = tabla(["Fecha y hora","Usuario","Versión","Nivel","P(Alto)","Entrada (20 variables)"], r.datos.map(a =>
    `<tr><td>${esc(a.fecha_hora)}</td><td>${esc(a.nombre)}</td><td>v${a.version}</td><td>${etiqueta(a.resultado.nivel)}</td>
     <td class="num">${a.resultado.probabilidades.Alto.toFixed(1)} %</td><td class="nota">${esc(Object.entries(a.entrada).map(([k, v]) => k + "=" + v).join("; "))}</td></tr>`));
});
$("#f-exp").addEventListener("submit", async e => {
  e.preventDefault();
  const r = await api(`/reportes/predicciones?desde=${$("#x-desde").value || "2000-01-01"}&hasta=${$("#x-hasta").value || "2100-12-31"}`);
  const a = document.createElement("a"); a.href = URL.createObjectURL(r.datos); a.download = "predicciones.xlsx"; a.click();
});
