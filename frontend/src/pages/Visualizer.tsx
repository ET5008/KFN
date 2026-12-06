import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
} from "react";
import cytoscape from "cytoscape";
import { api, type GraphData } from "../api";
import { Link } from "react-router-dom";
import { EmptyTable } from "../components/CafeArt";

// Preserve main's heatmap magnitude ramp; Café ink and brass frame the network.
const RAMP = [
  "#e6edcf",
  "#cbdca8",
  "#acc77f",
  "#83a95d",
  "#5e8a47",
  "#416b3b",
  "#285837",
];
const ZERO_FILL = "#f2f1e7";
const LATEST = "#805c28";
const HISTORY_EDGE = "#b4ab96";

const pairKey = (a: number, b: number) => (a < b ? `${a}-${b}` : `${b}-${a}`);

/** Every pair that shared a group in the latest round. */
function latestPairKeys(data: GraphData): Set<string> {
  const keys = new Set<string>();
  for (const g of data.latest_round_groups) {
    for (let i = 0; i < g.length; i++)
      for (let j = i + 1; j < g.length; j++) keys.add(pairKey(g[i], g[j]));
  }
  return keys;
}

/** Map w in 1..max to a ramp step; 0 is the neutral "never met" fill. */
export function heatColor(w: number, max: number): string {
  if (w <= 0 || max <= 0) return ZERO_FILL;
  if (max === 1) return RAMP[3];
  const t = (w - 1) / (max - 1);
  return RAMP[Math.round(t * (RAMP.length - 1))];
}

interface Tip {
  x: number;
  y: number;
  text: string;
}

