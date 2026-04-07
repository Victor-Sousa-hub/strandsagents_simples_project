import json
import os
import threading
import time

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from strands_evals import Case, Experiment

from dotenv import load_dotenv
load_dotenv()

from backend.utils.cache import cache
from main import analyze_github_repo, evaluator
from utils.logger import ColorLogger

logger = ColorLogger("API")

MAX_REPOS = 5
REPOS_FILE = "repos.json"

# Guarda contra disparos repetidos do scheduler (LocalStack Community dispara com frequência maior que o cron real)
_trigger_lock = threading.Lock()
_last_trigger_time: float = 0
_MIN_TRIGGER_INTERVAL = 3600  # 1 hora mínima entre triggers automáticos

app = FastAPI(
    title="GitHub Monitor API",
    description="Monitora releases de repositórios GitHub com análise agêntica.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Helpers de persistência de repositórios
# ---------------------------------------------------------------------------

def _load_repos() -> list[str]:
    if os.path.exists(REPOS_FILE):
        with open(REPOS_FILE) as f:
            return json.load(f)
    return []


def _save_repos(repos: list[str]) -> None:
    with open(REPOS_FILE, "w") as f:
        json.dump(repos, f, indent=2)


def _repo_cards(repos: list[str]) -> list[dict]:
    return [
        {"id": r.replace("/", "-"), "full_name": r, "url": f"https://github.com/{r}"}
        for r in repos
    ]


# ---------------------------------------------------------------------------
# Lógica de análise reutilizável (chamável pelo endpoint E por schedulers externos)
# ---------------------------------------------------------------------------

def run_analysis_for_repos(repos: list[str]) -> list[str]:
    """
    Executa o pipeline de análise para uma lista de repos e persiste no cache.
    Retorna os case_ids analisados com sucesso.
    Pode ser chamada por: POST /analyze, POST /analyze/trigger (AWS EventBridge etc.)
    """
    cases = [
        Case[str, str](
            name=r.replace("/", "-"),
            input=r,
            expected_trajectory=["web_get"],
            metadata={"category": "github_monitor", "repo": r},
        )
        for r in repos
    ]

    logger.info(f"Iniciando análise de {len(repos)} repositório(s): {repos}")
    experiment = Experiment[str, str](cases=cases, evaluators=[evaluator])
    reports = experiment.run_evaluations(analyze_github_repo)
    logger.debug(f"Experimento concluído — {len(reports)} report(s)")

    # Build case_map from first report (case data is identical across reports)
    case_map: dict[str, dict] = {}
    if reports:
        for i, case_data in enumerate(reports[0].cases):
            case_id = case_data.get("name", f"case-{i}")
            case_map[case_id] = {"index": i, "case_data": case_data, "evaluations": []}

    for report in reports:
        for i, case_data in enumerate(report.cases):
            case_id = case_data.get("name", f"case-{i}")
            if case_id in case_map:
                eval_entry = {
                    "evaluator": report.evaluator_name,
                    "score": report.scores[i] if i < len(report.scores) else None,
                    "test_pass": report.test_passes[i] if i < len(report.test_passes) else None,
                    "reasoning": report.reasons[i] if i < len(report.reasons) else None,
                }
                logger.debug(
                    f"[{case_id}] '{report.evaluator_name}': "
                    f"score={eval_entry['score']} pass={eval_entry['test_pass']}"
                )
                case_map[case_id]["evaluations"].append(eval_entry)

    analyzed: list[str] = []
    for case_id, data in case_map.items():
        case_data = data["case_data"]
        markdown = case_data.get("actual_output") or ""
        if not markdown:
            logger.warning(f"[{case_id}] actual_output vazio — agente pode ter falhado silenciosamente")
        metadata = {
            "case_id": case_id,
            "repo": case_data.get("input"),
            "trajectory": case_data.get("actual_trajectory") or [],
            "expected_trajectory": case_data.get("expected_trajectory") or [],
            "evaluations": data["evaluations"],
            "category": (case_data.get("metadata") or {}).get("category"),
        }
        cache.set(case_id, markdown, metadata)
        analyzed.append(case_id)
        logger.info(f"[{case_id}] Resultado persistido no cache")

    return analyzed


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------

class RepoRequest(BaseModel):
    repo: str  # formato "owner/repo"


# ---------------------------------------------------------------------------
# Endpoints: gerenciamento de repositórios
# ---------------------------------------------------------------------------

@app.get("/repos", summary="Lista repositórios selecionados")
def get_repos():
    repos = _load_repos()
    return {"repos": _repo_cards(repos), "count": len(repos), "max": MAX_REPOS}


@app.post("/repos", status_code=201, summary="Adiciona repositório (máx. 5)")
def add_repo(req: RepoRequest):
    repos = _load_repos()
    if len(repos) >= MAX_REPOS:
        raise HTTPException(
            status_code=400,
            detail=f"Limite de {MAX_REPOS} repositórios atingido. Remova um antes de adicionar.",
        )
    if req.repo in repos:
        raise HTTPException(status_code=409, detail="Repositório já adicionado.")
    repos.append(req.repo)
    _save_repos(repos)
    logger.info(f"Repositório adicionado: {req.repo}")
    return {"repos": _repo_cards(repos), "count": len(repos), "max": MAX_REPOS}


@app.delete("/repos/{owner}/{repo}", summary="Remove repositório")
def remove_repo(owner: str, repo: str):
    full_name = f"{owner}/{repo}"
    repos = _load_repos()
    if full_name not in repos:
        raise HTTPException(status_code=404, detail="Repositório não encontrado.")
    repos.remove(full_name)
    _save_repos(repos)
    logger.info(f"Repositório removido: {full_name}")
    return {"repos": _repo_cards(repos), "count": len(repos), "max": MAX_REPOS}


# ---------------------------------------------------------------------------
# Endpoints: análise
# ---------------------------------------------------------------------------

@app.post("/analyze", summary="Análise manual de todos os repositórios selecionados")
def run_analysis():
    """Aciona análise manualmente. Futuramente será substituído por trigger externo (AWS EventBridge)."""
    repos = _load_repos()
    if not repos:
        raise HTTPException(
            status_code=400,
            detail="Nenhum repositório selecionado. Adicione em POST /repos primeiro.",
        )
    try:
        analyzed = run_analysis_for_repos(repos)
    except Exception as exc:
        logger.error(f"Análise falhou: {exc}")
        raise HTTPException(status_code=500, detail=f"Erro durante análise: {exc}")

    logger.info(f"Análise finalizada: {analyzed}")
    return {"analyzed": analyzed, "count": len(analyzed)}


@app.post(
    "/analyze/trigger",
    summary="Trigger externo — para uso por scheduler (AWS EventBridge, cron etc.)",
)
def external_trigger():
    """
    Endpoint reservado para chamadas de scheduler externo.
    Idêntico ao /analyze mas com semântica de 'disparo automático'.
    Proteja este endpoint com autenticação antes de expor publicamente.
    """
    global _last_trigger_time

    with _trigger_lock:
        now = time.time()
        elapsed = now - _last_trigger_time
        if elapsed < _MIN_TRIGGER_INTERVAL:
            remaining = int(_MIN_TRIGGER_INTERVAL - elapsed)
            logger.info(f"Trigger externo ignorado — cooldown ativo ({remaining}s restantes)")
            return {"analyzed": [], "count": 0, "triggered_by": "external", "skipped": f"cooldown_{remaining}s"}
        _last_trigger_time = now

    repos = _load_repos()
    if not repos:
        logger.warning("Trigger externo chamado sem repositórios configurados")
        return {"analyzed": [], "count": 0, "triggered_by": "external"}
    try:
        analyzed = run_analysis_for_repos(repos)
    except Exception as exc:
        logger.error(f"Trigger externo: análise falhou — {exc}")
        raise HTTPException(status_code=500, detail=str(exc))

    return {"analyzed": analyzed, "count": len(analyzed), "triggered_by": "external"}


# ---------------------------------------------------------------------------
# Endpoints: resultados
# ---------------------------------------------------------------------------

@app.get("/results", summary="Lista resultados disponíveis com timestamps")
def list_results():
    """Retorna resumo dos resultados em cache (sem markdown). Inclui timestamp para o frontend."""
    summary = cache.summary()
    return {"results": summary, "count": len(summary)}


@app.get("/results/{case_id}", summary="Resultado completo: markdown + metadados + timestamp")
def get_result(case_id: str):
    """Endpoint unificado — evita duas chamadas separadas do frontend."""
    entry = cache.get(case_id)
    if entry is None:
        raise HTTPException(
            status_code=404,
            detail=f"Resultado '{case_id}' não encontrado ou expirado. Execute POST /analyze.",
        )
    return {
        "case_id": case_id,
        "markdown": entry["markdown"],
        "metadata": entry["metadata"],
        "timestamp": entry["timestamp"],
    }


@app.get(
    "/results/{case_id}/markdown",
    response_class=PlainTextResponse,
    summary="Relatório Markdown limpo",
)
def get_markdown(case_id: str):
    entry = cache.get(case_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"Resultado '{case_id}' não encontrado.")
    return entry["markdown"]


@app.get("/results/{case_id}/metadata", summary="Metadados e avaliação do teste")
def get_metadata(case_id: str):
    entry = cache.get(case_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=f"Resultado '{case_id}' não encontrado.")
    return entry["metadata"]
