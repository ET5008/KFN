import {
  useCallback,
  useEffect,
  useMemo,
  useState,
  type FormEvent,
} from "react";
import { api, type Person } from "../api";
import RoundPanel from "../components/RoundPanel";
import { InkPerson } from "../components/CafeArt";

const PRESENT_KEY = "kfn.present";

function loadPresent(): Set<number> {
  try {
    const raw = localStorage.getItem(PRESENT_KEY);
    return new Set(raw ? (JSON.parse(raw) as number[]) : []);
  } catch {
    return new Set();
  }
}

function PersonRow({
  person,
  present,
  onTogglePresent,
  onSaved,
  onError,
}: {
  person: Person;
  present: boolean;
  onTogglePresent: () => void;
  onSaved: (p: Person) => void;
  onError: (msg: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(person.name);

  const save = async (e: FormEvent) => {
    e.preventDefault();
    try {
      onSaved(await api.updatePerson(person.id, { name }));
      setEditing(false);
    } catch (err) {
      onError((err as Error).message);
    }
  };

  const toggleActive = async () => {
    try {
      onSaved(await api.updatePerson(person.id, { active: !person.active }));
    } catch (err) {
      onError((err as Error).message);
    }
  };

  return (
    <li
      className={`person${!person.active ? " inactive" : ""}${present ? " is-present" : ""}`}
    >
      {person.active ? (
        <label className="present">
          <input
            id={`present-${person.id}`}
            type="checkbox"
            checked={present}
            onChange={onTogglePresent}
            aria-label={`${person.name} present`}
          />
        </label>
      ) : (
        <span className="present" />
      )}
      <InkPerson />
      {editing ? (
        <form onSubmit={save} className="inline-form">
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            aria-label="New name"
            autoFocus
          />
          <button type="submit">Save</button>
          <button
            type="button"
            onClick={() => {
              setName(person.name);
              setEditing(false);
            }}
          >
            Cancel
          </button>
        </form>
      ) : person.active ? (
        <label className="name" htmlFor={`present-${person.id}`}>
          {person.name}
        </label>
      ) : (
        <span className="name">{person.name}</span>
      )}
      {!editing && (
        <span className="actions">
          <button
            type="button"
            onClick={() => setEditing(true)}
            aria-label={`Rename ${person.name}`}
          >
            Rename
          </button>
          <button
            type="button"
            onClick={toggleActive}
            aria-label={`${person.active ? "Deactivate" : "Reactivate"} ${person.name}`}
          >
            {person.active ? "Deactivate" : "Reactivate"}
          </button>
        </span>
      )}
    </li>
  );
}

export default function RosterPage() {
  const [people, setPeople] = useState<Person[]>([]);
  const [present, setPresent] = useState<Set<number>>(loadPresent);
  const [newName, setNewName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [showInactive, setShowInactive] = useState(false);

  const refresh = useCallback(async () => {
    try {
      setPeople(await api.listPeople());
      setError(null);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  useEffect(() => {
    localStorage.setItem(PRESENT_KEY, JSON.stringify([...present]));
  }, [present]);

  const active = useMemo(() => people.filter((p) => p.active), [people]);
  const inactive = useMemo(() => people.filter((p) => !p.active), [people]);
  // Only active people who are checked count as present.
  const presentIds = useMemo(
    () => active.filter((p) => present.has(p.id)).map((p) => p.id),
    [active, present],
  );

  const togglePresent = (id: number) =>
    setPresent((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const add = async (e: FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    try {
      const p = await api.addPerson(newName);
      setPeople((prev) =>
        [...prev, p].sort((x, y) => x.name.localeCompare(y.name)),
      );
      setPresent((prev) => new Set(prev).add(p.id));
      setNewName("");
      setError(null);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const replace = (p: Person) =>
    setPeople((prev) => prev.map((x) => (x.id === p.id ? p : x)));

  return (
    <RoundPanel
      presentIds={presentIds}
      attendance={
        <section
          className="attendance-panel"
          id="attendance"
          aria-labelledby="attendance-heading"
        >
          <h2 className="sr-only">KFN</h2>
          <div className="section-heading">
            <div>
              <span className="eyebrow">01 / The guest list</span>
              <h2 id="attendance-heading">Who's joining us?</h2>
            </div>
            <p className="handwritten">Good company starts here.</p>
          </div>
          <p className="pitch">
            KNN finds the people most like you. KFN finds the ones you haven't
            met.
          </p>
          <form onSubmit={add} className="inline-form add-person-form">
            <input
              placeholder="A new face at the table…"
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              aria-label="New person's name"
            />
            <button
              type="submit"
              className="secondary"
              disabled={!newName.trim()}
            >
              Add
            </button>
          </form>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          {loading ? (
            <p className="loading-state">Loading…</p>
          ) : (
            <>
              <div className="toolbar">
                <span className="attendance-count">
                  {presentIds.length} of {active.length} present
                </span>
                <button
                  type="button"
                  className="quiet"
                  onClick={() => setPresent(new Set(active.map((p) => p.id)))}
                >
                  All present
                </button>
                <button
                  type="button"
                  className="quiet"
                  onClick={() => setPresent(new Set())}
                >
                  None present
                </button>
              </div>
              {active.length === 0 && !error && (
                <p className="muted">No people yet. Add people above.</p>
              )}
              <ul className="people">
                {active.map((p) => (
                  <PersonRow
                    key={p.id}
                    person={p}
                    present={present.has(p.id)}
                    onTogglePresent={() => togglePresent(p.id)}
                    onSaved={replace}
                    onError={setError}
                  />
                ))}
              </ul>
              {inactive.length > 0 && (
                <details
                  open={showInactive}
                  onToggle={(e) => setShowInactive(e.currentTarget.open)}
                >
                  <summary>Deactivated ({inactive.length})</summary>
                  <ul className="people">
                    {inactive.map((p) => (
                      <PersonRow
                        key={p.id}
                        person={p}
                        present={false}
                        onTogglePresent={() => undefined}
                        onSaved={replace}
                        onError={setError}
                      />
                    ))}
                  </ul>
                </details>
              )}
            </>
          )}
        </section>
      }
    />
  );
}
