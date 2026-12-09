# ChurchVision AI — milestone 1

A small, privacy-first foundation for **anonymous people detection** from one demo video or one authorized RTSP camera. The React dashboard distinguishes a real annotated stream from its illustrative sample preview. This milestone does not identify people, recognize faces, save frames, or provide production authentication.

## Architecture

```text
React + Vite dashboard
    ├── GET /api/detection/status (live counters)
    ├── POST /api/detection/start, /stop
    └── GET /api/detection/stream (annotated MJPEG; no-store)
                 │
FastAPI ─ OpenCV capture ─ YOLO person class (class 0) ─ centroid tracker
                 │
SQLite: churches, role-ready church_users, cameras, aggregate detection_sessions
```

Video is read and annotated in backend memory. The API streams the current JPEG frames; it does not write frames or clips to disk. SQLite records camera permission metadata and aggregate counts when a session is stopped, not images, face templates, embeddings, or person identities. The basic centroid tracker is temporary and in-memory; its unique-person estimate can overcount when someone leaves view and returns.

## File map

| Location | Purpose |
|---|---|
| `backend/app/main.py` | FastAPI health, camera permission checks, session and MJPEG endpoints |
| `backend/app/detection.py` | OpenCV/YOLO worker, anonymous centroid tracker, in-memory stream |
| `backend/app/models.py` | SQLite schema for churches, role-ready staff, cameras, and aggregate sessions |
| `backend/app/database.py` | SQLAlchemy engine and session dependency |
| `backend/tests/test_api.py` | API health and permission tests |
| `frontend/src/App.tsx` | Live camera dashboard and separate sample-preview state |
| `frontend/src/styles.css` | Responsive dashboard styling |
| `backend/.env.example` | Backend configuration template |

## Run locally (Windows PowerShell)

Use Python 3.10–3.13 and Node.js 20+. The first YOLO run downloads the configured model weights (`yolo11n.pt` by default), so allow network access for that initial setup.

1. Prepare the backend:

   ```powershell
   cd backend
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   Copy-Item .env.example .env
   ```

2. Put one demo video (MP4 or AVI) at `backend\demo.mp4`, matching `DEMO_VIDEO_PATH=./demo.mp4` in `.env`. This local video is not included in git or copied into the database.

3. Start the API in the activated backend terminal:

   ```powershell
   uvicorn app.main:app --reload
   ```

4. In a second terminal, start the dashboard:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

   Open the Vite URL (normally `http://localhost:5173`). Select **Start demo video** to see real YOLO detections and anonymous counts. Without a configured video, the API reports a clear configuration error; the labeled sample illustration remains a mock and is never presented as detection output.

## Configure authorized CCTV

Set `CAMERA_URL` in the backend environment to an RTSP URL, for example `rtsp://camera-host:554/path`. Use a dedicated read-only account, keep credentials out of source control, and do not expose this URL to the browser. After obtaining documented church authorization, set `CHURCH_CAMERA_PERMISSION_GRANTED=true` on the backend, restart it, then check the dashboard permission confirmation and select **Start authorized CCTV**. Both the UI confirmation and server-side setting are required. The API accepts only the configured RTSP source rather than arbitrary client URLs.

## API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/health` | Basic API health |
| `GET` | `/api/cameras` | Camera labels and permission state (never source URLs) |
| `GET` | `/api/detection/status` | Active/unique estimate and session state |
| `POST` | `/api/detection/start` | Start `{"source":"demo"}` or `{"source":"live","permission_confirmed":true}` |
| `POST` | `/api/detection/stop` | Stop processing and persist anonymous aggregate counts |
| `GET` | `/api/detection/stream` | Live annotated MJPEG frames; only available during a session |

## Test

From `backend` with its virtual environment activated:

```powershell
python -m pytest
```

Build the dashboard from `frontend`:

```powershell
npm run build
```

## Debugging

- **API unreachable:** confirm `uvicorn` is running on port 8000 and check `http://127.0.0.1:8000/api/health`.
- **Demo source unavailable:** verify `DEMO_VIDEO_PATH` points to a readable local video file. The API deliberately does not substitute sample UI for real detections.
- **Camera permission rejected:** both `CHURCH_CAMERA_PERMISSION_GRANTED=true` and the dashboard confirmation are required for `live`.
- **No frames / stream error:** check backend output, RTSP reachability from the backend host, camera credentials, and the camera's stream profile. The RTSP URL is intentionally omitted from API responses.
- **Slow first start:** YOLO may be downloading model weights; check backend network access and available disk space. CPU inference can be slow.
- **Wrong people count:** this is a basic centroid tracker, not a persistent identity system. Occlusion, scene changes, and people exiting/re-entering can cause count errors.

### Milestone boundary

Authentication, deployment hardening, camera administration, migrations, retention configuration, calibration, and more robust anonymous tracking are not included. `church_users.role` is schema groundwork only; no login or authorization is claimed. Obtain camera permission before use and follow local privacy, notice, and data-governance requirements.