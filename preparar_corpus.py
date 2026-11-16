
# preparar_corpus.py
# Conversion y depuracion del corpus del Chatbot Tutor Universitario (CTU)
# Universidad Veracruzana
#
# Toma uv_faq.json y uv_links.json, aplica las correcciones derivadas de la
# validacion contra la normativa vigente y genera documentos markdown
# indexables, uno por entrada.
#
# Tambien emite REPORTE_VALIDACION.md, que documenta cada cambio con su
# fundamento normativo. Ese reporte es el anexo de validacion del corpus.
#
# Uso:
#   python preparar_corpus.py
#   python preparar_corpus.py --origen ./json --destino ./data
 
import os
import re
import json
import argparse
from datetime import datetime
 
# ==============================================================================
# CORRECCIONES
# ==============================================================================
# Cada entrada corregida registra: el texto nuevo, el fundamento normativo y
# el motivo del cambio. El motivo alimenta el reporte de validacion.
#
# Clasificacion de motivos:
#   ERROR      - la entrada afirmaba algo contrario a la norma
#   IMPRECISO  - la entrada era vaga y la norma si tiene el dato concreto
#   INCOMPLETO - la entrada omitia parte del supuesto normativo
 
CORRECCIONES = {
 
    "calificaciones_uv": {
        "motivo": "ERROR",
        "detalle": "Afirmaba que la escala va de 0 a 10. La norma establece del 1 al 10.",
        "fundamento": "Estatuto de los Alumnos, Art. 71 fr. I",
        "content": (
            "La escala de calificaciones para los alumnos de nivel tecnico y de estudios "
            "profesionales es del 1 al 10, expresada en numeros enteros. La calificacion "
            "minima aprobatoria es 6. Esta escala tambien se aplica a talleres, seminarios, "
            "practicas y laboratorios. Para los estudios de posgrado, la escala se establece "
            "en el Reglamento General de Estudios de Posgrado."
        ),
    },
 
    "permanencia_uv": {
        "motivo": "IMPRECISO",
        "detalle": "Afirmaba que la permanencia maxima es 'un periodo adicional al tiempo "
                   "formal'. Ese criterio no aparece en la normativa.",
        "fundamento": "Estatuto de los Alumnos, Art. 30 y Art. 40 fr. IV",
        "content": (
            "La permanencia es el plazo que la Universidad Veracruzana establece para cursar "
            "un plan de estudios, contado desde el ingreso y concluido con la acreditacion "
            "total del plan. Los tiempos de permanencia minimo, estandar y maximo se "
            "establecen en cada plan de estudios y dependen de los creditos que el alumno "
            "acredite por periodo escolar. Exceder el limite de permanencia establecido en el "
            "plan de estudios es causa de baja definitiva."
        ),
    },
 
    "niveles_uv": {
        "motivo": "INCOMPLETO",
        "detalle": "Omitia los estudios tecnicos y la figura de profesional asociado.",
        "fundamento": "Estatuto de los Alumnos, Art. 6",
        "content": (
            "Los niveles de estudio de educacion formal que ofrece la Universidad Veracruzana "
            "son: estudios tecnicos, que conducen a un titulo de tecnico; estudios "
            "profesionales, que comprenden tecnico superior universitario o profesional "
            "asociado y licenciatura; y estudios de posgrado, que comprenden especializacion, "
            "maestria y doctorado."
        ),
    },
 
    "oportunidades_aprobacion_uv": {
        "motivo": "IMPRECISO",
        "detalle": "No enumeraba los tipos de examen final, que la norma si especifica.",
        "fundamento": "Estatuto de los Alumnos, Art. 60, 61 y 62",
        "content": (
            "Los alumnos pueden presentar los siguientes examenes finales. En primera "
            "inscripcion: ordinario, extraordinario y a titulo de suficiencia. En segunda "
            "inscripcion: ordinario, extraordinario y de ultima oportunidad. Los alumnos que "
            "cursan planes de estudio rigidos tienen ademas el examen de regularizacion en "
            "primera inscripcion. Los alumnos de posgrado solo tienen derecho al examen "
            "ordinario."
        ),
    },
 
    "reprobacion_uv": {
        "motivo": "IMPRECISO",
        "detalle": "No mencionaba los limites de inasistencia ni las causas de baja definitiva.",
        "fundamento": "Estatuto de los Alumnos, Art. 65, 66 y 70",
        "content": (
            "Si un alumno no acredita una experiencia educativa en examen ordinario, puede "
            "presentar el examen extraordinario, para el cual no debe rebasar el 35 por ciento "
            "de inasistencias. Si tampoco lo acredita, puede presentar el examen a titulo de "
            "suficiencia, que requiere no rebasar el 50 por ciento de inasistencias y procede "
            "en un numero no superior al 50 por ciento de las experiencias educativas "
            "inscritas. Reprobar dos o mas experiencias educativas en examen extraordinario de "
            "segunda inscripcion causa baja definitiva del programa educativo, igual que no "
            "acreditar el examen de ultima oportunidad."
        ),
    },
 
    "baja_materia_uv": {
        "motivo": "ERROR",
        "detalle": "Afirmaba que la baja se tramita 'durante los periodos del calendario "
                   "escolar'. La norma fija plazos concretos al inicio del periodo.",
        "fundamento": "Estatuto de los Alumnos, Art. 36 y Art. 37",
        "content": (
            "La baja temporal por experiencia educativa solo esta disponible para alumnos de "
            "planes de estudio flexibles. Debe solicitarse y autorizarse dentro de los primeros "
            "cinco dias habiles a partir del inicio del periodo escolar, y se permite hasta "
            "cinco veces durante la permanencia en el programa educativo. La baja temporal por "
            "periodo escolar se solicita al Secretario de la Facultad durante los primeros "
            "quince dias naturales de iniciado el periodo, procede a partir del segundo periodo "
            "escolar y puede solicitarse hasta por dos ocasiones."
        ),
    },
 
    "constancias_kardex_uv": {
        "motivo": "INCOMPLETO",
        "detalle": "Omitia que la expedicion esta condicionada al pago de aranceles.",
        "fundamento": "Estatuto de los Alumnos, Art. 168 fr. XXIII",
        "content": (
            "Los alumnos tienen derecho a recibir las constancias, certificados de estudio, "
            "titulos, diplomas y grados academicos a que se hagan acreedores, previo "
            "cumplimiento de los requisitos establecidos por la legislacion universitaria y "
            "habiendo cubierto las cuotas arancelarias correspondientes. El tramite se realiza "
            "en la Secretaria de la entidad academica o a traves del sistema institucional MiUV."
        ),
    },
 
    "tutorias_uv": {
        "motivo": "ERROR",
        "detalle": "Presentaba la tutoria como un servicio que el alumno solicita. Es un "
                   "derecho y el tutor lo asigna la entidad academica.",
        "fundamento": "Estatuto de los Alumnos, Art. 168 fr. XIV y XV; Art. 169 fr. V",
        "content": (
            "Recibir tutoria academica durante la permanencia en el programa educativo es un "
            "derecho de los alumnos. La entidad academica asigna un tutor dependiendo de la "
            "disponibilidad de personal academico. El alumno puede solicitar cambio de tutor "
            "hasta por tres ocasiones durante su permanencia, previa autorizacion, y tiene la "
            "obligacion de asistir a las sesiones de tutoria previamente establecidas con el "
            "tutor asignado."
        ),
    },
 
    "servicio_social_inicio_uv": {
        "motivo": "IMPRECISO",
        "detalle": "Referia 'el porcentaje de creditos establecido' sin indicar cual.",
        "fundamento": "Estatuto de los Alumnos, Art. 76 y Art. 77 fr. I",
        "content": (
            "En planes de estudio flexibles, para cursar el servicio social el alumno debe "
            "cumplir como minimo con el 70 por ciento de los creditos del programa educativo; "
            "la Junta Academica puede incrementar ese porcentaje atendiendo al perfil "
            "profesional. En planes de estudio rigidos, el servicio social lo realizan los "
            "pasantes o alumnos regulares de los dos ultimos semestres escolares; no tiene "
            "valor en creditos y es requisito para la titulacion."
        ),
    },
 
    "servicio_social_horas_uv": {
        "motivo": "IMPRECISO",
        "detalle": "Decia 'generalmente contempla', lo que sugiere una practica habitual "
                   "en lugar de un minimo normativo.",
        "fundamento": "Estatuto de los Alumnos, Art. 75 fr. III",
        "content": (
            "La duracion del servicio social no puede ser menor de seis meses ni mayor de un "
            "ano, ni cubrir un tiempo menor de 480 horas. Puede realizarse en uno o dos "
            "periodos escolares continuos."
        ),
    },
 
    "titulacion_opciones_uv": {
        "motivo": "INCOMPLETO",
        "detalle": "Mezclaba las opciones de planes flexibles y rigidos en una sola lista.",
        "fundamento": "Estatuto de los Alumnos, Art. 78 y Art. 87",
        "content": (
            "En planes de estudio flexibles, la experiencia recepcional se acredita por trabajo "
            "escrito bajo la modalidad de tesis, tesina, monografia, reporte o memoria; por "
            "trabajo practico de tipo cientifico, educativo, artistico o tecnico; por promedio "
            "ponderado minimo de 9.00 en ordinario en primera inscripcion; por Examen General "
            "de Conocimientos; o por presentacion de documentos. En planes de estudio rigidos "
            "las modalidades de titulacion son: trabajo recepcional escrito, trabajo practico, "
            "promedio, estudios de posgrado, Examen General de Conocimientos y Examen General "
            "para el Egreso del Ceneval."
        ),
    },
 
    "requisitos_titulacion_uv": {
        "motivo": "INCOMPLETO",
        "detalle": "Omitia el examen profesional y no distinguia entre tipos de plan de estudio.",
        "fundamento": "Estatuto de los Alumnos, Art. 84, 85 y 97",
        "content": (
            "En planes de estudio rigidos, para obtener el titulo se requiere aprobar la "
            "totalidad de las experiencias educativas del plan de estudios, cumplir con el "
            "servicio social y aprobar o exentar el examen profesional. En planes de estudio "
            "flexibles se requiere cubrir el numero de creditos senalado en el plan. Para "
            "presentar el examen profesional se requiere ademas no tener adeudos con la "
            "Universidad Veracruzana y pagar el arancel correspondiente."
        ),
    },
 
    "reporte_profesor_uv": {
        "motivo": "INCOMPLETO",
        "detalle": "No mencionaba la Defensoria de los Derechos Universitarios, instancia "
                   "formal para quejas una vez agotadas las anteriores.",
        "fundamento": "Estatuto de los Alumnos, Art. 59 y Art. 168 fr. IV y V",
        "content": (
            "Los alumnos tienen derecho a presentar quejas o inconformidades ante las "
            "instancias que correspondan y a ser atendidos. Los problemas relacionados con "
            "docentes o experiencias educativas pueden plantearse ante la coordinacion "
            "academica o la Secretaria de la entidad academica. Cuando el alumno considere que "
            "se violentaron los procedimientos establecidos en el Estatuto de los Alumnos, "
            "puede presentar queja ante la Defensoria de los Derechos Universitarios, una vez "
            "agotadas las instancias correspondientes."
        ),
    },
}
 
