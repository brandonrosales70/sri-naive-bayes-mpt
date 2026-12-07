"""Clases de control: coordinan los casos de uso CU-01 a CU-08 (Capítulo 5, apartado 5.3)."""
import hashlib, json, logging, shutil
from datetime import datetime
import joblib
import pandas as pd
from ai.variables import ENTRADAS, NOMINALES, CONTADORES, OBJETIVO, CLASES, UMBRAL_ALERTA
from ai.m1_validacion import ValidadorRegistro
from ai.m2_preprocesamiento import Codificador, variables_calendario, contadores
from ai.m3_modelo import ModeloNBCategorico
from ai.m4_evaluacion import Evaluador, Metricas
from .m5_auditoria import RegistroAuditoria

log = logging.getLogger("sri")


def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class ErrorValidacion(Exception):
    def __init__(self, detalle, codigo=422):
        super().__init__(str(detalle)); self.detalle = detalle; self.codigo = codigo


class ServicioRegistro:
    """CU-01 Cargar y validar el registro histórico; CU-02 Consultar el perfil histórico."""

    def __init__(self, con, cfg):
        self.con, self.cfg = con, cfg
        self.validador = ValidadorRegistro(cfg.DOMINIOS)

    def cargar(self, ruta_temporal, nombre, id_usuario):
        if not nombre.lower().endswith((".xlsx", ".csv")):
            raise ErrorValidacion({"mensaje": "Formato no admitido: use .xlsx o .csv"})
        df = self.validador.leer(ruta_temporal)
        r = self.validador.validar(df)
        sha = hashlib.sha256(open(ruta_temporal, "rb").read()).hexdigest()
        destino = self.cfg.REGISTROS / f"{datetime.now():%Y%m%d_%H%M%S}_{nombre}"
        cur = self.con.execute("INSERT INTO carga_registro (fecha_hora, id_usuario, archivo, hash_sha256, n_registros, valido, observaciones) "
                               "VALUES (?,?,?,?,?,?,?)", (ahora(), id_usuario, str(destino), sha, len(df), int(r.es_valido()),
                                                          json.dumps(r.a_dict(), ensure_ascii=False)))
        id_carga = cur.lastrowid
        if r.es_valido():
            shutil.copy(ruta_temporal, destino)
            self._importar(df, id_carga)
        self.con.commit()
        log.info("CU-01 carga id=%s archivo=%s registros=%s valido=%s sha256=%s", id_carga, nombre, len(df), r.es_valido(), sha[:12])
        return id_carga, r

    def _importar(self, df, id_carga):
        d = df.copy(); d["fecha_registro"] = pd.to_datetime(d["fecha_registro"]).dt.strftime("%Y-%m-%d %H:%M:%S")
        self.con.execute("DELETE FROM incidente_historico")
        self.con.executemany("INSERT INTO incidente_historico VALUES (?,?,?,?,?,?,?,?,?)",
                             [(r.id_incidente, id_carga, r.fecha_registro, r.area, r.sistema, r.tipo_incidente,
                               r.franja_horaria, r.nivel_riesgo, r.conjunto) for r in d.itertuples()])
        self.con.executemany("INSERT OR REPLACE INTO asunto VALUES (?,?)",
                             d[["asunto_limpio", "tipo_incidente"]].drop_duplicates().itertuples(index=False))
        fer = pd.to_datetime(df.loc[df["feriado"].astype(str) == "1", "fecha_registro"]).dt.strftime("%Y-%m-%d").unique()
        self.con.executemany("INSERT OR IGNORE INTO feriado VALUES (?)", [(f,) for f in fer])

    def ultima_carga_valida(self):
        return self.con.execute("SELECT * FROM carga_registro WHERE valido = 1 ORDER BY id_carga DESC LIMIT 1").fetchone()

    def perfil(self, desde, hasta, dimension):
        if dimension not in ("area", "sistema", "franja_horaria"):
            raise ErrorValidacion({"mensaje": "Dimensión no válida: use area, sistema o franja_horaria"})
        filas = self.con.execute(
            f"SELECT {dimension} AS grupo, COUNT(*) AS tickets, ROUND(100.0*SUM(nivel_riesgo='Alto')/COUNT(*),1) AS pct_alto "
            f"FROM incidente_historico WHERE substr(fecha_registro,1,10) BETWEEN ? AND ? GROUP BY {dimension} ORDER BY tickets DESC",
            (desde, hasta)).fetchall()
        return [dict(f) for f in filas]


