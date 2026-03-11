# SlopePrem Leaderboard Worker

This Worker provides the first custom leaderboard backend for the WebGL shell.

## Endpoints

- `GET /api/health`
- `GET /api/leaderboard?limit=15`
- `GET /api/player-best?name=Player`
- `POST /api/scores`

## Local Setup

1. `cd leaderboard-worker`
2. `npm install`
3. Create a D1 database:
   `npx wrangler d1 create slopeprem-leaderboard`
4. Copy the returned `database_id` into `wrangler.jsonc`
5. Run the schema locally:
   `npm run db:migrate`
6. Start the Worker:
   `npm run dev`

The browser shell will call `/api/...` on the current origin by default.
For local development against a separate Worker URL, set:

`window.SLOPE_LEADERBOARD_API = 'http://127.0.0.1:8787';`

before the main script runs, or inject it from a small inline script above the game shell.

## Current Score Capture Status

The frontend now starts probing score state from:

- known score globals if Unity exposes them
- browser localStorage keys containing score values
- Unity's `/idbfs` IndexedDB store using a text-pattern scan

That capture path is intentionally conservative and should be treated as the first pass. If the runtime stores the final score in a binary PlayerPrefs payload, the next step is to replace the text scan with a format-aware parser or add a direct game-over bridge.