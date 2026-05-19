#!/bin/bash
################################################################################
# Docker Compose Benchmark
#
# Benchmark de servicios corriendo con docker-compose
# Útil para testing de integración y validación end-to-end
################################################################################

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

print_header() {
    echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║${NC}   Docker Compose Benchmark - Integration Testing         ${BLUE}║${NC}"
    echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
    echo ""
}

print_step() {
    echo -e "${GREEN}▶${NC} $1"
}

print_error() {
    echo -e "${RED}X${NC} $1"
}

print_success() {
    echo -e "${GREEN}+${NC} $1"
}

# Check if docker-compose is running
check_services() {
    print_step "Checking docker-compose services..."

    if ! docker-compose ps > /dev/null 2>&1; then
        print_error "docker-compose not running"
        echo "Start services with: docker-compose up -d"
        exit 1
    fi

    local running=$(docker-compose ps --filter "status=running" --services | wc -l)
    print_success "$running services running"
}

# Wait for services to be healthy
wait_for_health() {
    local timeout=${1:-300}
    print_step "Waiting for services to be healthy (timeout: ${timeout}s)..."

    local start_time=$(date +%s)

    while true; do
        local current_time=$(date +%s)
        local elapsed=$((current_time - start_time))

        if [ $elapsed -ge $timeout ]; then
            print_error "Timeout waiting for services"
            docker-compose ps
            exit 1
        fi

        # Check healthy services
        local total=$(docker-compose ps --services | wc -l)
        local healthy=$(docker-compose ps --filter "health=healthy" --services | wc -l)

        echo -ne "\r  Progress: $healthy/$total services healthy (${elapsed}s elapsed)"

        if [ "$healthy" -eq "$total" ]; then
            echo ""
            print_success "All services healthy"
            break
        fi

        sleep 5
    done
}

# Get service stats
get_service_stats() {
    print_step "Collecting service statistics..."
    echo ""

    # Header
    printf "%-30s %-15s %-15s %-15s %-15s\n" "SERVICE" "STATUS" "CPU %" "MEMORY" "PORTS"
    printf "%s\n" "$(printf '=%.0s' {1..90})"

    # Get stats for each service
    docker-compose ps -q 2>/dev/null | while read -r container_id; do
        if [ -z "$container_id" ]; then continue; fi

        service=$(docker inspect "$container_id" --format '{{.Config.Labels."com.docker.compose.service"}}' 2>/dev/null)
        state=$(docker inspect "$container_id" --format '{{.State.Status}}' 2>/dev/null)

        if [ -z "$service" ]; then continue; fi

        if [ -n "$container_id" ]; then
            # Get stats
            local stats=$(docker stats "$container_id" --no-stream --format "{{.CPUPerc}}\t{{.MemUsage}}" 2>/dev/null)

            if [ -n "$stats" ]; then
                cpu=$(echo "$stats" | cut -f1)
                mem=$(echo "$stats" | cut -f2)
                ports=$(docker port "$container_id" 2>/dev/null | head -1 || echo "-")

                # Color status
                status_colored=""
                if [ "$state" = "running" ]; then
                    status_colored="${GREEN}${state}${NC}"
                else
                    status_colored="${RED}${state}${NC}"
                fi

                printf "%-30s %-15b %-15s %-15s %-15s\n" \
                    "$service" \
                    "$status_colored" \
                    "$cpu" \
                    "$mem" \
                    "$(echo $ports | cut -d' ' -f1)"
            fi
        fi
    done

    echo ""
}

# Run functional tests
run_functional_tests() {
    print_step "Running functional tests..."
    echo ""

    python3 "$SCRIPT_DIR/functional_tests.py" --base-url "http://localhost"

    local exit_code=$?

    if [ $exit_code -eq 0 ]; then
        print_success "All functional tests passed"
    else
        print_error "Some functional tests failed"
    fi

    return $exit_code
}

# Benchmark resource usage over time
benchmark_resources() {
    local duration=${1:-60}
    print_step "Benchmarking resource usage for ${duration}s..."

    local output_file="$PROJECT_ROOT/benchmark-results/resources-$(date +%Y%m%d-%H%M%S).csv"
    mkdir -p "$PROJECT_ROOT/benchmark-results"

    # Create CSV header
    echo "timestamp,service,cpu_percent,memory_mb,network_rx_mb,network_tx_mb" > "$output_file"

    local start_time=$(date +%s)
    local samples=0

    while true; do
        local current_time=$(date +%s)
        local elapsed=$((current_time - start_time))

        if [ $elapsed -ge $duration ]; then
            break
        fi

        # Sample each service
        docker-compose ps -q | while read container_id; do
            local service=$(docker inspect "$container_id" --format '{{.Config.Labels."com.docker.compose.service"}}')
            local timestamp=$(date +%s)

            # Get stats
            local stats=$(docker stats "$container_id" --no-stream --format "{{.CPUPerc}},{{.MemUsage}},{{.NetIO}}" 2>/dev/null)

            if [ -n "$stats" ]; then
                # Parse stats
                local cpu=$(echo "$stats" | cut -d, -f1 | sed 's/%//')
                local mem=$(echo "$stats" | cut -d, -f2 | cut -d/ -f1 | sed 's/MiB//' | sed 's/GiB/*1024/' | bc)
                local net=$(echo "$stats" | cut -d, -f3)
                local net_rx=$(echo "$net" | cut -d/ -f1 | sed 's/MB//' | sed 's/kB/*0.001/' | bc)
                local net_tx=$(echo "$net" | cut -d/ -f2 | sed 's/MB//' | sed 's/kB/*0.001/' | bc)

                echo "$timestamp,$service,$cpu,$mem,$net_rx,$net_tx" >> "$output_file"
            fi
        done

        samples=$((samples + 1))
        echo -ne "\r  Collected $samples samples (${elapsed}s / ${duration}s)"

        sleep 5
    done

    echo ""
    print_success "Resource data saved to: $output_file"
}

