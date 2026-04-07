from strands import Agent
from strands_evals import Case
from strands_evals.evaluators import TrajectoryEvaluator
from tools.wget_tool import web_get

from dotenv import load_dotenv
load_dotenv()


from utils.logger import ColorLogger
logger = ColorLogger("Agent")


def analyze_github_repo(case: Case) -> dict:
    """
    Pipeline:
    Raw XML (Tool) -> Extractor (Agent) -> Analyst (Agent)
    """
    logger.info(f"[{case.input}] Iniciando pipeline de análise")

    # --- Agente 1: Extrator ---
    logger.debug(f"[{case.input}] Criando agente Extrator")
    extractor = Agent(
        tools=[web_get],
        system_prompt=(
            "Sua tarefa é usar a tool 'web_get' para ler o feed .atom do GitHub "
            "e extrair as últimas 3 atualizações em JSON puro."
        )
    )

    feed_url = f"https://github.com/{case.input}/releases.atom"
    logger.debug(f"[{case.input}] Extrator chamando feed: {feed_url}")
    try:
        raw_response = extractor(feed_url)
        raw_str = str(raw_response)
        logger.debug(f"[{case.input}] Extrator respondeu ({len(raw_str)} chars):\n{raw_str[:500]}{'...' if len(raw_str) > 500 else ''}")
    except Exception as exc:
        logger.error(f"[{case.input}] Extrator falhou: {exc}")
        raise

    # Feed vazio ou sem releases — evita chamar o Analista com input inútil
    no_releases_markers = ("no entries", "sem releases", "feed vazio", "[]", "nenhuma")
    if len(raw_str.strip()) < 80 or any(m in raw_str.lower() for m in no_releases_markers):
        logger.warning(f"[{case.input}] Feed vazio ou sem releases — pulando Analista")
        analysis_str = (
            f"# {case.input}\n\n"
            "_Nenhuma release publicada ainda neste repositório._\n"
        )
        logger.info(f"[{case.input}] Pipeline finalizado (sem releases)")
        return {
            "output": analysis_str,
            "trajectory": ["web_get"]
        }

    # --- Agente 2: Analista ---
    logger.debug(f"[{case.input}] Criando agente Analista")
    analyst = Agent(
        system_prompt=(
            "Analise os dados JSON recebidos e identifique breaking changes e novas features. "
            "Responda em Markdown bem formatado."
        )
    )

    logger.debug(f"[{case.input}] Analista processando resposta do Extrator")
    try:
        final_analysis = analyst(raw_str)
        analysis_str = str(final_analysis)
        logger.info(f"[{case.input}] Análise concluída ({len(analysis_str)} chars)")
        logger.debug(f"[{case.input}] Resultado:\n{analysis_str[:800]}{'...' if len(analysis_str) > 800 else ''}")
    except Exception as exc:
        logger.error(f"[{case.input}] Analista falhou: {exc}")
        raise

    logger.info(f"[{case.input}] Pipeline finalizado com sucesso")
    return {
        "output": analysis_str,
        "trajectory": ["web_get", "extraction", "analysis"]
    }


evaluator = TrajectoryEvaluator(
    rubric="""
    1. O agente usou a tool 'web_get' para buscar o feed?
    2. O relatório final contém análise técnica em vez de apenas repetir o XML?
    """,
    include_inputs=True
)
