import { lazy, Suspense } from "react";
import { NavLink, Route, Routes } from "react-router-dom";
import RosterPage from "./pages/Roster";
import HistoryPage from "./pages/History";

// Cytoscape is large; load the visualizer only when it is opened.
const VisualizerPage = lazy(() => import("./pages/Visualizer"));

export default function App() {
  return (
    <div className="app">
      <header className="topbar">
        <span className="brand">KFN</span>
        <nav>
          <NavLink to="/" end>
            roster &amp; round
          </NavLink>
          <NavLink to="/history">history</NavLink>
          <NavLink to="/visualize">visualizer</NavLink>
        </nav>
      </header>
      <main>
        <Suspense fallback={<p>loading…</p>}>
          <Routes>
            <Route path="/" element={<RosterPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/visualize" element={<VisualizerPage />} />
            <Route path="*" element={<p>page not found.</p>} />
          </Routes>
        </Suspense>
      </main>
    </div>
  );
}
