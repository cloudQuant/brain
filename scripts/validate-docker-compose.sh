#!/usr/bin/env bash
# BrainDaily Docker Compose Validation Script
# Run this after starting the stack with: docker compose up -d

set -e

echo "=== BrainDaily Docker Compose Validation ==="
echo ""

# Wait for services to be healthy
echo "Waiting for services to start..."
sleep 10

# Check backend health
echo "Checking backend health..."
BACKEND_HEALTH=$(curl -s http://localhost:8000/api/v1/health)
if echo "$BACKEND_HEALTH" | grep -q '"status": "ok"'; then
    echo "✓ Backend is healthy"
else
    echo "✗ Backend health check failed: $BACKEND_HEALTH"
    exit 1
fi

# Check API endpoints
echo ""
echo "Testing API endpoints..."

# Register a test user
REGISTER_RESPONSE=$(curl -s -X POST http://localhost:8000/api/v1/auth/register \
    -H "Content-Type: application/json" \
    -d '{"email": "docker-test@test.com", "password": "DockerTest123", "display_name": "Docker Test"}')

TOKEN=$(echo "$REGISTER_RESPONSE" | python3 -c "import sys, json; print(json.load(sys.stdin)['data']['access_token'])")

# Test a few key endpoints
ENDPOINTS=(
    "/api/v1/tasks"
    "/api/v1/baseline/profile"
    "/api/v1/gamification/streak"
    "/api/v1/wellbeing/mood/history"
    "/api/v1/experiments/flags"
    "/api/v1/users/role"
)

for endpoint in "${ENDPOINTS[@]}"; do
    RESPONSE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000$endpoint \
        -H "Authorization: Bearer $TOKEN")
    if [ "$RESPONSE" = "200" ] || [ "$RESPONSE" = "404" ]; then
        echo "✓ $endpoint ($RESPONSE)"
    else
        echo "✗ $endpoint ($RESPONSE)"
    fi
done

# Test frontend
echo ""
echo "Checking frontend..."
FRONTEND_STATUS=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:5173)
if [ "$FRONTEND_STATUS" = "200" ]; then
    echo "✓ Frontend is serving on port 5173"
else
    echo "✗ Frontend status: $FRONTEND_STATUS"
fi

echo ""
echo "=== Validation Complete ==="