# Entradas sin respaldo documental en el corpus normativo. No se corrigen:
# describen procedimientos operativos reales pero no regulados por los
# estatutos. Se marcan como fuente elaborada para que el sistema no las
# presente como disposiciones normativas.
SIN_RESPALDO_NORMATIVO = {
    "antiguedad_uv", "reinscripcion_uv", "reinscripcion_en_linea_uv",
    "horario_uv", "calificaciones_uv_consulta", "fuera_fecha_inscripcion_uv",
    "material_apoyo_uv", "correo_institucional_uv", "recuperar_contrasena_miuv",
    "plataformas_digitales_uv", "reporte_fallas_sistema_uv",
    "reposicion_credencial_uv", "problemas_acceso_sistema_uv",
    "servicio_social_opciones_uv",
}
 
# Fundamento de las entradas que se conservan sin cambios.
FUNDAMENTOS_VERIFICADOS = {
    "regiones_uv": "Ley Organica, Art. 12",
    "autonomia_uv": "Ley Organica, Art. 1",
    "areas_academicas_uv": "Estatuto General, Art. 6",
    "calendario_escolar_uv": "Estatuto de los Alumnos, Art. 3",
    "inscripcion_uv": "Estatuto de los Alumnos, Art. 13, 14, 15, 20 y 21",
    "matricula_uv": "Estatuto de los Alumnos, Art. 20",
    "apoyo_economico_uv": "Estatuto de los Alumnos, Art. 139 y 140",
}
 
