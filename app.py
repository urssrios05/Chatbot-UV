# app.py
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
from llama_index.core import StorageContext, load_index_from_storage, Settings
from llama_index.llms.ollama import Ollama
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.core.prompts import PromptTemplate

# ================================================
# 🔧 CONFIGURACIÓN GLOBAL (LLAMA3 + OLLAMA)
# ================================================

local_llm = Ollama(
    model="llama3",
    request_timeout=120.0,
    base_url="http://localhost:11434",
)

Settings.llm = local_llm
Settings.embed_model = OllamaEmbedding(model_name="llama3")

# Instrucciones estrictas (capa 1 de protección)
UV_INSTRUCTIONS = """
Eres el Asistente Virtual Oficial de la Universidad Veracruzana (UV).
Tu función es responder ÚNICAMENTE preguntas relacionadas con:

- trámites universitarios
- reinscripción y admisión
- becas UV
- servicios escolares
- horarios, kardex y cargas académicas
- tutorías UV
- plataformas institucionales (Eminus, MiUV)
- procedimientos académicos de la Universidad Veracruzana

Si la pregunta NO tiene que ver con la Universidad Veracruzana, responde:
"Lo siento, solo puedo responder preguntas relacionadas con la Universidad Veracruzana."

No inventes información. Si no encuentras datos en tus documentos, responde:
"Lo siento, no encuentro esa información en mis documentos de la UV."
"""

Settings.text_qa_template = PromptTemplate(UV_INSTRUCTIONS)

# ================================================
# 📁 DIRECTORIO DEL ÍNDICE
# ================================================
STORAGE_DIR = "storage"

# ================================================
# ⚙️ CONFIGURACIÓN FLASK
# ================================================
app = Flask(__name__)
CORS(app)

# ================================================
# 🔍 Cargar índice y query engine
# ================================================
def load_query_engine():
    storage_context = StorageContext.from_defaults(persist_dir=STORAGE_DIR)
    index = load_index_from_storage(storage_context)

    return index.as_query_engine(
        similarity_top_k=3,
        response_mode="compact",
        use_async=False
    )

QUERY_ENGINE = load_query_engine()

# ================================================
# 🛡️ CAPA 2: Filtro de palabras clave UV
# ================================================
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
    message = message.lower()
    return any(keyword in message for keyword in ALLOWED_KEYWORDS)

# ================================================
# 🌐 RUTAS
# ================================================

# 👉 ESTA ruta carga la interfaz HTML (lo que no te cargaba antes)
@app.route("/")
def home():
    return render_template("index.html")

# 👉 Endpoint del chatbot
@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(force=True)
    user_message = (data.get("message") or "").strip()

    # 🛡️ Capa 2: filtro temático
    if not is_uv_topic(user_message):
        return jsonify({
            "reply": "Lo siento, solo puedo responder preguntas relacionadas con la Universidad Veracruzana."
        })

    try:
        # Realizar consulta al índice
        response = QUERY_ENGINE.query(user_message)

        # 🛡️ Capa 3: Sin documentos relacionados
        if not response.source_nodes:
            return jsonify({
                "reply": "Lo siento, no encuentro esa información en mis documentos de la UV."
            })

        answer = str(response.response).strip()
        if not answer:
            answer = "Lo siento, no encuentro esa información en mis documentos de la UV."

        return jsonify({"reply": answer})

    except Exception as e:
        print(f"⚠️ Error interno: {e}")
        return jsonify({"reply": f"Ocurrió un error interno: {e}"}), 500

# ================================================
# ▶️ EJECUCIÓN DEL SERVIDOR
# ================================================
if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