class ServicioModelo:
    """CU-03 Entrenar y activar el modelo; CU-06 Consultar las métricas."""

    def __init__(self, con, cfg):
        self.con, self.cfg = con, cfg
        self.evaluador = Evaluador()
        self._cache = None

    def entrenar(self, id_usuario):
        carga = ServicioRegistro(self.con, self.cfg).ultima_carga_valida()
        if carga is None:
            raise ErrorValidacion({"mensaje": "No existe un registro validado (CU-01)"}, 409)
        df = pd.read_excel(carga["archivo"], sheet_name="vista_modelado") if carga["archivo"].endswith(".xlsx") else pd.read_csv(carga["archivo"])
        d_ent, d_val, d_pru = (df[df.conjunto == c].reset_index(drop=True) for c in ("entrenamiento", "validacion", "prueba"))
        alpha, f1v, traza = self.evaluador.seleccionar_alpha(d_ent, d_val)
        d_final = pd.concat([d_ent, d_val], ignore_index=True)
        cod = Codificador().ajustar(d_final)
        modelo = ModeloNBCategorico(alpha, cod.n_categorias).entrenar(cod.transformar(d_final), d_final[OBJETIVO])
        met = self.evaluador.evaluar(modelo, cod, d_pru); met.f1_validacion = round(f1v, 4)
        cur = self.con.execute("INSERT INTO version_modelo (id_carga, fecha_entrenamiento, alpha, estado, ruta_archivo, id_usuario) "
                               "VALUES (?,?,?,?,?,?)", (carga["id_carga"], ahora(), alpha, "CANDIDATA", "", id_usuario))
        v = cur.lastrowid
        ruta = self.cfg.MODELOS / f"modelo_v{v}.joblib"
        joblib.dump({"codificador": cod, "modelo": modelo, "id_version": v, "alpha": alpha}, ruta)
        detalle = met.a_dict(); detalle["traza_alpha"] = traza
        detalle["n"] = {"entrenamiento": len(d_ent), "validacion": len(d_val), "prueba": len(d_pru)}
        self.con.execute("INSERT INTO metricas VALUES (?,?,?,?,?,?,?)", (v, met.exactitud, met.f1_macro, met.sensibilidad["Alto"],
                                                                     met.log_loss, met.f1_validacion, json.dumps(detalle, ensure_ascii=False)))
        if met.cumple_rnf01():
            self.con.execute("UPDATE version_modelo SET estado='RETIRADA' WHERE estado='ACTIVA'")
            estado = "ACTIVA"
        else:
            estado = "RECHAZADA"
        self.con.execute("UPDATE version_modelo SET estado=?, ruta_archivo=? WHERE id_version=?", (estado, str(ruta), v))
        self.con.commit(); self._cache = None
        log.info("CU-03 version=%s alpha=%s f1_val=%.4f f1_prueba=%.4f sens_alto=%.4f logloss=%.4f estado=%s",
                 v, alpha, f1v, met.f1_macro, met.sensibilidad["Alto"], met.log_loss, estado)
        return {"id_version": v, "alpha": alpha, "estado": estado, "metricas": detalle}

    def activa(self):
        fila = self.con.execute("SELECT * FROM version_modelo WHERE estado='ACTIVA'").fetchone()
        if fila is None:
            return None
        if self._cache is None or self._cache["id_version"] != fila["id_version"]:
            self._cache = joblib.load(fila["ruta_archivo"])
        return self._cache

    def metricas(self, id_version=None):
        q = ("SELECT v.id_version, v.fecha_entrenamiento, v.alpha, v.estado, m.* FROM version_modelo v JOIN metricas m USING(id_version) "
             + ("WHERE v.id_version=?" if id_version else "ORDER BY v.id_version DESC"))
        filas = self.con.execute(q, (id_version,) if id_version else ()).fetchall()
        out = []
        for f in filas:
            d = dict(f); d["detalle"] = json.loads(d.pop("detalle_json")); d["cumple_rnf01"] = Metricas(
                d["exactitud"], d["f1_macro"], d["detalle"]["sensibilidad"], d["detalle"]["precision"], d["log_loss"],
                d["detalle"]["matriz_confusion"]).cumple_rnf01()
            out.append(d)
        return out