FUENTE_ELABORADA = "Informacion institucional de referencia (fuente elaborada por el autor)"
 
 
# ==============================================================================
# UTILIDADES
# ==============================================================================
 
def slug(texto: str) -> str:
    """Convierte un identificador en nombre de archivo seguro."""
    s = re.sub(r"[^a-zA-Z0-9_-]+", "-", texto).strip("-").lower()
    return re.sub(r"-{2,}", "-", s)
 
 
def escribir(ruta: str, contenido: str):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(contenido)
 
 
def bloque_faq(clave: str, entrada: dict, content: str, fundamento: str) -> str:
    """
    Documento markdown de una entrada de FAQ.
 
    Las palabras clave se incluyen como preguntas relacionadas: estan escritas
    en forma de consulta, igual que las preguntas reales de los usuarios, lo
    que acerca el vector del documento al vector de la consulta y mejora la
    recuperacion. Es una forma de expansion del lado del documento.
    """
    titulo = entrada.get("title", clave)
    categoria = entrada.get("category", "general")
    keywords = entrada.get("keywords", []) or []
 
    lineas = [
        f"# {titulo}",
        "",
        content.strip(),
        "",
        f"Categoria: {categoria}",
        f"Fundamento: {fundamento}",
    ]
    if keywords:
        lineas += ["", "Preguntas relacionadas: " + "; ".join(keywords) + "."]
    return "\n".join(lineas) + "\n"
 
 
