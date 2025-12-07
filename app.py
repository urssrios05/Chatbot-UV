# app.py
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS

from llama_index.core import StorageContext, load_index_from_storage, Settings
from llama_index.llms.ollama import Ollama
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.core.prompts import PromptTemplate

# ==============================
# CONFIGURACIÓN LLAMA 3.1
# ==============================
local_llm = Ollama(
    model="llama3:latest",
    request_timeout=180.0,
    base_url="http://localhost:11434"
)

Settings.llm = local_llm
Settings.embed_model = OllamaEmbedding(model_name="llama3:latest")

# ==============================
# INSTRUCCIONES UV
# ==============================
UV_INSTRUCTIONS = """
Eres el Asistente Virtual Oficial de la Universidad Veracruzana (UV).
Responde SIEMPRE en español, de forma clara y formal.

Si el usuario te saluda, debes responder con un saludo amable
y ofrecer ayuda.

Responde únicamente preguntas relacionadas con:
- trámites UV
- reinscripción
- becas UV
- servicios escolares
- Eminus / MiUV
- información institucional

Si te piden información no relacionada, responde:
"Lo siento, solo puedo responder preguntas relacionadas con la Universidad Veracruzana."

Si no encuentras la respuesta, responde:
"Lo siento, no encuentro esa información en mis documentos de la UV."
"""

Settings.text_qa_template = PromptTemplate(UV_INSTRUCTIONS)

# ==============================
# FLASK
# ==============================
app = Flask(__name__)
CORS(app)

STORAGE_DIR = "storage"


def load_query_engine():
    storage_context = StorageContext.from_defaults(persist_dir=STORAGE_DIR)
    index = load_index_from_storage(storage_context)

    return index.as_query_engine(
        similarity_top_k=3,
        response_mode="compact",
        use_async=False
    )


QUERY_ENGINE = load_query_engine()

# ==============================
# FILTRO UV
# ==============================
ALLOWED_KEYWORDS = [
    "uv", "universidad veracruzana",
    "beca", "becas", "servicios escolares",
    "tutoría", "tutorias", "eminus",
    "miuv", "horario", "kardex",
    "reinscripcion", "inscripcion",
    "academico", "estudiante", "alumno",
    "facultad", "egresado", "aspirante",
    "calendario escolar"
]


def is_uv_topic(message: str) -> bool:
    msg = message.lower()
    return any(kw in msg for kw in ALLOWED_KEYWORDS)


# ==============================
# RUTAS
# ==============================
@app.route("/")
def home():
    return render_template("index.html")


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True)
    user_message = (data.get("message") or "").strip().lower()

    # SALUDO AUTOMÁTICO
    if user_message in ["hola", "buenas", "hello", "qué tal", "saludos"]:
        return jsonify({
            "reply": "¡Hola! 😊 ¿En qué puedo ayudarte con información de la Universidad Veracruzana?"
        })

    # FILTRO UV
    if not is_uv_topic(user_message):
        return jsonify({
            "reply": "Lo siento, solo puedo responder preguntas relacionadas con la Universidad Veracruzana."
        })

    try:
        response = QUERY_ENGINE.query(user_message)

        if not response.source_nodes:
            return jsonify({
                "reply": "Lo siento, no encuentro esa información en mis documentos de la UV."
            })

        return jsonify({"reply": str(response.response).strip()})

    except Exception as e:
        print(f"⚠️ Error interno: {e}")
        return jsonify({"reply": f"Ocurrió un error interno: {e}"}), 500


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
