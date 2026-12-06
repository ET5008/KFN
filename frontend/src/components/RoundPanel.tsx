// Existing preview / regenerate / confirm flow, presented in the Figma Café layout.
import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, type Preview } from "../api";
import { Gathering, TableSizeIllustration } from "./CafeArt";

const randomSeed = () => Math.floor(Math.random() * 1_000_000_000);
const K_KEY = "kfn.k";

export default function RoundPanel({
  presentIds,
  attendance,
}: {
  presentIds: number[];
  attendance: ReactNode;
}) {
  const [k, setK] = useState<number>(
    () => Number(localStorage.getItem(K_KEY)) || 3,
  );
  const [previewState, setPreviewState] = useState<{
    key: string;
    value: Preview;
  } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [nextRound, setNextRound] = useState<number | null>(null);
  const [arrangement, setArrangement] = useState(0);
  const location = useLocation();
  const navigate = useNavigate();
  const editingAttendance = location.hash === "#attendance";

  const key = `${presentIds.join(",")}|${k}`;
  // Keep main's immediate invalidation and ignore results for stale attendance/k.
  const preview = previewState?.key === key ? previewState.value : null;
  useEffect(() => {
    localStorage.setItem(K_KEY, String(k));
  }, [k]);
  useEffect(() => {
    if (editingAttendance)
      document
        .getElementById("attendance")
        ?.scrollIntoView?.({ block: "start" });
  }, [editingAttendance]);
  useEffect(() => {
    // Optional editorial metadata; an unavailable history must not block grouping.
    let cancelled = false;
    api
      .listRounds()
      .then((rounds) => {
        if (!cancelled)
          setNextRound(Math.max(0, ...rounds.map((round) => round.id)) + 1);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, []);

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
      setArrangement((value) => value + 1);
      if (editingAttendance) navigate("/", { replace: true });
    });

  const confirm = () =>
    run(async () => {
      if (!preview) return;
      const saved = await api.confirm(
        preview.k,
        preview.groups.map((group) => group.members.map((member) => member.id)),
      );
      setPreviewState(null);
      setNextRound(saved.id + 1);
      setMessage(
        `Round #${saved.id} confirmed with ${saved.groups.length} group(s).`,
      );
    });

  const canGenerate =
    presentIds.length >= 2 && k >= 2 && k <= presentIds.length && !busy;
  const sizeSummary = preview?.groups.length
    ? `${preview.groups.length} group${preview.groups.length === 1 ? "" : "s"}: ${preview.groups.map((group) => group.members.length).join(", ")}`
    : null;
  const hasExtraSeat = preview?.groups.some(
    (group) => group.members.length > preview.k,
  );

  return (
    <section
      className={`round-panel${preview ? " has-preview" : ""}`}
      aria-busy={busy}
    >
      <div className="round-intro">
        <div>
          <h2 className="sr-only">This round</h2>
          <h1>
            A table for
            <br />
            new conversations.
          </h1>
          <p className="round-meta eyebrow">
            {nextRound !== null && (
              <>Round {String(nextRound).padStart(2, "0")} / </>
            )}
            {presentIds.length} people / <span className="math-label">k</span> ={" "}
            {k}
          </p>
        </div>
        <div className="round-state">
          <span className={`round-status${message ? " is-confirmed" : ""}`}>
            <img src="/assets/cafe/status-dot.svg" alt="" aria-hidden="true" />
            {busy
              ? "Finding a little common ground…"
              : preview
                ? "Preview · not saved"
                : message
                  ? "A new connection, confirmed"
                  : "A little further starts here"}
          </span>
          <p>
            {preview
              ? "Try this arrangement. Nothing is saved yet."
              : message
                ? "A little more familiar, one conversation at a time."
                : "Bring people together. Let new conversations happen."}
          </p>
        </div>
      </div>

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {message && (
        <div className="confirmation-state">
          <p className="success" role="status">
            {message}
          </p>
          <Link className="text-link" to="/visualize">
            Explore your connections <span aria-hidden="true">↗</span>
          </Link>
        </div>
      )}

      {(!preview || editingAttendance) && (
        <div className="round-setup">
          {attendance}
          <section
            className="group-settings"
            aria-labelledby="group-settings-heading"
          >
            <span className="eyebrow">02 / Make room for someone new</span>
            <h2 id="group-settings-heading">How many at a table?</h2>
            <p className="muted attendance-hint">
              {presentIds.length} present
              {presentIds.length < 2 && ". Mark at least 2 people present"}
            </p>
            <div className="size-controls">
              {[2, 3, 4, 5, 6].map((size) => (
                <button
                  key={size}
                  type="button"
                  className="size-choice"
                  aria-label={`Groups of ${size}`}
                  aria-pressed={k === size}
                  disabled={busy || size > presentIds.length}
                  onClick={() => setK(size)}
                >
                  {size}
                </button>
              ))}
              <label className="custom-size">
                <span>Group size k</span>
                <input
                  type="number"
                  min={2}
                  max={Math.min(10, presentIds.length || 10)}
                  value={k}
                  disabled={busy}
                  aria-label="Group size k"
                  onChange={(event) =>
                    setK(
                      Math.max(
                        2,
                        Math.min(
                          10,
                          presentIds.length || 10,
                          Number(event.target.value) || 2,
                        ),
                      ),
                    )
                  }
                />
              </label>
            </div>
            <p className="muted small">
              A fresh mix, with the people who've met the least. Everyone gets a
              seat.
            </p>
            <button
              className="primary generate-button"
              type="button"
              aria-label="Generate"
              onClick={() => generate()}
              disabled={!canGenerate}
            >
              <span>Preview groups</span>
              <span className="button-arrow" aria-hidden="true">
                ↗
              </span>
            </button>
            {!preview && (
              <button
                type="button"
                className="quiet"
                aria-label="Confirm"
                disabled
              >
                Confirm round
              </button>
            )}
            {!preview && (
              <div className="setup-illustration">
                <TableSizeIllustration size={k} />
                <span className="handwritten">
                  Leave a little room for the unexpected.
                </span>
              </div>
            )}
          </section>
        </div>
      )}

      {preview && (
        <div className={`preview${busy ? " is-shuffling" : ""}`}>
          <ol className="group-cards" aria-label="Proposed groups">
            {preview.groups.map((group, index) => (
              <li
                className="group-card"
                key={`${arrangement}-${index}`}
                style={{ "--group-index": index } as CSSProperties}
                tabIndex={0}
                aria-label={`Group ${index + 1}: ${group.members.map((member) => member.name).join(", ")}`}
              >
                <h3 className="sr-only">Group {index + 1}</h3>
                <Gathering members={group.members} index={index} />
                <p className="sr-only">
                  {group.members.map((member) => member.name).join(", ")}
                </p>
                <span
                  className={`badge ${group.max_w === 0 ? "fresh" : "repeat"}`}
                >
                  {group.max_w === 0 ? "all new" : `some met ${group.max_w}×`}
                </span>
              </li>
            ))}
          </ol>
          {hasExtraSeat && (
            <p className="extra-seat handwritten">
              One extra seat, so everyone joins in.
            </p>
          )}
          <div className="preview-footer">
            <div>
              <p className="preview-note">
                These are proposed groups. Confirm when you’re ready.
              </p>
              <details className="preview-details">
                <summary>Arrangement details</summary>
                <p className="size-summary">{sizeSummary}</p>
                <p className="small">
                  Repeat cost (Σ w²): {preview.total_cost}
                </p>
              </details>
            </div>
            <div className="round-actions">
              <button
                type="button"
                className="secondary"
                aria-label="Regenerate"
                onClick={() => generate(randomSeed())}
                disabled={!canGenerate}
              >
                <span className="shuffle-icon" aria-hidden="true">
                  ↻
                </span>{" "}
                Regenerate
              </button>
              <button
                type="button"
                className="primary"
                aria-label="Confirm"
                onClick={confirm}
                disabled={busy}
              >
                Confirm round{" "}
                <span className="button-arrow" aria-hidden="true">
                  ↗
                </span>
              </button>
            </div>
            <Link className="edit-attendance" to="/#attendance">
              Edit attendance
            </Link>
          </div>
        </div>
      )}
    </section>
  );
}
