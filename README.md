# CargoSphere 360

**Import cargo visibility and logistics operations platform** — CAP 490 Capstone Project, Presidential Graduate School.

A responsive web application for a Nepal-based logistics company that **imports only**. It follows each customer-owned package from import booking → QR labelling → shared (multi-customer) trip → border/customs milestones → Nepal warehouse receiving → customer inventory → domestic delivery.

> GPS shows a vehicle's *last reported location* only. It is not proof of package location or customs clearance. Customs records are an internal coordination tool and do not replace licensed customs agents or government systems.

## Tech stack
| Layer | Technology |
|---|---|
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| Backend | Python, Django 5, Django REST Framework, JWT auth |
| Database | PostgreSQL (SQLite fallback for quick local demo) |
| QR | `qrcode` (server-side PNG labels) |

## Modules
| Module | What it does |
|---|---|
| Users & roles | Admin, operations, origin, customs, driver, warehouse, delivery; role + object-level access |
| Customers & suppliers | Customer contacts and overseas supplier records |
| Import bookings | Unique booking number, customer, supplier, origin, Nepal destination, goods, references |
| Packages & QR | Unique package code + high-entropy QR value per package; bulk registration; QR label PNG |
| Trips & consolidation | Packages from many customers on one trip; a booking can be split across trips; capacity check; a package cannot be on two active trips (`TripPackage` junction) |
| GPS & checkpoints | Assigned driver only, active trip only, explicit consent; offline queue with de-duplicated `client_event_id`; stale-location flag |
| Customs & documents | Checklist/status (pending → cleared/on hold); **every status change requires an evidence note** and is kept in history; private uploads (PDF/JPG/PNG, 10 MB) |
| Warehouse | Scan against manifest: received / damaged / extra; closing receiving marks unscanned packages missing; exception list |
| Customer inventory & delivery | Per-customer stock; deliveries with partial completion (undelivered stay pending) and proof of delivery |
| Public tracking | Booking-scoped, high-entropy, expiring and revocable link showing approved events only |
| Audit & reports | Audit log of create/update/assignment/status actions; no silent deletes; operations dashboard |

There is deliberately **no export workflow** (paper scope).

## Run locally

### Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# optional PostgreSQL: docker compose up -d  (from repo root) and export POSTGRES_* vars from .env.example
python manage.py makemigrations core
python manage.py migrate
python manage.py seed_demo        # synthetic demo data
python manage.py test core        # scenarios from paper Table 6
python manage.py runserver
```

### Frontend
```bash
cd frontend
npm install
npm run dev        # http://localhost:5173 (proxies /api to :8000)
```

### Demo logins (password `demo12345`)
`admin`, `ops`, `origin`, `customs`, `driver1`, `warehouse`, `delivery`

Use `driver1` on a phone browser to test the driver screen (GPS needs HTTPS or localhost).

## Main API endpoints
```
POST /api/auth/token/                         login (JWT)
GET  /api/dashboard/
CRUD /api/customers/ /api/suppliers/ /api/bookings/ /api/packages/ /api/trucks/ /api/trips/ /api/warehouses/
POST /api/packages/bulk_register/             {booking, count, weight_kg}
GET  /api/packages/{id}/qr/                   PNG label
GET  /api/packages/scan/?value=               lookup + history
POST /api/trips/{id}/assign_packages/         {package_ids}
POST /api/trips/{id}/load_scan/               {value}
POST /api/trips/{id}/checkpoint/              {kind: departed|border_arrived}
POST /api/trips/{id}/gps/                     point or list (offline queue)
POST /api/customs/{id}/set_status/            {status, evidence_note}
POST /api/warehouse-movements/receive_scan/   {trip, value, condition, storage_location}
POST /api/warehouse-movements/close_receiving/{trip}
POST /api/deliveries/                         {customer, address, package_ids}
POST /api/deliveries/{id}/complete/           delivered_ids, recipient_name, proof_of_delivery
POST /api/bookings/{id}/tracking_link/        create public link
GET  /api/track/{token}/                      public, no login
```

## Implemented vs planned
**Implemented in this prototype:** everything in the module table above.
**Planned (paper Phase 5, not built):** embedded live map, in-browser camera QR scanning (manual/USB scanner entry works now), ETA/delay prediction, geofences, truck capacity planning, billing, accounting/messaging/customs integrations, multi-language UI.

## Security notes
- Secrets via environment variables (`.env.example`), never committed.
- HTTPS enforced when `DJANGO_DEBUG=0` (SSL redirect, secure cookies, HSTS).
- Uploaded files stored outside the public web root, type and size validated.
- Drivers only see their own trips; delivery staff only their own deliveries.
