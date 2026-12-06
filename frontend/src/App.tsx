import { lazy, Suspense } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import RosterPage from "./pages/Roster";
import HistoryPage from "./pages/History";
import SlackPage from "./pages/Slack";

// Cytoscape is large; load the visualizer only when it is opened.
const VisualizerPage = lazy(() => import("./pages/Visualizer"));

export default function App() {
  const location = useLocation();
  return (
    <div className="app">
      <a className="skip-link" href="#main">
        Skip to content
      </a>
      <header className="topbar">
        <Link className="brand" to="/" aria-label="KFN home">
          kfn.
        </Link>
        <nav aria-label="Main navigation">
          <NavLink
            to="/"
            end
            className={({ isActive }) =>
              isActive && !location.hash ? "active" : ""
            }
          >
            This round
          </NavLink>
          <Link
            to="/#attendance"
            className={
              location.pathname === "/" && location.hash === "#attendance"
                ? "active"
                : ""
            }
          >
            Roster
          </Link>
          <NavLink to="/history">History</NavLink>
          <NavLink to="/visualize" aria-label="Visualizer">
            Connections
          </NavLink>
          <NavLink to="/slack">Slack</NavLink>
        </nav>
        <span className="brand-caption">K furthest neighbors</span>
      </header>
      <main id="main" tabIndex={-1}>
        <Suspense fallback={<p className="loading-state">Loading…</p>}>
          <Routes>
            <Route path="/" element={<RosterPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/visualize" element={<VisualizerPage />} />
            <Route path="/slack" element={<SlackPage />} />
            <Route path="*" element={<p>Page not found.</p>} />
          </Routes>
        </Suspense>
      </main>
      <footer className="site-footer">
        <span className="handwritten">A little further, a little closer.</span>
        <span className="eyebrow">KFN / Meet someone new</span>
      </footer>
    </div>
  );
}
