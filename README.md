# Sales Copilot

Sales Copilot is a local FastAPI + React application for asking role-scoped questions against the Apex Dynamics sales workbook. The backend loads Excel data into SQLite, applies RBAC by selected employee, routes chat questions to analytics tools, and returns answers plus rows for the frontend chat UI.

The workbook included in `data/` is synthetic demo data for local testing and product demos. It does not contain real customer or employee records.

## Project Structure

```text
chatbot/
  backend/
    app/
      main.py              FastAPI app and API routes
      database.py          SQLite SQLAlchemy connection
      models.py            SQLAlchemy models
      orchestrator.py      Rule-based chat router
      scope_resolver.py    RBAC and message scope logic
      tools/               Analytics tools
    scripts/
      load_excel.py        Loads Excel data into SQLite
    requirements.txt
    sales_copilot.db       Generated SQLite database
  data/
    Apex_Dynamics_Sales_Trailing4Q.xlsx
  frontend/
    src/
    package.json
    vite.config.js
    .env
```

## Prerequisites

- Python 3.11 or newer
- Node.js 20.19+ or 22.12+ recommended for Vite
- npm
- The workbook must exist at:

```text
data/Apex_Dynamics_Sales_Trailing4Q.xlsx
```

## Backend Setup

From the project root:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

On macOS/Linux:

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Load the Excel Data

Run this after installing backend dependencies:

```powershell
cd backend
.\venv\Scripts\python.exe scripts\load_excel.py
```

On macOS/Linux:

```bash
cd backend
python scripts/load_excel.py
```

This creates or replaces:

```text
backend/sales_copilot.db
```

The loader creates:

- `sales_transactions`
- `employees`
- indexes for sales rep, manager, regional director, region, quarter, customer, and product

## Run the Backend

From `backend/` with the virtual environment active:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Backend URLs:

- Health check: `http://127.0.0.1:8000/health`
- Users: `http://127.0.0.1:8000/users`
- Chat: `POST http://127.0.0.1:8000/chat`
- API docs: `http://127.0.0.1:8000/docs`

Example chat request:

```json
{
  "user_email": "tyler.brooks@apexdemo.com",
  "message": "Show me a revenue summary"
}
```

## Frontend Setup

Open a second terminal from the project root:

```powershell
cd frontend
npm install
npm run dev
```

The frontend usually runs at:

```text
http://localhost:5173
```

The frontend `.env` is already configured for local development:

```text
VITE_API_BASE_URL=/api
```

Vite proxies `/api` to the backend at `http://127.0.0.1:8000`, so keep the backend running while using the frontend.

## Normal Run Order

1. Install backend dependencies.
2. Load the Excel workbook with `scripts/load_excel.py`.
3. Start FastAPI on port `8000`.
4. Install frontend dependencies.
5. Start Vite on port `5173`.
6. Open `http://localhost:5173`.
7. Select a user and ask questions.

## RBAC Behavior

The selected employee controls what data the chat can access:

- `SALES_REP`: only rows where `sales_rep = user.name`
- `SALES_MANAGER`: only rows where `sales_manager = user.name`
- `REGIONAL_DIRECTOR`: only rows where `regional_director = user.name`

If a user asks for another person or scope outside their access, tools should return a friendly no-data or no-access-style answer instead of showing fake zero metrics.

## Supported Question Areas

The router currently supports rule-based analytics for:

- Revenue summaries
- Revenue trends
- Customer performance
- Customer growth and slowdown
- Product performance
- Product growth
- Team and org performance
- Region performance
- Invoice summaries and largest invoices
- Delivery performance
- Pricing, discount, rebate, and realization summaries
- Contribution and concentration summaries
- Morning briefing summaries

This project does not use an LLM yet. Routing is handled by `backend/app/orchestrator.py`.

## Useful Maintenance Commands

Audit suggested follow-up routing:

```powershell
cd backend
.\venv\Scripts\python.exe scripts\audit_routing.py
```

Build the frontend:

```powershell
cd frontend
npm run build
```

Run frontend lint:

```powershell
cd frontend
npm run lint
```

## Troubleshooting

### Frontend says `Failed to fetch`

Check that the backend is running:

```text
http://127.0.0.1:8000/health
```

Also confirm `frontend/.env` contains:

```text
VITE_API_BASE_URL=/api
```

### No employees appear in the user selector

Run the Excel loader again:

```powershell
cd backend
.\venv\Scripts\python.exe scripts\load_excel.py
```

Then restart the backend.

### Vite complains about Node version

Upgrade Node.js to `20.19+` or `22.12+`, then reinstall frontend dependencies:

```powershell
cd frontend
npm install
npm run dev
```

### Vite reports missing optional native dependency

This can happen after a partial npm install. Reinstall dependencies:

```powershell
cd frontend
npm install
```

If it still fails, remove `node_modules` and `package-lock.json`, then run `npm install` again.

### Python launcher or virtualenv is broken

Create a fresh virtual environment:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If Windows opens the Microsoft Store for Python, install Python from `python.org` or disable the Windows App Execution Alias for Python.

## Notes for Future Development

- Keep suggested follow-up questions limited to 3-4 items.
- Only show follow-ups that map to real tool behavior.
- When adding a new follow-up, run `backend/scripts/audit_routing.py`.
- If adding a new analytics intent, update both `orchestrator.py` and the relevant tool suggestions.
- Keep the frontend answer-first: short natural answer, optional rows below, and follow-up chips after the assistant response.
