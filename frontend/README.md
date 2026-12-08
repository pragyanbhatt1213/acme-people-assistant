# Acme People

Internal employee self-service chatbot for viewing your employee profile, leave balance, leave history, and leave policy.

## Running locally

```bash
npm install
npm run dev
npm test
```

## Switching to the real backend

The frontend defaults to an isolated mock client (`VITE_API_MODE=mock`). To connect to the real REST backend:

1. Create a `.env.local` file (or update your environment variables):

```env
VITE_API_MODE=http
VITE_API_BASE=/api/v1
```

2. Ensure the backend server is running on `http://localhost:8000` (Vite proxies `/api/*` requests to `http://localhost:8000` in development).
3. Restart `npm run dev` or rebuild with `npm run build`.
4. To remove the mock implementation entirely, delete `src/services/mock/` and remove the mock import in `src/services/api/index.ts`.
