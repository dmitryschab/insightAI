#!/bin/bash

# InsightAI Backend Test Runner
# Run tests with coverage and generate reports

set -e

echo "🧪 Running InsightAI Backend Tests"
echo "=================================="

# Check if pytest is installed
if ! command -v pytest &> /dev/null; then
    echo "❌ pytest not found. Installing test dependencies..."
    pip install -r requirements.txt
fi

# Set Python path
export PYTHONPATH="${PYTHONPATH}:$(pwd)"

# Run tests based on argument
case "${1:-all}" in
    "unit")
        echo "🏃 Running unit tests only..."
        pytest -m unit -v
        ;;
    "integration")
        echo "🏃 Running integration tests only..."
        pytest -m integration -v
        ;;
    "fast")
        echo "🏃 Running fast tests (excluding slow)..."
        pytest -m "not slow" -v
        ;;
    "coverage")
        echo "🏃 Running all tests with coverage..."
        pytest --cov=app --cov-report=html --cov-report=term-missing --cov-fail-under=80 -v
        echo ""
        echo "📊 Coverage report generated in htmlcov/"
        echo "Open htmlcov/index.html in browser to view detailed report"
        ;;
    "quick")
        echo "🏃 Running quick test check..."
        pytest --cov=app --cov-report=term -x
        ;;
    "all")
        echo "🏃 Running all tests..."
        pytest -v
        ;;
    *)
        echo "Usage: $0 {unit|integration|fast|coverage|quick|all}"
        echo ""
        echo "  unit        - Run unit tests only"
        echo "  integration - Run integration tests only"
        echo "  fast        - Run fast tests (skip slow ones)"
        echo "  coverage    - Run all tests with coverage report (fail if <80%)"
        echo "  quick       - Quick coverage check (stop on first failure)"
        echo "  all         - Run all tests (default)"
        exit 1
        ;;
esac

exit_code=$?

if [ $exit_code -eq 0 ]; then
    echo ""
    echo "✅ Tests passed!"
else
    echo ""
    echo "❌ Tests failed with exit code $exit_code"
fi

exit $exit_code
