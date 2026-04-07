"use client";

interface Props {
  fullName: string;
  url: string;
  selected: boolean;
  lastUpdated: number | null; // unix ms
  onSelect: (id: string) => void;
  onRemove: (fullName: string) => void;
  disabled?: boolean;
}

function formatTs(ts: number): string {
  return new Date(ts).toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function RepoCard({
  fullName,
  url,
  selected,
  lastUpdated,
  onSelect,
  onRemove,
  disabled,
}: Props) {
  const [owner, repo] = fullName.split("/");
  const id = fullName.replace("/", "-");

  return (
    <div
      onClick={() => onSelect(id)}
      className={`cursor-pointer rounded-lg border px-3 py-2 shadow-sm transition-colors ${
        selected
          ? "border-blue-400 bg-blue-50 ring-1 ring-blue-300"
          : "border-gray-200 bg-white hover:border-blue-200 hover:bg-blue-50/40"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-1.5">
            {lastUpdated && (
              <span className="inline-block h-2 w-2 flex-shrink-0 rounded-full bg-green-400" title="Resultado disponível" />
            )}
            <p className="truncate text-sm font-medium text-gray-900">{repo}</p>
          </div>
          <p className="truncate text-xs text-gray-400">{owner}</p>
        </div>

        <div className="flex items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
          <a
            href={url}
            target="_blank"
            rel="noreferrer"
            className="text-xs text-blue-500 hover:underline"
          >
            ↗
          </a>
          <button
            onClick={() => onRemove(fullName)}
            disabled={disabled}
            className="rounded p-1 text-gray-300 hover:bg-red-50 hover:text-red-500 disabled:opacity-40"
            title="Remover"
          >
            ✕
          </button>
        </div>
      </div>

      {lastUpdated && (
        <p className="mt-1 text-[10px] text-gray-400">
          Atualizado {formatTs(lastUpdated)}
        </p>
      )}
    </div>
  );
}
