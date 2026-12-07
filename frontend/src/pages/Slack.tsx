import { useCallback, useEffect, useState, type FormEvent } from "react";
import { api, type Person, type RoundRecord, type SlackCorrection, type SlackEncounter, type SlackStatus } from "../api";

function Correction({ post, people, rounds, save }: {
  post: SlackEncounter; people: Person[]; rounds: RoundRecord[];
  save: (id: number, patch: Partial<SlackCorrection>) => Promise<void>;
}) {
  const [decision, setDecision] = useState(post.decision);
  const [linked, setLinked] = useState(post.linked_round_id?.toString() ?? "");
  const [excluded, setExcluded] = useState(post.excluded);
  const [override, setOverride] = useState(post.participant_override !== null);
  const [participants, setParticipants] = useState(post.participant_override ?? post.participants);
  const [note, setNote] = useState(post.correction_note);
  const [busy, setBusy] = useState(false);
  const submit = async (event: FormEvent) => {
    event.preventDefault(); setBusy(true);
    try {
      await save(post.id, { decision, linked_round_id: decision === "round" ? Number(linked) : null,
        excluded, participant_override: override ? participants : null, correction_note: note });
    } finally { setBusy(false); }
  };
  return <details className="slack-correction"><summary>Review or correct encounter</summary>
    <form onSubmit={submit}>
      <label>How should this post count?
        <select value={decision} onChange={(e) => setDecision(e.target.value as SlackEncounter["decision"])}>
          <option value="auto">Hold same-day round overlaps for review</option>
          <option value="separate">A separate encounter</option>
          <option value="round">Already recorded in a KFN round</option>
        </select>
      </label>
      {decision === "round" && <label>KFN round
        <select required value={linked} onChange={(e) => setLinked(e.target.value)}>
          <option value="">Choose a round</option>
          {rounds.map((r) => <option key={r.id} value={r.id}>#{r.id} · {new Date(r.created_at).toLocaleDateString()}</option>)}
        </select>
      </label>}
      <label><input type="checkbox" checked={excluded} onChange={(e) => setExcluded(e.target.checked)} /> Exclude this encounter</label>
      <label><input type="checkbox" checked={override} onChange={(e) => {
        if (e.target.checked) setParticipants(post.participant_override ?? post.participants);
        setOverride(e.target.checked);
      }} /> Correct the participants</label>
      {override && <fieldset><legend>Participants in this encounter</legend>
        {people.map((person) => <label key={person.id}><input type="checkbox" checked={participants.includes(person.id)}
          onChange={(e) => setParticipants(e.target.checked ? [...participants, person.id] : participants.filter((id) => id !== person.id))} /> {person.name}</label>)}
      </fieldset>}
      <label>Correction note<input value={note} maxLength={500} onChange={(e) => setNote(e.target.value)} /></label>
      <button disabled={busy}>Save correction</button>
    </form>
  </details>;
}

export default function SlackPage() {
  const [data, setData] = useState<SlackStatus | null>(null);
  const [people, setPeople] = useState<Person[]>([]);
  const [rounds, setRounds] = useState<RoundRecord[]>([]);
  const [offset, setOffset] = useState(0);
  const [showMapped, setShowMapped] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const refresh = useCallback(async () => {
    const next = await api.slackStatus(offset);
    setData(next);
  }, [offset]);
  useEffect(() => {
    let active = true;
    let pending = false;
    const load = async () => {
      if (pending) return;
      pending = true;
      try {
        const [next, roster, history] = await Promise.all([api.slackStatus(offset), api.listPeople(), api.listRounds()]);
        if (active) { setData(next); setPeople(roster); setRounds(history); setError(""); }
      } catch (err) { if (active) setError((err as Error).message); }
      finally { pending = false; }
    };
    void load();
    const timer = window.setInterval(() => void load(), 15000);
    return () => { active = false; window.clearInterval(timer); };
  }, [offset]);
  const act = async (work: () => Promise<unknown>, message: string) => {
    setBusy(true); setError("");
    try { await work(); await refresh(); setNotice(message); }
    catch (err) { setError((err as Error).message); }
    finally { setBusy(false); }
  };
  const names = new Map(people.map((p) => [p.id, p.name]));
  const slackNames = new Map(data?.identities.map((identity) => [identity.user_id, identity.real_name || identity.display_name || identity.user_id]));
  const slackName = (userId: string) => slackNames.get(userId) ?? userId;
  return <section className="slack-page">
    <div className="page-heading"><div><p className="eyebrow">Pictures, remembered</p><h1>Slack connections</h1>
      <p className="muted">A shared moment brings your circle a little closer.</p></div><span className="handwritten">One picture, one encounter.</span></div>
    {error && <p role="alert" className="error">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!data && !error && <p>Loading…</p>}
    {data && <>
      <div className="slack-summary">
        <dl><div><dt>Connection</dt><dd>{data.connection}{data.syncing ? " · synchronizing" : ""}</dd></div>
          <div><dt>Channel</dt><dd>#{data.channel_name}{data.channel_id ? ` · ${data.channel_id}` : " · not connected"}</dd></div>
          <div><dt>Last synchronization</dt><dd>{data.last_sync ? new Date(data.last_sync).toLocaleString() : "Not synchronized yet"}</dd></div>
          <div><dt>Imported posts</dt><dd>{data.imported_posts}</dd></div></dl>
        <button disabled={busy || !data.enabled} onClick={() => void act(api.slackSync, "Synchronization queued for the worker.")}>Sync now</button>
      </div>
      <p className="muted small">Read-only access to #pictures. The server worker checks every 60 seconds, including when this page is closed.</p>
      {data.test_mode && <p role="status">Testing mode · isolated local data</p>}
      {!data.enabled && !data.test_mode && <p className="muted">Synchronization is disabled until the historical test dataset has been reviewed.</p>}
      {data.error && <p role="alert" className="error">Synchronization needs attention: {data.error}</p>}
      <h2>Slack identities</h2>
      <p className="muted">{data.identities.filter((i) => i.person_id === null).length} unmatched · match Slack members to existing participants.</p>
      <label><input type="checkbox" checked={showMapped} onChange={(e) => setShowMapped(e.target.checked)} /> Show mapped identities</label>
      <div className="slack-identities">{data.identities.filter((identity) => showMapped || identity.person_id === null).map((identity) => <label key={identity.id} title={identity.user_id}>{slackName(identity.user_id)}
        <select aria-label={`KFN participant for ${slackName(identity.user_id)}`} value={identity.person_id ?? ""} disabled={busy}
          onChange={(e) => void act(() => api.mapSlackIdentity(identity.id, e.target.value ? Number(e.target.value) : null), "Identity mapping saved.")}>
          <option value="">Unmatched</option>{people.map((p) => <option key={p.id} value={p.id}>{p.name}{p.active ? "" : " (inactive)"}</option>)}
        </select></label>)}</div>
      <h2>Recent encounters</h2><p className="muted">{data.review_count} posts need round review. Overlapping same-day pairs are held until reviewed.</p>
      {!data.encounters.length && <p className="muted">No imported picture posts yet.</p>}
      <ol className="slack-encounters">{data.encounters.map((post) => <li key={post.id}>
        <p><time dateTime={new Date(Number(post.ts) * 1000).toISOString()}>{new Date(Number(post.ts) * 1000).toLocaleString()}</time> · {post.image_count} images</p>
        <p>{post.participants.map((id) => names.get(id) ?? `Participant ${id}`).join(", ") || "Awaiting identity mapping"}</p>
        <p className="muted small">Author {slackName(post.author_id)} · mentions {post.mentioned_ids.map(slackName).join(", ") || "none"} · {post.counted_pairs.length} pair increments</p>
        {post.unmatched_ids.length > 0 && <p className="muted small">Unmatched: {post.unmatched_ids.map(slackName).join(", ")}</p>}
        {post.needs_review && <p>Review possible rounds: {post.candidate_round_ids.map((id) => `#${id}`).join(", ") || "linked round unavailable"}</p>}
        {post.unavailable && <p className="muted">No longer visible or no longer contains an image · not counted</p>}
        {post.excluded && <p className="muted">Excluded by organizer</p>}
        <Correction post={post} people={people} rounds={rounds} save={async (id, patch) => { await act(() => api.correctSlackEncounter(id, patch), "Encounter corrected."); }} />
      </li>)}</ol>
      <div className="slack-pagination"><button disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 30))}>Newer posts</button>
        <button disabled={data.next_offset === null} onClick={() => setOffset(data.next_offset ?? 0)}>Older posts</button></div>
    </>}
  </section>;
}
