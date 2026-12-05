import { useEffect, useMemo, useRef, useState } from "react";
import cytoscape from "cytoscape";
import { api, type GraphData } from "../api";

// Black string shows connections; clay marks the latest round.
const RAMP = ["#e6edcf", "#cbdca8", "#acc77f", "#83a95d", "#5e8a47", "#416b3b", "#285837"];
const ZERO_FILL = "#f2f1e7";
const LATEST = "#d33a42";
const STRING = "#20271f";

const pairKey = (a: number, b: number) => (a < b ? `${a}-${b}` : `${b}-${a}`);

/** Every pair that shared a group in the latest round. */
function latestPairKeys(data: GraphData): Set<string> {
  const keys = new Set<string>();
  for (const g of data.latest_round_groups) {
    for (let i = 0; i < g.length; i++) for (let j = i + 1; j < g.length; j++) keys.add(pairKey(g[i], g[j]));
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

  useEffect(() => {
    if (!container.current) return;
    const latest = latestPairKeys(data);
    const names = new Map(data.nodes.map((n) => [n.id, n.name]));
    const cy = cytoscape({
      container: container.current,
      elements: [
        ...data.nodes.map((n) => ({
          data: { id: String(n.id), label: n.name },
          classes: n.active ? "" : "inactive",
        })),
        // Only w > 0 edges exist in the payload; zero-weight pairs are never drawn.
        ...data.edges.map((e) => ({
          data: {
            id: `e${pairKey(e.a, e.b)}`,
            source: String(e.a),
            target: String(e.b),
            w: e.w,
            curveDistance:
              ((e.a * 17 + e.b * 31) % 2 === 0 ? 1 : -1) * (42 + (e.w % 3) * 18),
            // Keep repeat counts visible without overpowering the graph.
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
            "background-color": "#365a3b",
            color: "#20271f",
            "font-family": '"Gill Sans", "Avenir Next", sans-serif',
            "font-size": 18,
            "text-valign": "top",
            "text-margin-y": -6,
            width: 18,
            height: 18,
            "text-background-color": "#fffdf6",
            "text-background-opacity": 0.8,
            "text-background-padding": "1px",
          },
        },
        { selector: "node.inactive", style: { "background-color": "#b9b9a8", color: "#737767" } },
        {
          selector: "edge.meeting",
          style: {
            width: "data(width)",
            "line-color": STRING,
            "curve-style": "unbundled-bezier",
            "control-point-distances": "data(curveDistance)",
            "control-point-weights": 0.5,
            opacity: 0.95,
          },
        },
        { selector: "edge.meeting.latest", style: { "line-color": LATEST, opacity: 1, "z-index": 10 } },
        { selector: "edge.meeting.hover", style: { "line-color": "#20271f", opacity: 1 } },
      ],
      // A deterministic circle layout starts with visible space between every name.
      layout: {
        name: "circle",
        animate: false,
        fit: true,
        padding: 80,
        avoidOverlap: true,
        nodeDimensionsIncludeLabels: true,
        spacingFactor: 2.1,
      },
      wheelSensitivity: 0.3,
    });
    cy.on("mouseover", "edge.meeting", (evt) => {
      const edge = evt.target;
      edge.addClass("hover");
      const pos = evt.renderedPosition ?? edge.renderedMidpoint();
      setTip({ x: pos.x, y: pos.y, text: edge.data("tip") });
    });
    cy.on("mousemove", "edge.meeting", (evt) => {
      const pos = evt.renderedPosition;
      if (pos) setTip((t) => (t ? { ...t, x: pos.x, y: pos.y } : t));
    });
    cy.on("mouseout", "edge.meeting", (evt) => {
      evt.target.removeClass("hover");
      setTip(null);
    });
    return () => cy.destroy();
  }, [data, maxW]);

  return (
    <div>
      <div className="legend">
        <span>
          <span className="swatch" style={{ background: STRING, height: 8, width: 20 }} />
          confirmed meetings (thicker = more)
        </span>
        <span>
          <span className="swatch" style={{ background: LATEST }} />
          latest round
        </span>
        <span>dashed ring = sat out latest round</span>
        <span>hover an edge for its count</span>
      </div>
      <div className="graph-wrap">
        <div ref={container} className="graph" data-testid="graph" />
        {tip && (
          <div className="tooltip" style={{ left: tip.x, top: tip.y }} role="tooltip">
            {tip.text}
          </div>
        )}
      </div>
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
                style={{ background: heatColor(s, maxW), height: 12, width: 12, border: "1px solid #dee2e6" }}
              />
              {s}
            </span>
          ))}
        </span>
        <span>
          <span className="swatch" style={{ background: "transparent", outline: `2px solid ${LATEST}`, height: 10, width: 10 }} />
          latest round
        </span>
      </div>
      {nodes.length === 0 ? (
        <p className="muted">no people yet.</p>
      ) : (
        <div className="heatmap-scroll graph-wrap">
          <svg
            className="heatmap"
            width={size}
            height={size}
            role="img"
            aria-label="heatmap of how many times each pair has met"
            onMouseLeave={() => setTip(null)}
          >
            {nodes.map((n, i) => (
              <g key={`lbl-${n.id}`}>
                <text x={margin - 6} y={margin + i * CELL + CELL / 2 + 4} textAnchor="end">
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
                  >
                    <title>{text}</title>
                  </rect>
                );
              }),
            )}
          </svg>
          {tip && (
            <div className="tooltip" style={{ left: tip.x, top: tip.y }} role="tooltip">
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

  useEffect(() => {
    api
      .graph()
      .then(setData)
      .catch((err: Error) => setError(err.message));
  }, []);

  return (
    <section className="card">
      <h1>interaction history</h1>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === "graph"} onClick={() => setTab("graph")}>
          graph
        </button>
        <button role="tab" aria-selected={tab === "heatmap"} onClick={() => setTab("heatmap")}>
          heatmap
        </button>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {!data && !error && <p>loading…</p>}
      {data && (
        <>
          <p className="muted small">
            {data.nodes.length} people · {data.edges.length} pairs have met
            {data.latest_round_id !== null && ` · latest round #${data.latest_round_id}`}
          </p>
          {data.nodes.length === 0 ? (
            <p className="muted">no people yet. add people on the roster page.</p>
          ) : data.latest_round_id === null && data.edges.length === 0 ? (
            <p className="muted">no confirmed rounds yet. confirm a round to build interaction history.</p>
          ) : (
            tab === "graph" ? <GraphView data={data} /> : <HeatmapView data={data} />
          )}
        </>
      )}
    </section>
  );
}
