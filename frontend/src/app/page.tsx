"use client";

import { useEffect, useState, useCallback } from "react";
import { api, type FullResult, type RepoCard, type ResultSummary } from "@/lib/api";
import RepoCardComponent from "@/components/RepoCard";
import PostCard from "@/components/PostCard";

type Status = "idle" | "loading" | "analyzing" | "fetching";

export default function Page() {
  const [repos, setRepos] = useState<RepoCard[]>([]);
  const [maxRepos, setMaxRepos] = useState(5);
  const [status, setStatus] = useState<Status>("idle");
  const [error, setError] = useState<string | null>(null);
  const [newRepo, setNewRepo] = useState("");

  // Resumos vindos do backend (timestamp por case_id)
  const [summaries, setSummaries] = useState<Record<string, ResultSummary>>({});
  // Resultados completos já carregados nesta sessão (evita re-fetch)
  const [resultsCache, setResultsCache] = useState<Record<string, FullResult>>({});
  const [selectedId, setSelectedId] = useState<string | null>(null);

  // ------------------------------------------------------------------
  // Carregamento inicial: repos + resumos do cache do backend
  // ------------------------------------------------------------------
  const loadInitial = useCallback(async () => {
    try {
      const [reposData, summaryData] = await Promise.all([
        api.getRepos(),
        api.getResultsSummary(),
      ]);
      setRepos(reposData.repos);
      setMaxRepos(reposData.max);
      const map: Record<string, ResultSummary> = {};
      for (const s of summaryData.results) map[s.case_id] = s;
      setSummaries(map);
    } catch {
      // silently ignore on initial load
    }
  }, []);

  useEffect(() => { loadInitial(); }, [loadInitial]);

  // ------------------------------------------------------------------
  // Selecionar card — busca resultado completo do backend se necessário
  // ------------------------------------------------------------------
  async function handleSelect(id: string) {
    setSelectedId(id);
    if (resultsCache[id] || !summaries[id]) return; // já carregado ou sem cache
    setStatus("fetching");
    try {
      const result = await api.getResult(id);
      setResultsCache((prev) => ({ ...prev, [id]: result }));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setStatus("idle");
    }
  }

  // ------------------------------------------------------------------
  // Gerenciamento de repos
  // ------------------------------------------------------------------
  async function handleAddRepo() {
    const trimmed = newRepo.trim();
    if (!trimmed) return;
    setError(null);
    setStatus("loading");
    try {
      const data = await api.addRepo(trimmed);
      setRepos(data.repos);
      setNewRepo("");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setStatus("idle");
    }
  }

  async function handleRemove(fullName: string) {
    setError(null);
    setStatus("loading");
    try {
      const data = await api.removeRepo(fullName);
      setRepos(data.repos);
      const removedId = fullName.replace("/", "-");
      if (selectedId === removedId) setSelectedId(null);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setStatus("idle");
    }
  }

  // ------------------------------------------------------------------
  // Análise manual (força nova análise, sobrescreve cache)
  // ------------------------------------------------------------------
  async function handleAnalyze() {
    setError(null);
    setStatus("analyzing");
    try {
      const { analyzed } = await api.analyze();
      // Busca resultados frescos e atualiza caches locais
      const fresh = await Promise.all(analyzed.map((id) => api.getResult(id)));
      const newResults: Record<string, FullResult> = {};
      const newSummaries: Record<string, ResultSummary> = { ...summaries };
      for (const r of fresh) {
        newResults[r.case_id] = r;
        newSummaries[r.case_id] = { case_id: r.case_id, repo: r.metadata.repo, timestamp: r.timestamp };
      }
      setResultsCache((prev) => ({ ...prev, ...newResults }));
      setSummaries(newSummaries);
      if (analyzed[0]) setSelectedId(analyzed[0]);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setStatus("idle");
    }
  }

  const busy = status === "loading" || status === "analyzing" || status === "fetching";
  const selectedResult = selectedId ? resultsCache[selectedId] : null;

  return (
    <div className="flex min-h-screen flex-col">
      {/* Top bar */}
      <header className="border-b border-gray-200 bg-white px-6 py-4 shadow-sm">
        <h1 className="text-xl font-bold tracking-tight">🔍 GitHub Release Monitor</h1>
        <p className="mt-0.5 text-sm text-gray-500">
          Análise agêntica de releases via Strands Agents
        </p>
      </header>

      <div className="flex flex-1 overflow-hidden">
        {/* Sidebar */}
        <aside className="flex w-72 flex-shrink-0 flex-col gap-4 border-r border-gray-200 bg-white p-4">
          <div>
            <div className="mb-2 flex items-center justify-between">
              <h2 className="text-sm font-semibold text-gray-700">Repositórios</h2>
              <span className="text-xs text-gray-400">{repos.length}/{maxRepos}</span>
            </div>

            <div className="flex flex-col gap-2">
              {repos.length === 0 && (
                <p className="text-xs text-gray-400">Nenhum repositório adicionado.</p>
              )}
              {repos.map((r) => (
                <RepoCardComponent
                  key={r.id}
                  fullName={r.full_name}
                  url={r.url}
                  selected={selectedId === r.id}
                  lastUpdated={summaries[r.id]?.timestamp ?? null}
                  onSelect={handleSelect}
                  onRemove={handleRemove}
                  disabled={busy}
                />
              ))}
            </div>
          </div>

          {/* Add repo form */}
          {repos.length < maxRepos && (
            <form onSubmit={(e) => { e.preventDefault(); handleAddRepo(); }} className="flex flex-col gap-2">
              <input
                type="text"
                value={newRepo}
                onChange={(e) => setNewRepo(e.target.value)}
                placeholder="owner/repo"
                disabled={busy}
                className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 disabled:opacity-50"
              />
              <button
                type="submit"
                disabled={busy || !newRepo.trim()}
                className="rounded-lg bg-gray-900 px-3 py-2 text-sm font-medium text-white hover:bg-gray-700 disabled:opacity-40"
              >
                + Adicionar
              </button>
            </form>
          )}

          {error && (
            <p className="rounded-lg bg-red-50 px-3 py-2 text-xs text-red-600">{error}</p>
          )}

          {/* Analyze button */}
          <button
            onClick={handleAnalyze}
            disabled={busy || repos.length === 0}
            className="mt-auto rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-500 disabled:opacity-40 transition-colors"
          >
            {status === "analyzing" ? (
              <span className="flex items-center justify-center gap-2">
                <svg className="h-4 w-4 animate-spin" viewBox="0 0 24 24" fill="none">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
                </svg>
                Analisando…
              </span>
            ) : (
              "▶ Forçar nova análise"
            )}
          </button>
        </aside>

        {/* Main content */}
        <main className="flex-1 overflow-y-auto p-6">
          {status === "fetching" ? (
            <div className="flex h-full items-center justify-center text-gray-400">
              <svg className="h-6 w-6 animate-spin mr-2" viewBox="0 0 24 24" fill="none">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z" />
              </svg>
              Carregando análise…
            </div>
          ) : !selectedId ? (
            <div className="flex h-full items-center justify-center">
              <div className="text-center text-gray-400">
                <p className="text-4xl">📋</p>
                <p className="mt-2 text-sm">Selecione um repositório na barra lateral.</p>
              </div>
            </div>
          ) : selectedResult ? (
            <div className="mx-auto max-w-3xl">
              <PostCard
                post={selectedResult}
                updatedAt={selectedResult.timestamp * 1000}
              />
            </div>
          ) : (
            <div className="flex h-full items-center justify-center">
              <div className="text-center text-gray-400">
                <p className="text-4xl">🔎</p>
                <p className="mt-2 text-sm">Nenhuma análise disponível para este repositório.</p>
                <p className="mt-1 text-xs">
                  Clique em <strong>▶ Forçar nova análise</strong> para gerar.
                </p>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
