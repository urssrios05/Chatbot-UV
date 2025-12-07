# chatbot_uv_index.py
from llama_index.core import VectorStoreIndex, SimpleDirectoryReader, StorageContext, load_index_from_storage, Settings
from llama_index.llms.ollama import Ollama
from llama_index.embeddings.ollama import OllamaEmbedding
import os

DATA_DIR = "data"
STORAGE_DIR = "storage"

# === MODELO PRINCIPAL LLAMA 3.1 ===
llm = Ollama(
    model="llama3:latest",
    request_timeout=180.0,
    base_url="http://localhost:11434"
)

# === EMBEDDINGS ===
# Ollama no tiene un modelo embed oficial para Llama 3.1,
# así que usamos el mismo modelo para embeddings.
Settings.embed_model = OllamaEmbedding(model_name="llama3:latest")

def build_or_load_index():
    if not os.path.exists(STORAGE_DIR):
        print("📚 Creando un nuevo índice con los documentos en /data ...")

        documents = SimpleDirectoryReader(DATA_DIR).load_data()

        index = VectorStoreIndex.from_documents(documents, llm=llm)

        index.storage_context.persist(persist_dir=STORAGE_DIR)
        print("✅ Índice creado y guardado en /storage")
        return index

    else:
        print("🔁 Cargando índice existente ...")
        storage_context = StorageContext.from_defaults(persist_dir=STORAGE_DIR)
        index = load_index_from_storage(storage_context, llm=llm)
        print("✅ Índice cargado correctamente")
        return index

if __name__ == "__main__":
    build_or_load_index()
