from threading import Lock
from pathlib import Path
from config.settings import EMBEDDER, BATCH, AppError


_lock = Lock()


def get_model(download=False):
    with _lock:
        return _load(download)


# Both the explicit installer and normal indexing share the same instance.
_model = None


def _load(download):
    global _model
    if _model is not None:
        return _model
    try:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(EMBEDDER, device="cpu", local_files_only=not download)
        return _model
    except Exception as exc:
        raise AppError("MiniLM unavailable. Connect to download the model or set MINILM_PATH in .env.") from exc


def cached():
    from huggingface_hub import try_to_load_from_cache
    if _model is not None or Path(EMBEDDER).is_dir():
        return True
    if EMBEDDER != "sentence-transformers/all-MiniLM-L6-v2":
        return False
    return any(isinstance(try_to_load_from_cache(EMBEDDER, name), str)
               for name in ("model.safetensors", "pytorch_model.bin"))


def encode(model, texts):
    try:
        return model.encode(texts, batch_size=BATCH, normalize_embeddings=True,
                            show_progress_bar=False).tolist()
    except Exception as exc:
        raise AppError("Embedding failed. Check available memory and MiniLM.") from exc
