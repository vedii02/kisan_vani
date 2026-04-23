#!/bin/bash
# Setup script for Kisan AI project

set -e

echo "🌾 Kisan AI - Setup Script"
echo "=========================="

# Check Docker
if ! command -v docker &> /dev/null; then
    echo "❌ Docker not found. Please install Docker."
    exit 1
fi

echo "✓ Docker found"

# Check Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose not found. Please install Docker Compose."
    exit 1
fi

echo "✓ Docker Compose found"

# Create .env if not exists
if [ ! -f .env ]; then
    echo "📝 Creating .env file..."
    cp .env.example .env
    echo "✓ .env created. Please edit with your credentials."
else
    echo "✓ .env already exists"
fi

# Create data directories
echo "📁 Creating data directories..."
mkdir -p backend/app/uploads/pdfs
mkdir -p backend/data
echo "✓ Directories created"

# Build and start services
echo "🐳 Building Docker images..."
docker-compose build

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Edit .env with your credentials"
echo "2. Run: docker-compose up -d"
echo "3. Visit http://localhost:3002 (frontend)"
echo "4. Visit http://localhost:8002/docs (API docs)"
echo ""
