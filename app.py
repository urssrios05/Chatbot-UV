
# app.py
# Chatbot Tutor Universitario (CTU) - Universidad Veracruzana
# Version corregida: prompt con inyeccion de contexto y filtro por similitud.
 
import json
import time
import logging
import unicodedata
 
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
 
from llama_index.core import StorageContext, load_index_from_storage, Settings
from llama_index.core.prompts import PromptTemplate
from llama_index.core.postprocessor import SimilarityPostprocessor
from llama_index.llms.ollama import Ollama
from llama_index.embeddings.ollama import OllamaEmbedding
 
# ==============================
# CONFIGURACION
# ==============================
# Todos los parametros que afectan los resultados viven aqui, para poder
# reportarlos en el capitulo de metodologia y reproducir el experimento.
 
CONFIG = {
    "llm_model": "llama3:8b",          # version explicita, no "latest"
    "embed_model": "nomic-embed-text", # debe coincidir con el usado al indexar
    "ollama_base_url": "http://localhost:11434",
    "request_timeout": 180.0,
    "temperature": 0.1,                # baja: queremos fidelidad, no creatividad
    "similarity_top_k": 4,
    "similarity_cutoff": 0.35,         # umbral para decidir si la pregunta es del dominio
    "response_mode": "compact",
    "storage_dir": "storage",
}
 
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)
log = logging.getLogger("ctu")
 
Settings.llm = Ollama(
    model=CONFIG["llm_model"],
    request_timeout=CONFIG["request_timeout"],
    base_url=CONFIG["ollama_base_url"],
    temperature=CONFIG["temperature"],
)
Settings.embed_model = OllamaEmbedding(
    model_name=CONFIG["embed_model"],
    base_url=CONFIG["ollama_base_url"],
)
 
# ==============================
# PLANTILLAS DE PROMPT
# ==============================
# CORRECCION PRINCIPAL: la plantilla ahora incluye {context_str} y {query_str}.
# Sin esos marcadores, LlamaIndex nunca inyecta ni los fragmentos recuperados
# ni la pregunta del usuario, y el modelo responde sin fundamento documental.
 
UV_QA_TEMPLATE = PromptTemplate(
    "Eres el Asistente Virtual Oficial de la Universidad Veracruzana (UV).\n"
    "Tu funcion es orientar a estudiantes y aspirantes sobre tramites, normativa\n"
    "y servicios universitarios, apoyandote unicamente en documentos oficiales.\n"
    "\n"
    "REGLAS:\n"
    "1. Responde SIEMPRE en espanol, con tono formal y claro.\n"
    "2. Usa EXCLUSIVAMENTE la informacion del contexto. No uses conocimiento previo.\n"
    "3. Si el contexto no contiene la respuesta, di exactamente:\n"
    "   'No encuentro esa informacion en los documentos oficiales de la UV que tengo disponibles.'\n"
    "4. Cuando cites una disposicion normativa, menciona el articulo o apartado si aparece.\n"
    "5. No inventes fechas, montos, plazos, numeros de articulo ni enlaces.\n"
    "6. Se conciso: responde en un maximo de 200 palabras salvo que la pregunta exija detalle.\n"
    "7. Si el fragmento indica 'Fundamento: Estatuto...' o 'Ley...', cita esa norma.\n"
    "   Si indica 'fuente elaborada por el autor', presenta la informacion como\n"
    "   orientacion institucional, no como disposicion normativa.\n"
    "\n"
    "CONTEXTO (fragmentos de documentos oficiales de la UV):\n"
    "---------------------\n"
    "{context_str}\n"
    "---------------------\n"
    "\n"
    "Pregunta del estudiante: {query_str}\n"
    "Respuesta: "
)
 
UV_REFINE_TEMPLATE = PromptTemplate(
    "Eres el Asistente Virtual Oficial de la Universidad Veracruzana (UV).\n"
    "Tienes una respuesta preliminar y fragmentos adicionales de documentos oficiales.\n"
    "\n"
    "Pregunta original: {query_str}\n"
    "Respuesta preliminar: {existing_answer}\n"
    "\n"
    "Contexto adicional:\n"
    "---------------------\n"
    "{context_msg}\n"
    "---------------------\n"
    "\n"
    "Si el contexto adicional aporta informacion util, mejora la respuesta.\n"
    "Si no aporta nada, repite la respuesta preliminar sin cambios.\n"
    "Responde en espanol, sin usar conocimiento externo a los documentos.\n"
    "Respuesta mejorada: "
)
 