def bloque_enlace(clave: str, entrada: dict) -> str:
    titulo = entrada.get("title", clave)
    url = entrada.get("url", "")
    keywords = entrada.get("keywords", []) or []
 
    lineas = [
        f"# {titulo}",
        "",
        f"Direccion oficial: {url}",
        "",
        f"Este es el enlace institucional de la Universidad Veracruzana para "
        f"consultar informacion sobre {titulo.lower()}.",
        "",
        f"Fundamento: {FUENTE_ELABORADA}",
    ]
    if keywords:
        lineas += ["", "Preguntas relacionadas: " + "; ".join(keywords) + "."]
    return "\n".join(lineas) + "\n"
 
 
# ==============================================================================
# PROCESO
# ==============================================================================
 
def procesar(origen: str, destino: str):
    ruta_faq = os.path.join(origen, "uv_faq.json")
    ruta_links = os.path.join(origen, "uv_links.json")
 
    for r in (ruta_faq, ruta_links):
        if not os.path.exists(r):
            raise SystemExit(f"ERROR: no se encuentra {r}")
 
    # utf-8-sig tolera el BOM que Windows agrega a los JSON.
    with open(ruta_faq, encoding="utf-8-sig") as f:
        faq = json.load(f)
    with open(ruta_links, encoding="utf-8-sig") as f:
        links = json.load(f)
 
    dir_faq = os.path.join(destino, "faq")
    dir_links = os.path.join(destino, "enlaces")
 
    registro = []
 
    for clave, entrada in faq.items():
        original = (entrada.get("content") or "").strip()
 
        if clave in CORRECCIONES:
            c = CORRECCIONES[clave]
            content = c["content"]
            fundamento = c["fundamento"]
            estado = c["motivo"]
            detalle = c["detalle"]
        elif clave in FUNDAMENTOS_VERIFICADOS:
            content = original
            fundamento = FUNDAMENTOS_VERIFICADOS[clave]
            estado = "VERIFICADO"
            detalle = "Contenido coincide con la norma. Sin cambios."
        else:
            content = original
            fundamento = FUENTE_ELABORADA
            estado = "SIN RESPALDO"
            detalle = ("Procedimiento operativo no regulado por los estatutos. "
                       "Se conserva y se marca como fuente elaborada.")
 
        escribir(
            os.path.join(dir_faq, f"faq-{slug(clave)}.md"),
            bloque_faq(clave, entrada, content, fundamento),
        )
 
        registro.append({
            "clave": clave,
            "titulo": entrada.get("title", clave),
            "estado": estado,
            "detalle": detalle,
            "fundamento": fundamento,
            "original": original,
            "corregido": content,
            "cambio": content.strip() != original,
        })
 
    for clave, entrada in links.items():
        escribir(
            os.path.join(dir_links, f"enlace-{slug(clave)}.md"),
            bloque_enlace(clave, entrada),
        )
 
    # El reporte va fuera de data/ para que no se indexe como fuente.
    ruta_reporte = "REPORTE_VALIDACION.md"
    with open(ruta_reporte, "w", encoding="utf-8") as f:
        f.write(reporte(registro, len(links)))
 
    # Resumen en consola
    n_cambios = sum(1 for r in registro if r["cambio"])
    print(f"FAQ procesado:        {len(registro)} entradas -> {dir_faq}")
    print(f"  corregidas:         {n_cambios}")
    print(f"  verificadas:        {sum(1 for r in registro if r['estado'] == 'VERIFICADO')}")
    print(f"  sin respaldo:       {sum(1 for r in registro if r['estado'] == 'SIN RESPALDO')}")
    print(f"Enlaces procesados:   {len(links)} -> {dir_links}")
    print(f"Reporte:              {ruta_reporte}")
 
 
