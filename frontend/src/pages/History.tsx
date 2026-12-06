// Past rounds. Owner: lane D.
import { useEffect, useState } from "react";
import { api, type RoundRecord } from "../api";
import { Link } from "react-router-dom";
import { EmptyTable } from "../components/CafeArt";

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
    <section className="history-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">The conversations we've shared</p>
          <h1>History</h1>
          <p className="muted">
            New faces become familiar ones. Here's where it all started.
          </p>
        </div>
        <span className="handwritten">Every table has a story.</span>
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!rounds && !error && <p className="loading-state">Loading…</p>}
      {rounds && rounds.length === 0 && (
        <div className="empty-state">
          <EmptyTable />
          <p className="muted">No confirmed rounds yet.</p>
          <Link className="text-link" to="/">
            Make your first introductions ↗
          </Link>
        </div>
      )}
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
              <p className="round-history-summary eyebrow">
                {r.groups.reduce((count, group) => count + group.length, 0)}{" "}
                people / {r.groups.length} groups
              </p>
              <ul className="history-groups">
                {r.groups.map((g, index) => (
                  <li key={g.map((m) => m.id).join("-")}>
                    <span className="history-group-number" aria-hidden="true">
                      {String(index + 1).padStart(2, "0")}
                    </span>
                    <span>{g.map((m) => m.name).join(", ")}</span>
                  </li>
                ))}
              </ul>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