# ==============================
# FLASK
# ==============================
app = Flask(__name__)
CORS(app)
 
 
def load_query_engine():
    """Carga el indice vectorial persistido y arma el motor de consulta."""
    storage_context = StorageContext.from_defaults(
        persist_dir=CONFIG["storage_dir"]
    )
    index = load_index_from_storage(storage_context)
 
    return index.as_query_engine(
        similarity_top_k=CONFIG["similarity_top_k"],
        response_mode=CONFIG["response_mode"],
        # Las plantillas se pasan aqui de forma explicita. Asignarlas a
        # Settings.text_qa_template no garantiza que el motor las use.
        text_qa_template=UV_QA_TEMPLATE,
        refine_template=UV_REFINE_TEMPLATE,
        # Descarta fragmentos poco parecidos a la pregunta. Si no queda
        # ninguno, la consulta se considera fuera del dominio institucional.
        node_postprocessors=[
            SimilarityPostprocessor(
                similarity_cutoff=CONFIG["similarity_cutoff"]
            )
        ],
        use_async=False,
    )
 
 
QUERY_ENGINE = load_query_engine()
log.info("Indice cargado. Modelo=%s, embeddings=%s",
         CONFIG["llm_model"], CONFIG["embed_model"])
 
# ==============================
# UTILIDADES
# ==============================
 
GREETINGS = {
    "hola", "buenas", "buenos dias", "buenas tardes", "buenas noches",
    "hello", "hey", "que tal", "saludos", "hi", "buen dia",
}
 
GREETING_REPLY = (
    "Hola. Soy el Asistente Virtual de la Universidad Veracruzana. "
    "Puedo ayudarte con informacion sobre tramites, becas, normativa, "
    "servicios escolares y plataformas institucionales. Que necesitas consultar?"
)
 
OUT_OF_SCOPE_REPLY = (
    "No encuentro esa informacion en los documentos oficiales de la UV "
    "que tengo disponibles. Puedo ayudarte con tramites, becas, normativa "
    "academica, servicios escolares y plataformas como MiUV o Eminus."
)
 
 
def normalize(text: str) -> str:
    """Minusculas y sin acentos, para comparaciones robustas."""
    text = text.lower().strip()
    text = unicodedata.normalize("NFD", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return text
 
 
def is_greeting(message: str) -> bool:
    """Detecta saludos aunque vengan con signos o texto adicional corto."""
    clean = normalize(message).strip("!?.,¿¡ ")
    if clean in GREETINGS:
        return True
    # "hola, buenos dias" o "hola!" tambien cuentan
    return any(clean.startswith(g) for g in GREETINGS) and len(clean.split()) <= 4
 
 
def extract_sources(response) -> list:
    """
    Devuelve la trazabilidad documental de la respuesta.
    Sirve para mostrarla al usuario y, sobre todo, para evaluar el sistema:
    permite verificar si el fragmento correcto fue recuperado.
    """
    sources = []
    for node in getattr(response, "source_nodes", []) or []:
        meta = node.node.metadata or {}
        sources.append({
            "archivo": meta.get("file_name", "desconocido"),
            "tipo_fuente": meta.get("tipo_fuente", "sin_clasificar"),
            "pagina": meta.get("page_label"),
            "score": round(float(node.score), 4) if node.score is not None else None,
        })
    return sources
 
 
# ==============================
# RUTAS
# ==============================
 
@app.route("/")
def home():
    return render_template("index.html")
 
 
@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True, silent=True) or {}
    user_message = (data.get("message") or "").strip()
 
    if not user_message:
        return jsonify({"reply": "Escribe una pregunta para poder ayudarte."})
 
    if is_greeting(user_message):
        return jsonify({"reply": GREETING_REPLY, "sources": []})
 
    try:
        t0 = time.perf_counter()
        # Se envia el texto original, no en minusculas: los embeddings
        # conservan mejor el sentido con la capitalizacion intacta.
        response = QUERY_ENGINE.query(user_message)
        elapsed = time.perf_counter() - t0
 
        sources = extract_sources(response)
 
        # Sin fragmentos por encima del umbral -> fuera del dominio o sin cobertura.
        # Esto sustituye al filtro de palabras clave: la decision la toma el
        # indice, no una lista fija de terminos.
        if not sources:
            log.info("SIN_CONTEXTO | %.2fs | %s", elapsed, user_message)
            return jsonify({"reply": OUT_OF_SCOPE_REPLY, "sources": []})
 
        reply = (str(response.response) if response.response else "").strip()
        if not reply:
            reply = OUT_OF_SCOPE_REPLY
 
        log.info("OK | %.2fs | top_score=%s | %s",
                 elapsed, sources[0]["score"], user_message)
 
        return jsonify({
            "reply": reply,
            "sources": sources,
            "latencia_s": round(elapsed, 2),
        })
 
    except Exception as e:
        log.exception("Error al procesar la consulta")
        return jsonify({
            "reply": "Ocurrio un error al procesar tu consulta. Intenta de nuevo."
        }), 500
 
 
@app.route("/config", methods=["GET"])
def show_config():
    """Expone los parametros de ejecucion. Util para documentar en la tesis."""
    return jsonify(CONFIG)
 
 
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
 