# SMART DICE RL: web frontend

Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS, Recharts and Framer Motion.
It renders the Overview, Game Playground, Algorithm Arena, Policy Explorer, Historical Research and About pages
and talks only to the FastAPI backend in `apps/api` (default `http://127.0.0.1:8000`, override with `NEXT_PUBLIC_API_URL`).

Setup, startup commands and troubleshooting are in the [root README](../../README.md).

```powershell
npm ci
npm run dev          # http://localhost:3000
npm run typecheck
npm run lint
npm run build
npm run test:e2e     # Playwright; needs the backend virtual environment, see the root README
```
