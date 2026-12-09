# GramSetu — Localhost Setup (No Port Forwarding)

## 1. Backend .env configuration

Open:
```bash
code ~/Downloads/GramSetu/apps/api/.env
```

Set:
```env
BACKEND_CORS_ORIGINS=http://localhost:3000
```
Save using Cmd + S.

## 2. Frontend API URL

Check the current configuration:
```bash
cd ~/Downloads/GramSetu/apps/web
grep -RniE 'NEXT_PUBLIC_API_URL|API_BASE_URL|6767w77r-8000|localhost:8000' .env* src
```

If the frontend uses NEXT_PUBLIC_API_URL, set it to:
```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```
Only change the variable if the code actually uses it. Do not create a new variable blindly.

## 3. Start Backend — Terminal 1

```bash
cd ~/Downloads/GramSetu/apps/api
source venv312/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

## 4. Start Frontend — Terminal 2

```bash
cd ~/Downloads/GramSetu/apps/web
npm run dev
```

## 5. Localhost URLs

Frontend:
http://localhost:3000

Backend:
http://localhost:8000

Backend API documentation:
http://localhost:8000/docs

## 6. Dev Tunnel URLs (not needed for localhost)

Frontend:
https://6767w77r-3000.inc1.devtunnels.ms

Backend:
https://6767w77r-8000.inc1.devtunnels.ms

## 7. Disable Port Forwarding

1. Open VS Code.
2. Open the Ports panel.
3. Stop/remove forwarding entries for ports 3000 and 8000.
4. Keep both local terminals running.

IMPORTANT:
- Use localhost URLs on your Mac.
- Other people cannot access your localhost URLs.
- Use Dev Tunnels only when you want to share GramSetu remotely.
- Do not delete project files or database files when switching between localhost and Dev Tunnels.