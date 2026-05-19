#!/bin/bash
################################################################################
# Docker Benchmark Runner
#
# Wrapper script para ejecutar benchmarks de Dockerfile con diferentes opciones
################################################################################

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
OUTPUT_DIR="${OUTPUT_DIR:-$PROJECT_ROOT/benchmark-results}"
BASELINE_FILE="${BASELINE_FILE:-}"

# Print functions
print_header() {
    echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║${NC}   Docker Benchmark Runner - AI Factory                   ${BLUE}║${NC}"
    echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
    echo ""
}

print_step() {
    echo -e "${GREEN}>${NC} $1"
}

print_error() {
    echo -e "${RED}X${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}!${NC} $1"
}

print_success() {
    echo -e "${GREEN}+${NC} $1"
}

# Check dependencies
check_dependencies() {
    print_step "Checking dependencies..."

    local missing_deps=()

    if ! command -v docker &> /dev/null; then
        missing_deps+=("docker")
    fi

    if ! command -v python3 &> /dev/null; then
        missing_deps+=("python3")
    fi

    if [ ${#missing_deps[@]} -gt 0 ]; then
        print_error "Missing dependencies: ${missing_deps[*]}"
        exit 1
    fi

    # Check Python packages
    if ! python3 -c "import docker, requests" 2>/dev/null; then
        print_warning "Missing Python packages. Installing..."
        pip3 install docker requests --quiet
    fi

    print_success "All dependencies available"
}

# Install Python dependencies
install_python_deps() {
    print_step "Installing Python dependencies..."

    local requirements_file="$SCRIPT_DIR/requirements.txt"

    if [ ! -f "$requirements_file" ]; then
        cat > "$requirements_file" << EOF
docker>=6.1.0
requests>=2.31.0
EOF
    fi

    pip3 install -q -r "$requirements_file"
    print_success "Python dependencies installed"
}

# Show usage
usage() {
    cat << EOF
Usage: $0 [OPTIONS] [SERVICES...]

Run Docker benchmarks for AI Factory services.

OPTIONS:
    -h, --help              Show this help message
    -a, --all               Benchmark all services (default)
    -b, --baseline FILE     Compare with baseline results
    -o, --output-dir DIR    Output directory (default: ./benchmark-results)
    -p, --parallel          Run benchmarks in parallel
    --html                  Generate HTML report
    --quick                 Quick benchmark (skip resource monitoring)
    --clean                 Clean up Docker resources before benchmark

SERVICES:
    frontend                Next.js frontend application
    rest-api                REST API service
    llm-gateway             LLM Gateway
    orchestrator            Orchestrator service
    vector-service          Vector database service
    storage-service         Storage service
    embeddings-service      Embeddings service
    credentials-vault-service  Credentials vault
    llm-unified-provider    Unified LLM provider

EXAMPLES:
    # Benchmark all services
    $0 --all

    # Benchmark specific services
    $0 frontend rest-api

    # Compare with baseline
    $0 --baseline baseline.json --html

    # Parallel execution with HTML report
    $0 --parallel --html

    # Quick benchmark for development
    $0 --quick frontend
EOF
}

# Clean Docker resources
clean_docker() {
    print_step "Cleaning Docker resources..."

    # Stop benchmark containers
    docker ps -a --filter "name=benchmark-" --format "{{.ID}}" | xargs -r docker stop 2>/dev/null || true
    docker ps -a --filter "name=benchmark-" --format "{{.ID}}" | xargs -r docker rm 2>/dev/null || true

    # Remove benchmark images
    docker images --filter "reference=ai-factory-*:benchmark" --format "{{.ID}}" | xargs -r docker rmi -f 2>/dev/null || true

    # Prune dangling images
    docker image prune -f > /dev/null

    print_success "Docker cleanup complete"
}

# Run benchmark
run_benchmark() {
    local services=("$@")
    local python_script="$SCRIPT_DIR/docker_benchmark.py"

    if [ ! -f "$python_script" ]; then
        print_error "Benchmark script not found: $python_script"
        exit 1
    fi

    print_step "Starting benchmark..."
    echo ""

    # Build command
    local cmd="python3 $python_script"

    if [ -n "$BASELINE_FILE" ]; then
        cmd="$cmd --baseline $BASELINE_FILE"
    fi

    if [ -n "$OUTPUT_DIR" ]; then
        cmd="$cmd --output-dir $OUTPUT_DIR"
    fi

    if [ "$PARALLEL" = true ]; then
        cmd="$cmd --parallel"
    fi

    if [ "$HTML_REPORT" = true ]; then
        cmd="$cmd --html"
    fi

    # Add services
    if [ ${#services[@]} -gt 0 ]; then
        cmd="$cmd ${services[*]}"
    fi

    # Run benchmark
    cd "$PROJECT_ROOT"
    eval "$cmd"

    local exit_code=$?

    echo ""
    if [ $exit_code -eq 0 ]; then
        print_success "Benchmark completed successfully"
    else
        print_error "Benchmark failed with exit code $exit_code"
    fi

    return $exit_code
}

# Create baseline
create_baseline() {
    print_step "Creating baseline benchmark..."

    local baseline_file="$OUTPUT_DIR/baseline.json"

    python3 "$SCRIPT_DIR/docker_benchmark.py" \
        --output-dir "$OUTPUT_DIR" \
        "$@"

    # Get latest results file
    local latest_file=$(ls -t "$OUTPUT_DIR"/benchmark-*.json 2>/dev/null | head -1)

    if [ -n "$latest_file" ]; then
        cp "$latest_file" "$baseline_file"
        print_success "Baseline created: $baseline_file"
    else
        print_error "Failed to create baseline"
        exit 1
    fi
}

# Main
main() {
    local services=()
    local all_services=false
    local create_baseline_mode=false
    local clean_mode=false

    PARALLEL=false
    HTML_REPORT=false

    # Parse arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            -h|--help)
                usage
                exit 0
                ;;
            -a|--all)
                all_services=true
                shift
                ;;
            -b|--baseline)
                BASELINE_FILE="$2"
                shift 2
                ;;
            -o|--output-dir)
                OUTPUT_DIR="$2"
                shift 2
                ;;
            -p|--parallel)
                PARALLEL=true
                shift
                ;;
            --html)
                HTML_REPORT=true
                shift
                ;;
            --create-baseline)
                create_baseline_mode=true
                shift
                ;;
            --clean)
                clean_mode=true
                shift
                ;;
            --quick)
                export QUICK_MODE=true
                shift
                ;;
            -*)
                print_error "Unknown option: $1"
                usage
                exit 1
                ;;
            *)
                services+=("$1")
                shift
                ;;
        esac
    done

    print_header
    check_dependencies
    install_python_deps

    # Create output directory
    mkdir -p "$OUTPUT_DIR"

    # Clean if requested
    if [ "$clean_mode" = true ]; then
        clean_docker
    fi

    # Create baseline if requested
    if [ "$create_baseline_mode" = true ]; then
        create_baseline "${services[@]}"
        exit $?
    fi

    # Run benchmark
    if [ "$all_services" = true ] || [ ${#services[@]} -eq 0 ]; then
        run_benchmark
    else
        run_benchmark "${services[@]}"
    fi

    exit $?
}

# Run main
main "$@"