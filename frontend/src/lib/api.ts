const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface RepoCard {
  id: string;
  full_name: string;
  url: string;
}

export interface ReposResponse {
  repos: RepoCard[];
  count: number;
  max: number;
}

export interface EvaluationEntry {
  evaluator: string;
  score: number | null;
  test_pass: boolean | null;
  reasoning: string | null;
}

export interface Metadata {
  case_id: string;
  repo: string;
  trajectory: string[];
  expected_trajectory: string[];
  evaluations: EvaluationEntry[];
  category: string | null;
}

/** Resumo retornado por GET /results — sem markdown */
export interface ResultSummary {
  case_id: string;
  repo: string;
  timestamp: number; // segundos Unix (time.time())
}

/** Resultado completo retornado por GET /results/{case_id} */
export interface FullResult {
  case_id: string;
  markdown: string;
  metadata: Metadata;
  timestamp: number; // segundos Unix
}

export const api = {
  async getRepos(): Promise<ReposResponse> {
    const res = await fetch(`${BASE}/repos`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async addRepo(repo: string): Promise<ReposResponse> {
    const res = await fetch(`${BASE}/repos`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ repo }),
    });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail ?? "Erro ao adicionar repositório");
    }
    return res.json();
  },

  async removeRepo(fullName: string): Promise<ReposResponse> {
    const [owner, repo] = fullName.split("/");
    const res = await fetch(`${BASE}/repos/${owner}/${repo}`, { method: "DELETE" });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  async analyze(): Promise<{ analyzed: string[]; count: number }> {
    const res = await fetch(`${BASE}/analyze`, { method: "POST" });
    if (!res.ok) {
      const err = await res.json();
      throw new Error(err.detail ?? "Erro ao analisar");
    }
    return res.json();
  },

  /** Lista resumos disponíveis no cache do backend (com timestamps). */
  async getResultsSummary(): Promise<{ results: ResultSummary[]; count: number }> {
    const res = await fetch(`${BASE}/results`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },

  /** Resultado completo: markdown + metadados + timestamp em uma só chamada. */
  async getResult(caseId: string): Promise<FullResult> {
    const res = await fetch(`${BASE}/results/${caseId}`);
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  },
};
