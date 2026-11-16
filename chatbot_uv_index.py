
# chatbot_uv_index.py
# Construccion del indice vectorial del Chatbot Tutor Universitario (CTU)
# Universidad Veracruzana
#
# Uso:
#   python chatbot_uv_index.py            -> construye si no existe, si no carga
#   python chatbot_uv_index.py --rebuild  -> fuerza reconstruccion desde cero
#
# Estructura de corpus esperada:
#   data/normativa/   documentos oficiales (PDF)
#   data/faq/         preguntas frecuentes validadas (markdown)
#   data/enlaces/     enlaces institucionales (markdown)
 
import os
import re
import sys
import json
import time
import shutil
import hashlib
from datetime import datetime
 
from llama_index.core import (
    VectorStoreIndex,
    SimpleDirectoryReader,
    StorageContext,
    load_index_from_storage,
    Settings,
)
from llama_index.core.node_parser import SentenceSplitter
from llama_index.embeddings.ollama import OllamaEmbedding
 
# ==============================================================================
# CONFIGURACION
# ==============================================================================
 
CONFIG = {
    "embed_model": "bge-m3",
    "embed_dim": 1024,
    "ollama_base_url": "http://localhost:11434",
    "chunk_size": 512,
    "chunk_overlap": 80,
    "data_dir": "data",
    "storage_dir": "storage",
    "manifest_path": "storage/manifest.json",
}
 
# Clasificacion de las fuentes por subcarpeta.
TIPOS_FUENTE = {
    "normativa": "normativa_oficial",
    "faq":       "faq_validado",
    "enlaces":   "enlace_institucional",
}
 
Settings.embed_model = OllamaEmbedding(
    model_name=CONFIG["embed_model"],
    base_url=CONFIG["ollama_base_url"],
)
Settings.node_parser = SentenceSplitter(
    chunk_size=CONFIG["chunk_size"],
    chunk_overlap=CONFIG["chunk_overlap"],
)
 
# ==============================================================================
# LIMPIEZA DE TEXTO
# ==============================================================================
# Los PDF de legislacion universitaria estan a dos columnas justificadas y el
# extractor conserva los guiones de corte silabico ("obser -vancia").
# Solo se unen cuando tras el guion sigue minuscula, para preservar compuestos
# legitimos como "Economico-Administrativa" o "Poza Rica-Tuxpan".
RE_GUION_CORTE = re.compile(r"(\w)\s*-\s*\n\s*([a-záéíóúüñ])")
RE_ESPACIOS = re.compile(r"[ \t]{2,}")
RE_SALTOS = re.compile(r"\n{3,}")
 
 
def limpiar(texto: str) -> str:
    texto = RE_GUION_CORTE.sub(r"\1\2", texto)
    texto = RE_ESPACIOS.sub(" ", texto)
    texto = RE_SALTOS.sub("\n\n", texto)
    return texto.strip()
 
 
# ==============================================================================
# UTILIDADES
# ==============================================================================
 