# Generate report
generate_report() {
    print_step "Generating benchmark report..."

    local report_file="$PROJECT_ROOT/benchmark-results/docker-compose-report-$(date +%Y%m%d-%H%M%S).html"

    cat > "$report_file" << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <title>Docker Compose Benchmark Report</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; background: white; padding: 40px; border-radius: 8px; }
        h1 { color: #333; border-bottom: 3px solid #4CAF50; padding-bottom: 10px; }
        table { width: 100%; border-collapse: collapse; margin: 20px 0; }
        th { background: #4CAF50; color: white; padding: 12px; text-align: left; }
        td { padding: 12px; border-bottom: 1px solid #ddd; }
        .passed { color: #4CAF50; font-weight: bold; }
        .failed { color: #f44336; font-weight: bold; }
    </style>
</head>
<body>
    <div class="container">
        <h1>Docker Compose Benchmark Report</h1>
        <p><strong>Generated:</strong> $(date)</p>
        <p><strong>Project:</strong> AI Factory</p>

        <h2>Service Status</h2>
        <table>
            <tr>
                <th>Service</th>
                <th>Status</th>
                <th>CPU</th>
                <th>Memory</th>
            </tr>
EOF

    # Add service data
    docker-compose ps -q | while read container_id; do
        local service=$(docker inspect "$container_id" --format '{{.Config.Labels."com.docker.compose.service"}}')
        local state=$(docker inspect "$container_id" --format '{{.State.Status}}')
        local stats=$(docker stats "$container_id" --no-stream --format "{{.CPUPerc}},{{.MemUsage}}" 2>/dev/null)

        if [ -n "$stats" ]; then
            local cpu=$(echo "$stats" | cut -d, -f1)
            local mem=$(echo "$stats" | cut -d, -f2 | cut -d/ -f1)

            echo "<tr><td>$service</td><td>$state</td><td>$cpu</td><td>$mem</td></tr>" >> "$report_file"
        fi
    done

    cat >> "$report_file" << EOF
        </table>
    </div>
</body>
</html>
EOF

    print_success "Report saved to: $report_file"

    # Try to open report
    if command -v xdg-open &> /dev/null; then
        xdg-open "$report_file"
    fi
}

# Main menu
show_menu() {
    echo ""
    echo "Select operation:"
    echo "  1) Check service health"
    echo "  2) Show service stats"
    echo "  3) Run functional tests"
    echo "  4) Benchmark resources (60s)"
    echo "  5) Generate report"
    echo "  6) Full benchmark (all of the above)"
    echo "  0) Exit"
    echo ""
    read -p "Choice: " choice

    case $choice in
        1)
            check_services
            wait_for_health
            ;;
        2)
            get_service_stats
            ;;
        3)
            run_functional_tests
            ;;
        4)
            benchmark_resources 60
            ;;
        5)
            generate_report
            ;;
        6)
            check_services
            wait_for_health
            get_service_stats
            run_functional_tests
            benchmark_resources 60
            generate_report
            ;;
        0)
            exit 0
            ;;
        *)
            print_error "Invalid choice"
            ;;
    esac
}

# Main
main() {
    cd "$PROJECT_ROOT"

    print_header

    # If no arguments, show menu
    if [ $# -eq 0 ]; then
        while true; do
            show_menu
            echo ""
            read -p "Press Enter to continue..."
        done
    fi

    # Parse arguments
    case $1 in
        check)
            check_services
            wait_for_health
            ;;
        stats)
            get_service_stats
            ;;
        test)
            run_functional_tests
            ;;
        benchmark)
            benchmark_resources ${2:-60}
            ;;
        report)
            generate_report
            ;;
        full)
            check_services
            wait_for_health
            get_service_stats
            run_functional_tests
            benchmark_resources 60
            generate_report
            ;;
        *)
            echo "Usage: $0 [check|stats|test|benchmark|report|full]"
            exit 1
            ;;
    esac
}

main "$@"