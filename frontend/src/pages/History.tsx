// Past rounds. Owner: lane D.
import { useEffect, useState } from "react";
import { api, type RoundRecord } from "../api";

export default function HistoryPage() {
  const [rounds, setRounds] = useState<RoundRecord[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listRounds()
      .then(setRounds)
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <section className="card">
      <h1>History</h1>
      {error && <p className="error" role="alert">{error}</p>}
      {!rounds && !error && <p>Loading…</p>}
      {rounds && rounds.length === 0 && <p className="muted">No confirmed rounds yet.</p>}
      {rounds && rounds.length > 0 && (
        <ol className="rounds" reversed>
          {rounds.map((r) => (
            <li key={r.id} className="round">
              <h3>
                Round #{r.id} <span className="muted small">(k = {r.k})</span>{" "}
                <time className="muted small" dateTime={r.created_at}>
                  {new Date(r.created_at).toLocaleString()}
                </time>
              </h3>
              <ul>
                {r.groups.map((g) => (
                  <li key={g.map((m) => m.id).join("-")}>{g.map((m) => m.name).join(", ")}</li>
                ))}
              </ul>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