class ServicioPrediccion:
    """CU-04 Predecir el nivel de riesgo; CU-05 Bandeja priorizada; CU-07 Exportar; CU-08 Trazabilidad."""

    CAMPOS_TICKET = ["tipo_equipo", "procesador", "condicion", "sistema", "area", "canal",
                     "alcance_usuarios", "impacto", "urgencia", "asunto_limpio"]

    def __init__(self, con, cfg, servicio_modelo):
        self.con, self.cfg, self.sm = con, cfg, servicio_modelo
        self.auditoria = RegistroAuditoria(con)

    def dominios(self):
        """Catálogos vigentes: dominios.json más los asuntos importados del registro histórico."""
        dom = {k: set(map(str, v)) for k, v in json.loads(open(self.cfg.DOMINIOS, encoding="utf-8").read()).items()}
        dom["asunto_limpio"] = {r[0] for r in self.con.execute("SELECT asunto_limpio FROM asunto")}
        return dom

    def _validar_campos(self, datos, campos):
        faltan = [c for c in campos if c not in datos or str(datos[c]).strip() == ""]
        if faltan:
            raise ErrorValidacion({"mensaje": "Falta el campo obligatorio: " + ", ".join(faltan), "campos": faltan})
        dom = self.dominios()
        fuera = [c for c in campos if c in dom and str(datos[c]) not in dom[c]]
        if fuera:
            raise ErrorValidacion({"mensaje": "Valor fuera del catálogo en: " + ", ".join(f"{c}={datos[c]}" for c in fuera), "campos": fuera})
        for c in CONTADORES:
            if c in campos:
                try:
                    if int(datos[c]) < 0 or float(datos[c]) % 1:
                        raise ValueError
                except (TypeError, ValueError):
                    raise ErrorValidacion({"mensaje": f"El campo {c} debe ser un entero mayor o igual que 0", "campos": [c]})

    def derivar(self, datos):
        """Construye las 20 variables a partir del ticket registrado (fecha, catálogos e historial)."""
        fer = {r[0] for r in self.con.execute("SELECT fecha FROM feriado")}
        x = {c: str(datos[c]) for c in self.CAMPOS_TICKET}
        x.update(variables_calendario(datos["fecha_registro"], fer))
        fila = self.con.execute("SELECT tipo_incidente FROM asunto WHERE asunto_limpio=?", (x["asunto_limpio"],)).fetchone()
        x.update(contadores(self.con, datos["fecha_registro"], x["area"], x["sistema"], fila[0] if fila else None))
        return {k: x[k] for k in ENTRADAS}

    def predecir(self, entrada, id_usuario, id_ticket=None):
        """RF-03, RF-05, RF-06 y RF-10."""
        self._validar_campos(entrada, ENTRADAS)
        act = self.sm.activa()
        if act is None:
            raise ErrorValidacion({"mensaje": "No existe una versión ACTIVA del modelo"}, 409)
        df = pd.DataFrame([{k: entrada[k] for k in ENTRADAS}])
        df[NOMINALES] = df[NOMINALES].astype(str); df[CONTADORES] = df[CONTADORES].astype(int)
        cod, mod = act["codificador"], act["modelo"]
        x = cod.transformar(df)
        p = mod.predecir_proba(x)[0]
        nivel = CLASES[int(p.argmax())]
        res = {"nivel": nivel, "probabilidades": {c: round(float(v) * 100, 1) for c, v in zip(CLASES, p)},
               "alerta": bool(p[0] >= UMBRAL_ALERTA), "version": act["id_version"],
               "categorias_no_vistas": cod.no_vistas(df), "vector": x[0].tolist()}
        fh = ahora()
        cur = self.con.execute("INSERT INTO prediccion (id_ticket, id_version, id_usuario, fecha_hora, nivel_predicho, p_alto, p_medio, p_bajo, alerta) "
                               "VALUES (?,?,?,?,?,?,?,?,?)", (id_ticket, act["id_version"], id_usuario, fh, nivel,
                                                              float(p[0]), float(p[1]), float(p[2]), int(res["alerta"])))
        self.auditoria.registrar(cur.lastrowid, fh, id_usuario, {k: entrada[k] for k in ENTRADAS}, res, act["id_version"])
        self.con.commit()
        log.info("CU-04 ticket=%s usuario=%s version=%s entrada=%s vector=%s salida=%s P(Alto)=%.4f",
                 id_ticket, id_usuario, act["id_version"], json.dumps({k: entrada[k] for k in ENTRADAS}, ensure_ascii=False),
                 res["vector"], nivel, p[0])
        return res

    def registrar_ticket(self, datos, id_usuario):
        if self.sm.activa() is None:  # corrección de P-04.1: sin versión ACTIVA no se registra ni se valida contra catálogos vacíos
            raise ErrorValidacion({"mensaje": "No existe una versión ACTIVA del modelo"}, 409)
        self._validar_campos(datos, self.CAMPOS_TICKET + ["fecha_registro"])
        try:
            fecha = pd.Timestamp(datos["fecha_registro"]).strftime("%Y-%m-%d %H:%M:%S")
        except ValueError:
            raise ErrorValidacion({"mensaje": "fecha_registro no es una fecha válida", "campos": ["fecha_registro"]})
        datos = dict(datos, fecha_registro=fecha)
        n = self.con.execute("SELECT COUNT(*) FROM ticket").fetchone()[0] + 1
        id_ticket = f"TK-{n:05d}"
        entrada = self.derivar(datos)
        self.con.execute("INSERT INTO ticket (id_ticket, fecha_registro, id_tecnico, " + ", ".join(self.CAMPOS_TICKET) +
                         ") VALUES (?,?,?," + ",".join("?" * len(self.CAMPOS_TICKET)) + ")",
                         [id_ticket, fecha, id_usuario] + [str(datos[c]) for c in self.CAMPOS_TICKET])
        res = self.predecir(entrada, id_usuario, id_ticket)
        return dict(res, id_ticket=id_ticket, entrada=entrada)

    def cerrar_ticket(self, id_ticket, nivel_registrado, id_usuario):
        if nivel_registrado not in CLASES:
            raise ErrorValidacion({"mensaje": "nivel_registrado debe ser Alto, Medio o Bajo"})
        n = self.con.execute("UPDATE ticket SET estado='CERRADO', nivel_registrado=?, fecha_cierre=? WHERE id_ticket=? AND estado='ABIERTO'",
                             (nivel_registrado, ahora(), id_ticket)).rowcount
        self.con.commit()
        if not n:
            raise ErrorValidacion({"mensaje": "El ticket no existe o ya está cerrado"}, 404)
        log.info("CU-09 cierre ticket=%s nivel_registrado=%s usuario=%s", id_ticket, nivel_registrado, id_usuario)

    def bandeja(self, id_usuario):
        filas = self.con.execute(
            "SELECT t.id_ticket, t.fecha_registro, t.area, t.sistema, t.asunto_limpio, p.nivel_predicho, p.p_alto, p.alerta "
            "FROM ticket t LEFT JOIN prediccion p ON p.id_prediccion = (SELECT MAX(id_prediccion) FROM prediccion WHERE id_ticket = t.id_ticket) "
            "WHERE t.id_tecnico = ? AND t.estado = 'ABIERTO' "
            "ORDER BY p.p_alto IS NULL, p.p_alto DESC, t.fecha_registro", (id_usuario,)).fetchall()
        return [dict(f, p_alto=None if f["p_alto"] is None else round(f["p_alto"] * 100, 1),
                     etiqueta="Riesgo alto" if f["alerta"] else ("Sin predicción" if f["p_alto"] is None else "")) for f in filas]