def reporte(registro: list, n_enlaces: int) -> str:
    """Genera el anexo de validacion del corpus."""
    corregidas = [r for r in registro if r["cambio"]]
    verificadas = [r for r in registro if r["estado"] == "VERIFICADO"]
    sin_respaldo = [r for r in registro if r["estado"] == "SIN RESPALDO"]
 
    out = [
        "# Reporte de validacion del corpus de preguntas frecuentes",
        "",
        f"Fecha de validacion: {datetime.now().strftime('%d/%m/%Y')}",
        "",
        "Las entradas del archivo de preguntas frecuentes fueron contrastadas una a una "
        "contra la normativa universitaria vigente incluida en el corpus: Estatuto de los "
        "Alumnos (2008, reformado en 2024), Estatuto General y Ley Organica.",
        "",
        "## Resumen",
        "",
        "| Resultado | Entradas |",
        "|---|---|",
        f"| Corregidas | {len(corregidas)} |",
        f"| Verificadas sin cambios | {len(verificadas)} |",
        f"| Conservadas como fuente elaborada | {len(sin_respaldo)} |",
        f"| **Total de entradas de FAQ** | **{len(registro)}** |",
        f"| Enlaces institucionales | {n_enlaces} |",
        "",
        "## Entradas corregidas",
        "",
        "| Entrada | Tipo | Motivo | Fundamento |",
        "|---|---|---|---|",
    ]
    for r in corregidas:
        out.append(f"| {r['titulo']} | {r['estado']} | {r['detalle']} | {r['fundamento']} |")
 
    out += ["", "## Detalle de los cambios", ""]
    for r in corregidas:
        out += [
            f"### {r['titulo']}",
            "",
            f"**Fundamento:** {r['fundamento']}  ",
            f"**Tipo:** {r['estado']} — {r['detalle']}",
            "",
            "*Redaccion anterior:*",
            "",
            f"> {r['original']}",
            "",
            "*Redaccion corregida:*",
            "",
            f"> {r['corregido']}",
            "",
        ]
 
    out += [
        "## Entradas verificadas sin cambios",
        "",
        "| Entrada | Fundamento |",
        "|---|---|",
    ]
    for r in verificadas:
        out.append(f"| {r['titulo']} | {r['fundamento']} |")
 
    out += [
        "",
        "## Entradas conservadas como fuente elaborada",
        "",
        "Estas entradas describen procedimientos operativos reales de la institucion "
        "(plataformas digitales, tramites administrativos, canales de soporte) que no "
        "estan regulados por los estatutos. Se conservan porque corresponden a las "
        "necesidades expresadas por los estudiantes en el instrumento de campo, pero se "
        "marcan explicitamente como fuente elaborada por el autor y no como disposicion "
        "normativa oficial.",
        "",
        "| Entrada |",
        "|---|",
    ]
    for r in sin_respaldo:
        out.append(f"| {r['titulo']} |")
 
    return "\n".join(out) + "\n"
 
 
if __name__ == "__main__":
    p = argparse.ArgumentParser(description="Prepara el corpus del CTU")
    p.add_argument("--origen", default=".", help="carpeta con los archivos JSON")
    p.add_argument("--destino", default="data", help="carpeta de salida del corpus")
    args = p.parse_args()
    procesar(args.origen, args.destino)
 