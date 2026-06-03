# Basketball Analyst (Frontend)

This frontend is a React + Vite single-page app for visualizing detections produced by the backend.

Scope:

- The project analyzes video input of an individual player.
- It does not provide team-level or full game analytics.

Backend contract:

- `GET /api/health` -> `{ status: "healthy" }`
- `GET /api/model-info` -> `{ model, task, classes, total_classes }`
- `POST /api/analyze-video` -> `{ status, shots_taken, shots_made, frames_processed, output_video, config, warnings }`

Development:

- Run the backend on port `5050`.
- Run the frontend dev server on port `5051`.
- Optional override for custom backend port: set `VITE_API_URL`, for example `VITE_API_URL=http://localhost:5001`.
- See `.env.example` for the frontend API override template.
