# CI and deployment

The GitHub Actions workflow in `.github/workflows/ci.yml` runs on pushes and pull
requests. Its Python job installs `.[dev]` and runs pytest. Its web job uses the
committed npm lockfile, runs the frontend tests, and creates a production build.
A green build verifies that the code compiles; the live WebSocket still needs a
browser smoke test after deployment. GitHub Actions checks code but does not
publish this project or require deployment secrets.

## Hosting layout

- **Vercel:** the static React/Vite app from `web/`.
- **Render:** one Python web service running FastAPI and its WebSocket.

The browser sends `POST /api/runs` to Render, then opens
`/api/runs/{run_id}/stream` on the same Render service. Keeping both requests on
one web process matters because prepared runs currently live in that process's
memory. The Python simulation still determines all event times; hosting does
not change dispatch behavior.

## Set up the services

First, make the reviewed changes available on GitHub using your normal branch
and pull-request flow. Then:

1. In Render, create a **Blueprint** from this repository's `render.yaml`. It
   defines a free Python web service, installs the package, starts Uvicorn, and
   checks `/api/health`. The root `.python-version` selects Python 3.11. Once
   deployed, visit `https://<your-service>.onrender.com/api/health` and confirm
   it returns `{"status":"ok"}`. Record the service's HTTPS base URL.
2. In Vercel, import the same GitHub repository as a project. Set **Root
   Directory** to `web`, **Framework Preset** to Vite, and use the detected
   `npm run build` command and `dist` output directory. Set the Production
   environment variable `VITE_API_BASE` to the Render HTTPS base URL, with no
   trailing path. Build with Node.js 22. Deploy and record the Vercel URL.
3. In Render's service environment settings, set
   `DELIVERY_SIMULATOR_ALLOWED_ORIGINS` to the Vercel origin, for example
   `https://<your-project>.vercel.app` (no trailing slash or path). Redeploy
   or restart the service so FastAPI reads the new value. Multiple exact origins
   can be separated by commas; add a preview URL only if you intend to test it.
4. Open the Vercel site, start a short run, and check that drivers move and a
   `run_finished` result appears. A successful `/api/health` response or static
   frontend build alone does not verify the cross-origin POST and WebSocket.

`VITE_API_BASE` is a public browser build setting, not a secret. Vercel embeds
it in the built JavaScript. If it changes, redeploy the frontend. The allowed
origins setting belongs to the backend and takes effect when that process
restarts. Local development continues to use Vite's `/api` proxy; it does not
need either deployed URL.

## Free-tier and current design limits

Render's free service can spin down after 15 minutes without inbound traffic;
the next visitor may wait roughly a minute for it to wake. A service restart
loses prepared runs and can interrupt a live stream. The current in-memory run
store is suitable for a demo, but it is not durable and is not safe to scale
across multiple backend instances without shared storage or deterministic run
reconstruction. GitHub Actions checks run after you push; local checks do not
prove that the remote workflow has passed.
