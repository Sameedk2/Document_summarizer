# Marginalia: frontend

React + TypeScript frontend for the AI Document Summarizer backend (`../backend`).
It talks to the real API only: no mocks, no duplicated backend logic.

## Run it

```bash
# 1. backend (from ../backend), with your key
XAI_API_KEY=... uvicorn app.main:create_app --factory --port 8000

# 2. frontend
cd frontend
npm install
npm run dev            # http://localhost:5173
```

In development Vite proxies `/api` and `/health` to `http://localhost:8000`, so there is no CORS
setup. Other scripts: `npm run build`, `npm run preview`, `npm run typecheck`, `npm test`.

## What the backend does and does not provide (so the UI matches it)

| Backend reality | Frontend behaviour |
|---|---|
| `POST /api/v1/documents/upload`, `GET /documents/{id}`, `POST /documents/{id}/summarize`, `GET /documents/{id}/summary`, `GET /health` | One typed function each in `src/lib/api/documents.ts` |
| **No authentication** | `src/lib/auth.ts` attaches a bearer token if one is set (`VITE_API_TOKEN` or the access dialog) and opens the dialog on any 401/403. Dormant until a gateway or backend auth exists |
| **No "list documents" endpoint** | `src/lib/library.ts` remembers uploads in this browser's `localStorage`; live status is fetched per document, only for rows in view (stays inside the rate limit) |
| Summarization is one blocking call, no progress events | Honest indeterminate state with elapsed time; the page also polls `status: processing` so a reload mid-run recovers |
| Documents live in server memory | A 404 on a remembered document shows "Not on the server" and offers removal |
| Error envelope `{error: {code, message, request_id, details}}` and `Retry-After` | `describeError` gives every code specific copy; request IDs are copyable; rate-limit errors count down |

## Architecture

```
src/
  config.ts                  env + limits (single source)
  lib/api/                   client.ts (fetch, XHR upload, timeouts, error mapping)
                             documents.ts (the endpoint list), errors.ts, types.ts (mirror backend schemas)
  lib/                       auth, library store, formatting, markdown export
  hooks/                     TanStack Query hooks, upload state machine, theme, timers
  components/ui|layout|...   primitives and feature components
  pages/                     Home, Document, Library, NotFound (lazy-loaded routes)
```

Components never call `fetch`; they use hooks, and hooks use `api`.

## Design system (SKILL.md)

Design read: AI document summarizer for professionals who must verify what they read, in an
editorial "blue pencil" language, on Tailwind v4 + Geist + Motion + Phosphor.
Dials: variance 7, motion 5, density 4.

- One accent (blue pencil, `#2a45c9` light / `#8fa5ff` dark); cool paper and navy ink, not cream or pure black
- Light and dark themes via tokens, following the system setting with a manual toggle
- Shape rule: pills for actions and chips, 12px controls and nested regions, 20px surfaces
- Geist only; no all-caps labels, no mono data labels, no middle dots, no em dashes, no arrows in buttons
- The one memorable element: summaries read like a proof, with a sticky "Sources" margin beside the prose
- Motion is limited to responses to actions (drop zone, sliding selection, copy confirmation) and one
  reveal when a summary arrives; `prefers-reduced-motion` is honoured
- Accessibility: skip link, native radio/checkbox/dialog/details semantics, visible focus, live regions

Known deviations from SKILL.md: it scopes itself to landing pages and says dashboards and product UI
are out of scope, so the "real photography" rule is not applied; there are no images in this build.

## Production

`npm run build` outputs `dist/`. Either serve `dist/` and the API behind one reverse proxy (no config
needed), or set `VITE_API_BASE_URL` at build time and add the site's origin to the backend's
`CORS_ALLOW_ORIGINS`. The SPA needs a fallback to `index.html` for client-side routes.