def file_digest(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()[:16]
 
 
def clasificar(ruta: str) -> str:
    rel = os.path.relpath(ruta, CONFIG["data_dir"])
    carpeta = rel.split(os.sep)[0] if os.sep in rel else ""
    return TIPOS_FUENTE.get(carpeta, "sin_clasificar")
 
 
def metadatos(ruta: str) -> dict:
    return {
        "file_name": os.path.basename(ruta),
        "tipo_fuente": clasificar(ruta),
        "coleccion": os.path.relpath(os.path.dirname(ruta), CONFIG["data_dir"]),
    }
 
 
def describe_corpus(data_dir: str) -> list:
    inventario = []
    for root, _, files in os.walk(data_dir):
        for name in sorted(files):
            if name.startswith(".") or name == "REPORTE_VALIDACION.md":
                continue
            path = os.path.join(root, name)
            inventario.append({
                "archivo": name,
                "coleccion": os.path.relpath(root, data_dir),
                "tipo_fuente": clasificar(path),
                "tamano_kb": round(os.path.getsize(path) / 1024, 1),
                "sha256_16": file_digest(path),
            })
    return inventario
 
 
def write_manifest(n_docs, n_nodes, corpus, elapsed, por_tipo):
    manifest = {
        "fecha_construccion": datetime.now().isoformat(timespec="seconds"),
        "parametros": CONFIG,
        "documentos_cargados": n_docs,
        "fragmentos_generados": n_nodes,
        "fragmentos_por_tipo_fuente": por_tipo,
        "tiempo_indexado_s": round(elapsed, 1),
        "corpus": corpus,
    }
    os.makedirs(os.path.dirname(CONFIG["manifest_path"]), exist_ok=True)
    with open(CONFIG["manifest_path"], "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
    print(f"Manifiesto escrito en {CONFIG['manifest_path']}")
 
 
# ==============================================================================
# CONSTRUCCION
# ==============================================================================
 
def build_index():
    if not os.path.isdir(CONFIG["data_dir"]):
        sys.exit(f"ERROR: no existe el directorio '{CONFIG['data_dir']}'.")
 
    corpus = describe_corpus(CONFIG["data_dir"])
    if not corpus:
        sys.exit(f"ERROR: '{CONFIG['data_dir']}' esta vacio.")
 
    print(f"Corpus: {len(corpus)} archivo(s)")
    for tipo in sorted({c["tipo_fuente"] for c in corpus}):
        n = sum(1 for c in corpus if c["tipo_fuente"] == tipo)
        print(f"   {tipo}: {n} archivo(s)")
    if any(c["tipo_fuente"] == "sin_clasificar" for c in corpus):
        print("   AVISO: hay archivos fuera de normativa/, faq/ o enlaces/.")
 
    print(f"\nEmbeddings: {CONFIG['embed_model']} ({CONFIG['embed_dim']} dims)")
    print(f"Fragmentacion: chunk_size={CONFIG['chunk_size']}, "
          f"overlap={CONFIG['chunk_overlap']}\n")
 
    documents = SimpleDirectoryReader(
        CONFIG["data_dir"],
        recursive=True,
        filename_as_id=True,
        file_metadata=metadatos,
        exclude=["REPORTE_VALIDACION.md"],
    ).load_data()
 
    reparados = 0
    for doc in documents:
        original = doc.text
        doc.set_content(limpiar(original))
        if doc.text != original:
            reparados += 1
        # El nombre de archivo no aporta significado al embedding.
        doc.excluded_embed_metadata_keys = ["file_name", "coleccion", "page_label"]
 
    print(f"Documentos cargados: {len(documents)} ({reparados} normalizados)")
 
    t0 = time.perf_counter()
    index = VectorStoreIndex.from_documents(documents, show_progress=True)
    elapsed = time.perf_counter() - t0
 
    nodos = index.docstore.docs
    por_tipo = {}
    for n in nodos.values():
        t = (n.metadata or {}).get("tipo_fuente", "sin_clasificar")
        por_tipo[t] = por_tipo.get(t, 0) + 1
 
    print(f"\nFragmentos generados: {len(nodos)}")
    for t, n in sorted(por_tipo.items()):
        print(f"   {t}: {n}")
    print(f"Tiempo de indexado: {elapsed:.1f} s")
 
    index.storage_context.persist(persist_dir=CONFIG["storage_dir"])
    print(f"Indice persistido en '{CONFIG['storage_dir']}'")
 
    write_manifest(len(documents), len(nodos), corpus, elapsed, por_tipo)
    return index
 
 
def load_index():
    print(f"Cargando indice desde '{CONFIG['storage_dir']}' ...")
    if os.path.exists(CONFIG["manifest_path"]):
        with open(CONFIG["manifest_path"], encoding="utf-8") as f:
            prev = json.load(f)
        anterior = prev.get("parametros", {}).get("embed_model")
        if anterior != CONFIG["embed_model"]:
            sys.exit(
                f"ERROR: el indice se construyo con '{anterior}' pero la "
                f"configuracion actual usa '{CONFIG['embed_model']}'.\n"
                f"Reconstruye con:  python {os.path.basename(__file__)} --rebuild"
            )
    else:
        print("AVISO: no hay manifest.json. Se recomienda reconstruir con --rebuild.")
 
    storage_context = StorageContext.from_defaults(persist_dir=CONFIG["storage_dir"])
    index = load_index_from_storage(storage_context)
    print("Indice cargado.")
    return index
 
 
def build_or_load_index(rebuild: bool = False):
    existe = (os.path.exists(CONFIG["storage_dir"])
              and os.listdir(CONFIG["storage_dir"]))
    if rebuild and existe:
        print(f"Eliminando indice previo en '{CONFIG['storage_dir']}' ...")
        shutil.rmtree(CONFIG["storage_dir"])
        existe = False
    return load_index() if existe else build_index()
 
 
if __name__ == "__main__":
    build_or_load_index(rebuild="--rebuild" in sys.argv)
 