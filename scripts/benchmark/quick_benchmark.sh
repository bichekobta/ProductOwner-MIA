#!/bin/bash
################################################################################
# Quick Benchmark Scripts - Common Use Cases
#
# Atajos para casos de uso comunes de benchmarking
################################################################################

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# Colors
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

print_usage() {
    cat << EOF
${BLUE}Quick Benchmark - Common Use Cases${NC}

Usage: $0 <command>

Commands:
    baseline        Create new baseline for all services
    compare         Compare current state with baseline
    frontend        Benchmark only frontend service
    backend         Benchmark all backend services
    llm             Benchmark all LLM services
    data            Benchmark all data services
    full            Full benchmark with HTML report
    quick           Quick health check only
    ci              CI/CD mode (fast, exit on fail)

Examples:
    $0 baseline     # Create baseline before making changes
    $0 compare      # Compare after making changes
    $0 frontend     # Quick frontend-only test
    $0 full         # Complete benchmark with report

EOF
}

# Create baseline
cmd_baseline() {
    echo -e "${GREEN}Creating baseline...${NC}"
    "$SCRIPT_DIR/run_benchmark.sh" --all --create-baseline
    echo ""
    echo -e "${GREEN}+ Baseline created at: benchmark-results/baseline.json${NC}"
    echo "  You can now make changes and run: $0 compare"
}

# Compare with baseline
cmd_compare() {
    local baseline="$PROJECT_ROOT/benchmark-results/baseline.json"

    if [ ! -f "$baseline" ]; then
        echo "Error: No baseline found. Run: $0 baseline"
        exit 1
    fi

    echo -e "${GREEN}Comparing with baseline...${NC}"
    "$SCRIPT_DIR/run_benchmark.sh" \
        --all \
        --baseline "$baseline" \
        --html

    # Open HTML report (if available)
    local report=$(ls -t "$PROJECT_ROOT/benchmark-results"/report-*.html 2>/dev/null | head -1)
    if [ -n "$report" ]; then
        echo ""
        echo -e "${GREEN}+ Report generated: $report${NC}"
        if command -v xdg-open &> /dev/null; then
            xdg-open "$report"
        fi
    fi
}

# Frontend only
cmd_frontend() {
    echo -e "${GREEN}Benchmarking frontend...${NC}"
    "$SCRIPT_DIR/run_benchmark.sh" frontend --html
}

# Backend services
cmd_backend() {
    echo -e "${GREEN}Benchmarking backend services...${NC}"
    "$SCRIPT_DIR/run_benchmark.sh" \
        rest-api \
        orchestrator \
        vector-service \
        storage-service \
        embeddings-service \
        credentials-vault-service \
        --html
}

# LLM services
cmd_llm() {
    echo -e "${GREEN}Benchmarking LLM services...${NC}"
    "$SCRIPT_DIR/run_benchmark.sh" \
        llm-gateway \
        llm-unified-provider \
        --html
}

# Data services
cmd_data() {
    echo -e "${GREEN}Benchmarking data services...${NC}"
    "$SCRIPT_DIR/run_benchmark.sh" \
        vector-service \
        storage-service \
        embeddings-service \
        credentials-vault-service \
        --html
}

# Full benchmark
cmd_full() {
    echo -e "${GREEN}Running full benchmark...${NC}"
    "$SCRIPT_DIR/run_benchmark.sh" --all --html --parallel
}

# Quick health check
cmd_quick() {
    echo -e "${GREEN}Quick health check...${NC}"
    python3 "$SCRIPT_DIR/functional_tests.py"
}

# CI mode
cmd_ci() {
    echo -e "${GREEN}CI/CD benchmark mode...${NC}"

    # Fast, fail-fast mode
    "$SCRIPT_DIR/run_benchmark.sh" --all --parallel

    # Run functional tests
    python3 "$SCRIPT_DIR/functional_tests.py" --output ci-results.json

    echo ""
    echo -e "${GREEN}+ CI benchmark complete${NC}"
}

# Main
main() {
    if [ $# -eq 0 ]; then
        print_usage
        exit 0
    fi

    local command=$1
    shift

    case $command in
        baseline)
            cmd_baseline "$@"
            ;;
        compare)
            cmd_compare "$@"
            ;;
        frontend)
            cmd_frontend "$@"
            ;;
        backend)
            cmd_backend "$@"
            ;;
        llm)
            cmd_llm "$@"
            ;;
        data)
            cmd_data "$@"
            ;;
        full)
            cmd_full "$@"
            ;;
        quick)
            cmd_quick "$@"
            ;;
        ci)
            cmd_ci "$@"
            ;;
        -h|--help)
            print_usage
            exit 0
            ;;
        *)
            echo "Unknown command: $command"
            print_usage
            exit 1
            ;;
    esac
}

main "$@"