function GraphView({ data }: { data: GraphData }) {
  const container = useRef<HTMLDivElement>(null);
  const [tip, setTip] = useState<Tip | null>(null);
  const maxW = Math.max(1, ...data.edges.map((e) => e.w));
  const { latest, latestPeople, names, degrees } = useMemo(() => {
    const degrees = new Map<number, number>();
    for (const edge of data.edges) {
      degrees.set(edge.a, (degrees.get(edge.a) ?? 0) + 1);
      degrees.set(edge.b, (degrees.get(edge.b) ?? 0) + 1);
    }
    return {
      latest: latestPairKeys(data),
      latestPeople: new Set(data.latest_round_groups.flat()),
      names: new Map(data.nodes.map((node) => [node.id, node.name])),
      degrees,
    };
  }, [data]);

  useEffect(() => {
    if (!container.current) return;
    const cy = cytoscape({
      container: container.current,
      elements: [
        ...data.nodes.map((n) => ({
          data: {
            id: String(n.id),
            label: n.name,
            tip: `${n.name}${n.active ? "" : " (inactive)"} · ${degrees.get(n.id) ?? 0} connections`,
          },
          classes: `${n.active ? "" : "inactive"}${data.latest_round_id !== null && !latestPeople.has(n.id) ? " sat-out" : ""}`,
        })),
        // Only w > 0 edges exist in the payload; zero-weight pairs are never drawn.
        ...data.edges.map((e) => ({
          data: {
            id: `e${pairKey(e.a, e.b)}`,
            source: String(e.a),
            target: String(e.b),
            w: e.w,
            curveDistance:
              ((e.a * 17 + e.b * 31) % 2 === 0 ? 1 : -1) *
              (42 + (e.w % 3) * 18),
            // Keep main's repeat-weight scale, max 5px.
            width: Math.max(1, (5 * e.w) / maxW),
            tip: `${names.get(e.a)} – ${names.get(e.b)}: met ${e.w}×`,
          },
          classes: latest.has(pairKey(e.a, e.b)) ? "meeting latest" : "meeting",
        })),
      ],
      style: [
        {
          selector: "node",
          style: {
            label: "data(label)",
            "background-color": "#24241f",
            color: "#24241f",
            "font-family": "DM Sans",
            "font-size": 11,
            "text-wrap": "wrap",
            "text-max-width": "100px",
            "text-valign": "top",
            "text-margin-y": -4,
            width: 14,
            height: 14,
            "text-background-color": "#f7f3e9",
            "text-background-opacity": 0.8,
            "text-background-padding": "1px",
          },
        },
        {
          selector: "node.inactive",
          style: { "background-color": "#adb5bd", color: "#868e96" },
        },
        {
          selector: "node.sat-out",
          style: {
            "border-width": 2,
            "border-style": "dashed",
            "border-color": "#805c28",
            "border-opacity": 0.7,
          },
        },
        {
          selector: "node.hover",
          style: {
            "background-color": LATEST,
            width: 20,
            height: 20,
            "font-weight": 600,
          },
        },
        {
          selector: "edge",
          style: {
            width: "data(width)",
            "line-color": HISTORY_EDGE,
            "curve-style": "unbundled-bezier",
            "control-point-distances": "data(curveDistance)",
            "control-point-weights": 0.5,
            opacity: 0.85,
          },
        },
        {
          selector: "edge.latest",
          style: { "line-color": LATEST, opacity: 1, "z-index": 10 },
        },
        {
          selector: "edge.hover",
          style: { "line-color": "#24241f", opacity: 1 },
        },
      ],
      layout: {
        name: "circle",
        animate: false,
        padding: 56,
        avoidOverlap: true,
        nodeDimensionsIncludeLabels: true,
        spacingFactor: 1.3,
      },
      minZoom: 0.2,
      maxZoom: 2.5,
      wheelSensitivity: 0.3,
    });
    cy.on("resize", () => cy.fit(undefined, 48));
    let animated = false;
    let labelZoom = 0;
    cy.on("render", () => {
      // Keep names readable when the full network is fitted to a narrow screen.
      const zoom = cy.zoom();
      if (zoom !== labelZoom) {
        labelZoom = zoom;
        cy.nodes().style("font-size", 12 / zoom);
      }
      if (
        animated ||
        window.matchMedia?.("(prefers-reduced-motion: reduce)").matches
      )
        return;
      animated = true;
      // Only confirmed, latest-round edges are drawn in. Preview never changes the graph.
      const edges = cy.edges(".latest");
      edges.style("opacity", 0);
      edges.animate({ style: { opacity: 1 } }, { duration: 650 });
    });
    cy.on("mouseover", "node", (evt) => {
      evt.target.addClass("hover");
      const pos = evt.target.renderedPosition();
      setTip({ x: pos.x, y: pos.y, text: evt.target.data("tip") });
    });
    cy.on("mouseout", "node", (evt) => {
      evt.target.removeClass("hover");
      setTip(null);
    });
    cy.on("mouseover", "edge", (evt) => {
      const edge = evt.target;
      edge.addClass("hover");
      const pos = evt.renderedPosition ?? edge.renderedMidpoint();
      setTip({ x: pos.x, y: pos.y, text: edge.data("tip") });
    });
    cy.on("mousemove", "edge", (evt) => {
      const pos = evt.renderedPosition;
      if (pos) setTip((t) => (t ? { ...t, x: pos.x, y: pos.y } : t));
    });
    cy.on("mouseout", "edge", (evt) => {
      evt.target.removeClass("hover");
      setTip(null);
    });
    return () => cy.destroy();
  }, [data, maxW, latest, latestPeople, names, degrees]);

  return (
    <div>
      <div className="legend">
        <span>
          <span className="swatch" style={{ background: HISTORY_EDGE }} />
          past meetings (thicker = more)
        </span>
        <span>
          <span className="swatch" style={{ background: LATEST }} />
          latest round's pairs
        </span>
        <span>dashed ring = sat out latest round</span>
        <span>hover an edge for its count</span>
      </div>
      <div className="graph-wrap">
        <div
          ref={container}
          className="graph"
          data-testid="graph"
          role="img"
          aria-label={`Connection network of ${data.nodes.length} people and ${data.edges.length} pairs who have met. Details follow the graph.`}
        />
        {tip && (
          <div
            className="tooltip"
            style={{ left: tip.x, top: tip.y }}
            role="tooltip"
          >
            {tip.text}
          </div>
        )}
      </div>
      <details className="graph-accessible-summary">
        <summary>Read connection details</summary>
        <ul>
          {data.edges.map((edge) => (
            <li key={pairKey(edge.a, edge.b)}>
              {names.get(edge.a)} – {names.get(edge.b)}: met {edge.w}×
              {latest.has(pairKey(edge.a, edge.b)) ? " (latest round)" : ""}
            </li>
          ))}
        </ul>
      </details>
    </div>
  );
}

