# Kisan AI – Quick Start Guide

## Prerequisites
- Docker and Docker Compose installed
- Python 3.11+ (for local development)
- Node.js 18+ (for frontend development)

## 1. Setup Environment

```bash
# Clone repo
cd /home/dell/vedi/kisan-ai

# Copy environment file
cp .env.example .env

# Edit .env and add:
# - OPENAI_API_KEY (optional but recommended)
# - TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN (when ready to use Twilio)
```

## 2. Start Docker Services

```bash
# Start all services
docker-compose up -d

# Wait for services to start (30-60 seconds)
docker-compose logs -f backend

# You should see: "Application startup complete"
```

## 3. Check Services

- **Backend API**: http://localhost:8002
  - Health check: http://localhost:8002/health
  - API docs: http://localhost:8002/docs (Swagger)

- **Frontend**: http://localhost:3002
  - Dashboard, PDF upload, call logs

- **Database Admin**: http://localhost:8081
  - Login: root / root

- **MySQL**: localhost:3307

## 4. First Steps

1. **Upload a PDF** (http://localhost:3002/upload)
   - Click "Upload & Index" with an agricultural PDF
   - RAG will automatically chunk and embed it

2. **Check Dashboard** (http://localhost:3002)
   - View total farmers, calls, and messages

3. **Simulate a Call** (for testing without Twilio)
   ```bash
   curl -X POST http://localhost:8002/voice/incoming \
     -d "From=+911234567890&CallSid=test123"
   ```

## 5. Database Migrations

If you need to create new tables:

```bash
# Inside backend container
docker-compose exec backend bash

# Generate migration
alembic revision --autogenerate -m "your_change_name"

# Apply migration
alembic upgrade head
```

## 6. Logs & Debugging

```bash
# View all logs
docker-compose logs -f

# View only backend logs
docker-compose logs -f backend

# Stop all
docker-compose down

# Stop and remove volumes (WARNING: deletes DB data)
docker-compose down -v
```

## 7. API Endpoints Summary

### Voice (Twilio/Exotel)
- `POST /voice/incoming` – Incoming call
- `POST /voice/handle_response/{call_id}` – Handle farmer response
- `POST /voice/end_call/{call_id}` – End call

### PDF
- `POST /pdf/upload` – Upload PDF
- `GET /pdf/list` – List all PDFs
- `DELETE /pdf/delete/{filename}` – Delete PDF

### Admin
- `GET /admin/farmers` – All farmers
- `GET /admin/farmer/{id}` – Farmer details
- `GET /admin/calls` – All calls
- `GET /admin/statistics` – System stats

## 8. Troubleshooting

**"Connection refused to db"**
- Wait 30s for MySQL to start
- Check: `docker-compose ps`

**"Port already in use"**
- Change port in docker-compose.yml
- Example: `8002:8002` → `8003:8002`

**"Frontend can't reach backend"**
- Ensure `REACT_APP_API_URL` is correct
- Check CORS: backend allows all origins

**"Alembic migration failed"**
- Check MySQL is running: `docker-compose logs db`
- Reset: `docker-compose down -v && docker-compose up`

## 9. Development Workflow

### Backend Changes
```bash
# Backend files are mounted, auto-reloads
vim backend/app/routers/voice.py
# Changes apply automatically
```

### Frontend Changes
```bash
# Frontend files are mounted, hot-reloads
vim frontend/src/pages/Dashboard.js
# Changes apply immediately in browser
```

### Add New Dependencies
```bash
# Backend
docker-compose exec backend pip install package_name
# Update requirements.txt manually

# Frontend
docker-compose exec frontend npm install package_name
# Updates package.json automatically
```

---

## 🎯 Next Steps

1. **Configure Twilio/Exotel**: Add credentials to .env
2. **Upload farming PDFs**: Use admin panel to build RAG knowledge base
3. **Test voice calls**: Configure webhook URL with Twilio
4. **Customize questions**: Edit `backend/app/config/questions.json`
5. **Deploy**: Use Docker Compose on your server

---

**Questions?** Check [KISAN_AI_GUIDE.md](KISAN_AI_GUIDE.md) for architecture details.
