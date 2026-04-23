#!/bin/bash
# Verify Kisan AI project structure and files

echo "🔍 Kisan AI - Project Verification"
echo "===================================="
echo ""

MISSING=0

# Check directories
echo "Checking directories..."
dirs=(
    "backend/app/models"
    "backend/app/routers"
    "backend/app/rag"
    "backend/app/config"
    "backend/app/uploads/pdfs"
    "backend/alembic/versions"
    "frontend/src/pages"
    "frontend/public"
)

for dir in "${dirs[@]}"; do
    if [ -d "$dir" ]; then
        echo "  ✓ $dir"
    else
        echo "  ✗ $dir (MISSING)"
        MISSING=$((MISSING + 1))
    fi
done

echo ""
echo "Checking key files..."

# Check files
files=(
    "backend/app/main.py"
    "backend/app/database.py"
    "backend/app/models/farmer.py"
    "backend/app/routers/voice.py"
    "backend/app/routers/pdf.py"
    "backend/app/routers/admin.py"
    "backend/app/rag/ingest.py"
    "backend/app/rag/query.py"
    "backend/app/config/questions.json"
    "backend/requirements.txt"
    "backend/Dockerfile"
    "backend/alembic.ini"
    "backend/alembic/env.py"
    "backend/alembic/versions/001_initial.py"
    "frontend/src/App.js"
    "frontend/src/App.css"
    "frontend/src/pages/Dashboard.js"
    "frontend/src/pages/UploadPDF.js"
    "frontend/src/pages/CallLogs.js"
    "frontend/package.json"
    "frontend/Dockerfile"
    "docker-compose.yml"
    ".env.example"
    "README.md"
    "KISAN_AI_GUIDE.md"
    "ARCHITECTURE.md"
    "test_backend.py"
)

for file in "${files[@]}"; do
    if [ -f "$file" ]; then
        echo "  ✓ $file"
    else
        echo "  ✗ $file (MISSING)"
        MISSING=$((MISSING + 1))
    fi
done

echo ""
echo "===================================="
if [ $MISSING -eq 0 ]; then
    echo "✅ All files and directories present!"
    echo ""
    echo "Next steps:"
    echo "1. Edit .env with your credentials"
    echo "2. Run: docker-compose up -d"
    echo "3. Visit: http://localhost:3002"
else
    echo "⚠️  $MISSING file(s) missing. Please run setup.sh"
fi
