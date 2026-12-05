// Round panel: choose k, preview, regenerate, confirm. Owner: lane D.
import { useEffect, useState } from "react";
import { api, type Preview } from "../api";

const randomSeed = () => Math.floor(Math.random() * 1_000_000_000);
const K_KEY = "kfn.k";

export default function RoundPanel({ presentIds }: { presentIds: number[] }) {
  const [k, setK] = useState<number>(() => Number(localStorage.getItem(K_KEY)) || 3);
  const [previewState, setPreviewState] = useState<{ key: string; value: Preview } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const key = `${presentIds.join(",")}|${k}`;
  // Associate each preview with its attendance and k so stale groups disappear immediately.
  const preview = previewState?.key === key ? previewState.value : null;
  useEffect(() => {
    localStorage.setItem(K_KEY, String(k));
  }, [k]);

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      await fn();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const generate = (seed?: number) =>
    run(async () => {
      setPreviewState({ key, value: await api.preview(presentIds, k, seed) });
    });

  const confirm = () =>
    run(async () => {
      if (!preview) return;
      const saved = await api.confirm(
        preview.k,
        preview.groups.map((g) => g.members.map((m) => m.id)),
      );
      setPreviewState(null);
      setMessage(`round #${saved.id} confirmed with ${saved.groups.length} group(s).`);
    });

  const canGenerate =
    presentIds.length >= 2 && k >= 2 && k <= presentIds.length && !busy;
  const sizeSummary =
    preview?.groups.length
      ? `${preview.groups.length} group${preview.groups.length === 1 ? "" : "s"}: ${preview.groups
          .map((group) => group.members.length)
          .join(", ")}`
      : null;

  return (
    <section className="card round-panel">
      <h2>this round</h2>
      <p className="muted">
        {presentIds.length} present
        {presentIds.length < 2 && ". mark at least 2 people present"}
      </p>
      <label>
        group size k{" "}
        <input
          type="number"
          min={2}
          max={Math.min(10, presentIds.length || 10)}
          value={k}
          aria-label="group size k"
          onChange={(e) =>
            setK(Math.max(2, Math.min(10, presentIds.length || 10, Number(e.target.value) || 2)))
          }
        />
      </label>
      <div className="toolbar">
        <button type="button" onClick={() => generate()} disabled={!canGenerate}>
          generate
        </button>
        <button type="button" onClick={() => generate(randomSeed())} disabled={!canGenerate || !preview}>
          regenerate
        </button>
        <button type="button" className="primary" onClick={confirm} disabled={!preview || busy}>
          confirm
        </button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {message && <p className="success" role="status">{message}</p>}
      {preview && (
        <div className="preview">
          {sizeSummary && <p className="size-summary">{sizeSummary}</p>}
          <ol className="group-cards">
            {preview.groups.map((g) => (
              <li className="group-card" key={g.members.map((m) => m.id).join("-")}>
                <div className="group-card-header">
                  <strong>group {preview.groups.indexOf(g) + 1}</strong>
                  <span className={g.max_w === 0 ? "badge fresh" : "badge repeat"}>
                    {g.max_w === 0 ? "all new" : `some met ${g.max_w}×`}
                  </span>
                </div>
                <p>{g.members.map((m) => m.name).join(", ")}</p>
              </li>
            ))}
          </ol>
        </div>
      )}
    </section>
  );
}
