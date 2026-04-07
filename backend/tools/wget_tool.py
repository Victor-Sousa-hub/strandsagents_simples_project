import requests
from strands import tool
from utils.logger import ColorLogger

logger = ColorLogger("WebToolkit")

@tool
def web_get(url: str) -> str:
    """
    Busca o conteúdo bruto de uma URL (útil para feeds RSS/Atom).
    """
    logger.info(f"Fazendo requisição nativa para: {url}")
    response = requests.get(url, timeout=10)
    response.raise_for_status()
    return response.text