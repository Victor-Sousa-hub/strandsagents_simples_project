import json
import os
import time
import threading

from utils.logger import ColorLogger

logger = ColorLogger("Cache")

CACHE_FILE = os.getenv("CACHE_FILE", "results_cache.json")
TTL_SECONDS = int(os.getenv("CACHE_TTL_HOURS", "24")) * 3600


class ResultsCache:
    """
    Cache persistente em arquivo JSON com TTL.
    Thread-safe via Lock.
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._data: dict[str, dict] = {}
        self._load()

    # ------------------------------------------------------------------
    # I/O
    # ------------------------------------------------------------------

    def _load(self) -> None:
        if not os.path.exists(CACHE_FILE):
            return
        try:
            with open(CACHE_FILE) as f:
                raw: dict = json.load(f)
            now = time.time()
            self._data = {
                k: v for k, v in raw.items()
                if now - v.get("timestamp", 0) < TTL_SECONDS
            }
            expired = len(raw) - len(self._data)
            logger.info(f"Cache carregado: {len(self._data)} entradas válidas, {expired} expiradas descartadas")
        except Exception as exc:
            logger.error(f"Falha ao carregar cache: {exc}")
            self._data = {}

    def _persist(self) -> None:
        try:
            with open(CACHE_FILE, "w") as f:
                json.dump(self._data, f, indent=2)
        except Exception as exc:
            logger.error(f"Falha ao persistir cache: {exc}")

    # ------------------------------------------------------------------
    # API pública
    # ------------------------------------------------------------------

    def get(self, case_id: str) -> dict | None:
        """Retorna a entrada completa ou None se não existir / expirada."""
        with self._lock:
            entry = self._data.get(case_id)
            if entry is None:
                return None
            if time.time() - entry["timestamp"] >= TTL_SECONDS:
                logger.debug(f"[{case_id}] Entrada expirada, removendo do cache")
                del self._data[case_id]
                self._persist()
                return None
            return entry

    def set(self, case_id: str, markdown: str, metadata: dict) -> float:
        """Salva / sobrescreve uma entrada. Retorna o timestamp gerado (segundos)."""
        ts = time.time()
        with self._lock:
            self._data[case_id] = {
                "markdown": markdown,
                "metadata": metadata,
                "timestamp": ts,
            }
            self._persist()
        logger.debug(f"[{case_id}] Salvo no cache (ts={ts:.0f})")
        return ts

    def summary(self) -> list[dict]:
        """Lista resumida de entradas válidas (sem markdown)."""
        now = time.time()
        with self._lock:
            return [
                {
                    "case_id": k,
                    "repo": v["metadata"].get("repo", k),
                    "timestamp": v["timestamp"],
                }
                for k, v in self._data.items()
                if now - v["timestamp"] < TTL_SECONDS
            ]

    def keys(self) -> list[str]:
        now = time.time()
        with self._lock:
            return [k for k, v in self._data.items() if now - v["timestamp"] < TTL_SECONDS]


# Instância global compartilhada
cache = ResultsCache()