const CELL = 22;

function HeatmapView({ data }: { data: GraphData }) {
  const [tip, setTip] = useState<Tip | null>(null);
  const { w, maxW, latest } = useMemo(() => {
    const w = new Map(data.edges.map((e) => [pairKey(e.a, e.b), e.w]));
    const latest = latestPairKeys(data);
    return { w, maxW: Math.max(0, ...data.edges.map((e) => e.w)), latest };
  }, [data]);

  const nodes = data.nodes;
  const longest = Math.max(4, ...nodes.map((n) => n.name.length));
  const margin = Math.min(160, longest * 7 + 12);
  const size = margin + nodes.length * CELL + 4;

  const steps = Array.from({ length: maxW + 1 }, (_, i) => i);

  return (
    <div>
      <div className="legend">
        <span>
          times grouped together:
          {steps.map((s) => (
            <span key={s} style={{ marginLeft: 6 }}>
              <span
                className="swatch"
                style={{
                  background: heatColor(s, maxW),
                  height: 12,
                  width: 12,
                  border: "1px solid #dee2e6",
                }}
              />
              {s}
            </span>
          ))}
        </span>
        <span>
          <span
            className="swatch"
            style={{
              background: "transparent",
              outline: `2px solid ${LATEST}`,
              height: 10,
              width: 10,
            }}
          />
          latest round
        </span>
      </div>
      {nodes.length === 0 ? (
        <p className="muted">No people yet.</p>
      ) : (
        <div className="heatmap-scroll graph-wrap">
          <svg
            className="heatmap"
            width={size}
            height={size}
            role="img"
            aria-label="Heatmap of how many times each pair has met"
            onMouseLeave={() => setTip(null)}
          >
            {nodes.map((n, i) => (
              <g key={`lbl-${n.id}`}>
                <text
                  x={margin - 6}
                  y={margin + i * CELL + CELL / 2 + 4}
                  textAnchor="end"
                >
                  {n.name}
                </text>
                <text
                  transform={`translate(${margin + i * CELL + CELL / 2 + 4}, ${margin - 6}) rotate(-60)`}
                  textAnchor="start"
                >
                  {n.name}
                </text>
              </g>
            ))}
            {nodes.map((row, i) =>
              nodes.map((col, j) => {
                if (i === j) return null;
                const key = pairKey(row.id, col.id);
                const count = w.get(key) ?? 0;
                const isLatest = latest.has(key);
                const x = margin + j * CELL;
                const y = margin + i * CELL;
                const text = `${row.name} – ${col.name}: met ${count}×${isLatest ? " (latest round)" : ""}`;
                return (
                  <rect
                    key={`${row.id}-${col.id}`}
                    className="cell"
                    tabIndex={0}
                    role="img"
                    aria-label={text}
                    data-testid={`cell-${row.id}-${col.id}`}
                    x={x + 1}
                    y={y + 1}
                    width={CELL - 2}
                    height={CELL - 2}
                    rx={2}
                    fill={heatColor(count, maxW)}
                    stroke={isLatest ? LATEST : undefined}
                    strokeWidth={isLatest ? 2.5 : undefined}
                    onMouseEnter={() => setTip({ x: x + CELL / 2, y, text })}
                    onFocus={() => setTip({ x: x + CELL / 2, y, text })}
                    onBlur={() => setTip(null)}
                  >
                    <title>{text}</title>
                  </rect>
                );
              }),
            )}
          </svg>
          {tip && (
            <div
              className="tooltip"
              style={{ left: tip.x, top: tip.y }}
              role="tooltip"
            >
              {tip.text}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function VisualizerPage() {
  const [data, setData] = useState<GraphData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState<"graph" | "heatmap">("graph");

  const switchTab = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const next =
      event.key === "Home"
        ? "graph"
        : event.key === "End"
          ? "heatmap"
          : tab === "graph"
            ? "heatmap"
            : "graph";
    setTab(next);
    document.getElementById(`tab-${next}`)?.focus();
  };

  useEffect(() => {
    let active = true;
    let pending = false;
    const refresh = async () => {
      if (pending) return;
      pending = true;
      try {
        const next = await api.graph();
        if (active) {
          setData((previous) => JSON.stringify(previous) === JSON.stringify(next) ? previous : next);
          setError("");
        }
      } catch (err) {
        if (active) setError((err as Error).message);
      } finally { pending = false; }
    };
    void refresh();
    const timer = window.setInterval(() => void refresh(), 15000);
    window.addEventListener("focus", refresh);
    return () => { active = false; window.clearInterval(timer); window.removeEventListener("focus", refresh); };
  }, []);

  return (
    <section className="connections-page">
      <div className="page-heading">
        <div>
          <p className="eyebrow">A little closer, one conversation at a time</p>
          <h1>Connections</h1>
          <p className="muted">
            A living picture of the people who've shared a table.
          </p>
          <h2 className="sr-only">Interaction history</h2>
        </div>
        <span className="handwritten">Watch your circle grow.</span>
      </div>
      <div className="connections-toolbar">
        <div className="tabs" role="tablist" aria-label="Connection view">
          <button
            id="tab-graph"
            role="tab"
            aria-controls="connection-panel"
            tabIndex={tab === "graph" ? 0 : -1}
            onKeyDown={switchTab}
            aria-selected={tab === "graph"}
            onClick={() => setTab("graph")}
          >
            Graph
          </button>
          <button
            id="tab-heatmap"
            role="tab"
            aria-controls="connection-panel"
            tabIndex={tab === "heatmap" ? 0 : -1}
            onKeyDown={switchTab}
            aria-selected={tab === "heatmap"}
            onClick={() => setTab("heatmap")}
          >
            Heatmap
          </button>
        </div>
        {data && (
          <p className="muted small">
            {data.nodes.length} people · {data.edges.length} pairs have met
            {data.latest_round_id !== null &&
              ` · latest round #${data.latest_round_id}`}
          </p>
        )}
      </div>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {!data && !error && <p className="loading-state">Loading…</p>}
      {data && (
        <div
          id="connection-panel"
          role="tabpanel"
          aria-labelledby={`tab-${tab}`}
        >
          {data.nodes.length === 0 ? (
            <div className="empty-state">
              <EmptyTable />
              <p className="muted">
                No people yet. Add people on the Roster page.
              </p>
              <Link to="/" className="text-link">
                Set your table ↗
              </Link>
            </div>
          ) : data.latest_round_id === null && data.edges.length === 0 ? (
            <div className="empty-state">
              <EmptyTable />
              <p className="muted">
                No confirmed rounds yet. Confirm a round to build interaction
                history.
              </p>
              <Link to="/" className="text-link">
                Start a conversation ↗
              </Link>
            </div>
          ) : tab === "graph" ? (
            <GraphView data={data} />
          ) : (
            <HeatmapView data={data} />
          )}
        </div>
      )}
    </section>
  );
}
