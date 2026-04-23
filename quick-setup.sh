#!/bin/bash
# Quick Setup Script - Run Everything

set -e

echo "🌾 Kisan AI - Quick Setup"
echo "========================="
echo ""

# Check Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not installed"
    exit 1
fi

echo "✓ Docker found"

# Navigate to project
cd /home/dell/vedi/kisan-ai

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p backend/app/uploads/pdfs
mkdir -p backend/app/config
mkdir -p backend/data
mkdir -p backend/app/services

# Copy .env if not exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file..."
    cp .env.example .env
    echo "⚠️  Edit .env with your API keys:"
    echo "   - GOOGLE_APPLICATION_CREDENTIALS"
    echo "   - TWILIO_ACCOUNT_SID"
    echo "   - TWILIO_AUTH_TOKEN"
fi

# Build images
echo ""
echo "🐳 Building Docker images..."
docker-compose build --no-cache

# Stop any existing containers
echo ""
echo "🛑 Stopping existing containers..."
docker-compose down --remove-orphans 2>/dev/null || true
sleep 2

# Start services
echo ""
echo "🚀 Starting services..."
docker-compose up -d --remove-orphans

# Wait for MySQL
echo ""
echo "⏳ Waiting for MySQL to be ready..."
for i in {1..30}; do
    if docker-compose exec db mysql -u root -proot kisan_ai -e "SELECT 1" &> /dev/null; then
        echo "✓ MySQL is ready"
        break
    fi
    echo -n "."
    sleep 1
done

# Run migrations
echo ""
echo "🔧 Running database migrations..."
docker-compose exec -T backend alembic upgrade head

# Wait for backend
echo ""
echo "⏳ Waiting for backend..."
sleep 10

# Check status
echo ""
echo "✅ Setup complete!"
echo ""
echo "🌐 Services running:"
echo "   Frontend:  http://localhost:3002"
echo "   API Docs:  http://localhost:8002/docs"
echo "   phpMyAdmin: http://localhost:8081 (root/root)"
echo ""
echo "📝 Next steps:"
echo "   1. Add Google credentials: backend/app/config/google-credentials.json"
echo "   2. Edit .env with Twilio keys"
echo "   3. Upload PDFs: http://localhost:3002/upload"
echo "   4. Visit: http://localhost:3002"
echo ""
