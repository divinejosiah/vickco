import { useCallback, useEffect, useState } from "react";

type Status = {
  running: boolean;
  session_id: string | null;
  source_kind: "demo" | "live" | null;
  active_people: number;
  unique_people_estimate: number;
  peak_people_count: number;
  error: string | null;
};

const emptyStatus: Status = {
  running: false,
  session_id: null,
  source_kind: null,
  active_people: 0,
  unique_people_estimate: 0,
  peak_people_count: 0,
  error: null,
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  const body = await response.json();
  if (!response.ok) throw new Error(body.detail ?? "The API request failed.");
  return body as T;
}

export default function App() {
  const [status, setStatus] = useState<Status>(emptyStatus);
  const [permissionConfirmed, setPermissionConfirmed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const refresh = useCallback(async () => {
    try {
      const current = await request<Status>("/api/detection/status");
      setStatus(current);
      if (current.error) setMessage(current.error);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Cannot reach the API.");
    }
  }, []);

  useEffect(() => {
    void refresh();
    const timer = window.setInterval(() => void refresh(), 1500);
    return () => window.clearInterval(timer);
  }, [refresh]);

  async function start(source: "demo" | "live") {
    setBusy(true);
    setMessage("");
    try {
      await request("/api/detection/start", {
        method: "POST",
        body: JSON.stringify({ source, permission_confirmed: permissionConfirmed }),
      });
      await refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not start detection.");
    } finally {
      setBusy(false);
    }
  }

  async function stop() {
    setBusy(true);
    try {
      const stopped = await request<Status>("/api/detection/stop", { method: "POST" });
      setStatus(stopped);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not stop detection.");
    } finally {
      setBusy(false);
    }
  }

  const hasRealStream = status.running && Boolean(status.session_id);

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="/" aria-label="ChurchVision home">
          <span className="brand-mark">CV</span>
          <span>ChurchVision <b>AI</b></span>
        </a>
        <span className="privacy-chip"><span /> Anonymous by design</span>
      </header>

      <section className="intro">
        <div>
          <p className="eyebrow">MILESTONE 01 · CAMERA FOUNDATION</p>
          <h1>A clearer view of<br /><em>your gathering.</em></h1>
          <p className="lede">Anonymous people counting from an authorized camera feed. No face recognition, identity matching, or saved video.</p>
        </div>
        <div className="live-indicator">
          <span className={hasRealStream ? "pulse active" : "pulse"} />
          {hasRealStream ? "REAL DETECTION" : "PREVIEW MODE"}
        </div>
      </section>

      {message && <div className="notice" role="status">{message}</div>}

      <section className="dashboard">
        <div className="viewer-card">
          <div className="viewer-heading">
            <div>
              <span className="eyebrow">CAMERA VIEW</span>
              <h2>{hasRealStream ? `${status.source_kind === "live" ? "Live CCTV" : "Demo video"} · annotated` : "Camera preview"}</h2>
            </div>
            <span className={hasRealStream ? "state-tag real" : "state-tag sample"}>
              {hasRealStream ? "REAL" : "SAMPLE"}
            </span>
          </div>
          <div className={`video-stage ${hasRealStream ? "is-live" : ""}`}>
            {hasRealStream ? (
              <img src={`/api/detection/stream?session=${status.session_id}`} alt="Live annotated camera frames; people are outlined without identity labels" />
            ) : (
              <div className="sample-scene" aria-label="Illustrative sample visualization, not a camera image">
                <div className="scene-window" />
                <div className="scene-people">
                  <span className="person person-one"><i /><b /></span>
                  <span className="person person-two"><i /><b /></span>
                  <span className="person person-three"><i /><b /></span>
                </div>
                <div className="scene-caption"><span className="sample-dot" /> Illustrative preview · no camera connected</div>
              </div>
            )}
            {hasRealStream && <span className="frame-overlay">PERSON · ANONYMOUS</span>}
          </div>
          <div className="viewer-foot">
            <span><span className={hasRealStream ? "status-dot on" : "status-dot"} />{hasRealStream ? "Processing in memory" : "Waiting for a configured source"}</span>
            <span>{hasRealStream ? `Live · ${status.active_people} people visible` : "Sample UI only"}</span>
          </div>
        </div>

        <aside className="side-column">
          <div className="metric-card">
            <div className="metric-label">PEOPLE IN VIEW <span>LIVE</span></div>
            <div className="metric-number">{hasRealStream ? status.active_people : "—"}</div>
            <p>{hasRealStream ? "Anonymous detections in this frame" : "Connect a source to see detections"}</p>
          </div>
          <div className="metric-card">
            <div className="metric-label">UNIQUE ESTIMATE <span>SESSION</span></div>
            <div className="metric-number">{hasRealStream ? status.unique_people_estimate : "—"}</div>
            <p>Approximate, anonymous tracker count</p>
          </div>
          <div className="source-card">
            <span className="eyebrow">DETECTION SOURCE</span>
            <p>Choose the local demo clip or your preconfigured RTSP camera.</p>
            <button className="button primary" disabled={busy || status.running} onClick={() => void start("demo")}>
              Start demo video
            </button>
            <label className="permission">
              <input type="checkbox" checked={permissionConfirmed} onChange={(event) => setPermissionConfirmed(event.target.checked)} />
              <span>I confirm this church has authorized use of its camera for anonymous occupancy counting.</span>
            </label>
            <button className="button secondary" disabled={busy || status.running || !permissionConfirmed} onClick={() => void start("live")}>
              Start authorized CCTV
            </button>
            {status.session_id && (status.running || Boolean(status.error)) && (
              <button className="button stop" disabled={busy} onClick={() => void stop()}>Stop detection</button>
            )}
          </div>
        </aside>
      </section>

      <footer className="privacy-note">
        <span className="shield">✓</span>
        <p><b>Privacy-first processing.</b> Frames are processed in memory and streamed to this dashboard, not saved. Only anonymous session counts are recorded. The tracker is an estimate and may count a person again after they leave view.</p>
      </footer>
    </main>
  );
}
