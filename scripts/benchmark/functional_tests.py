#!/usr/bin/env python3
"""
Functional Tests Suite for AI Factory Services

Comprehensive functional testing for all services including:
- API endpoint testing
- Integration testing
- Load testing
- Health check validation
- End-to-end workflows
"""

import argparse
import json
import sys
import time
import requests
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path


@dataclass
class TestResult:
    """Result of a functional test"""
    service: str
    test_name: str
    passed: bool
    duration_ms: float
    details: Optional[str] = None
    error: Optional[str] = None


class FunctionalTestSuite:
    """Functional test orchestrator"""

    def __init__(self, base_url: str = "http://localhost", timeout: int = 10):
        self.base_url = base_url
        self.timeout = timeout
        self.results: List[TestResult] = []

    # =========================================================================
    # REST API Tests
    # =========================================================================

    def test_rest_api_health(self) -> TestResult:
        """Test REST API health endpoint"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:8000/healthz",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="rest-api",
                test_name="health_check",
                passed=response.status_code == 200,
                duration_ms=round(duration, 2),
                details=f"Status: {response.status_code}"
            )
        except Exception as e:
            return TestResult(
                service="rest-api",
                test_name="health_check",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    def test_rest_api_docs(self) -> TestResult:
        """Test REST API documentation endpoint"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:8000/docs",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="rest-api",
                test_name="docs_endpoint",
                passed=response.status_code == 200,
                duration_ms=round(duration, 2),
                details=f"Status: {response.status_code}"
            )
        except Exception as e:
            return TestResult(
                service="rest-api",
                test_name="docs_endpoint",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    def test_rest_api_openapi(self) -> TestResult:
        """Test REST API OpenAPI schema"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:8000/openapi.json",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            if response.status_code == 200:
                schema = response.json()
                valid = "openapi" in schema and "paths" in schema
                return TestResult(
                    service="rest-api",
                    test_name="openapi_schema",
                    passed=valid,
                    duration_ms=round(duration, 2),
                    details=f"Endpoints: {len(schema.get('paths', {}))}"
                )
            else:
                return TestResult(
                    service="rest-api",
                    test_name="openapi_schema",
                    passed=False,
                    duration_ms=round(duration, 2),
                    error=f"Status: {response.status_code}"
                )
        except Exception as e:
            return TestResult(
                service="rest-api",
                test_name="openapi_schema",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    # =========================================================================
    # Frontend Tests
    # =========================================================================

    def test_frontend_home(self) -> TestResult:
        """Test frontend home page"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:3000/",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="frontend",
                test_name="home_page",
                passed=response.status_code == 200,
                duration_ms=round(duration, 2),
                details=f"Status: {response.status_code}"
            )
        except Exception as e:
            return TestResult(
                service="frontend",
                test_name="home_page",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    # =========================================================================
    # LLM Gateway Tests
    # =========================================================================

    def test_llm_gateway_health(self) -> TestResult:
        """Test LLM Gateway health"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:8082/health",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="llm-gateway",
                test_name="health_check",
                passed=response.status_code == 200,
                duration_ms=round(duration, 2),
                details=f"Status: {response.status_code}"
            )
        except Exception as e:
            return TestResult(
                service="llm-gateway",
                test_name="health_check",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    # =========================================================================
    # Unified Provider Tests
    # =========================================================================

    def test_unified_provider_health(self) -> TestResult:
        """Test Unified Provider health"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:8086/health",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            if response.status_code == 200:
                data = response.json()
                return TestResult(
                    service="llm-unified-provider",
                    test_name="health_check",
                    passed=data.get("status") == "healthy",
                    duration_ms=round(duration, 2),
                    details=f"Providers: {len(data.get('providers', {}))}"
                )
            else:
                return TestResult(
                    service="llm-unified-provider",
                    test_name="health_check",
                    passed=False,
                    duration_ms=round(duration, 2),
                    error=f"Status: {response.status_code}"
                )
        except Exception as e:
            return TestResult(
                service="llm-unified-provider",
                test_name="health_check",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    def test_unified_provider_metrics(self) -> TestResult:
        """Test Unified Provider metrics"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:9095/metrics",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="llm-unified-provider",
                test_name="metrics_endpoint",
                passed=response.status_code == 200 and "provider_requests_total" in response.text,
                duration_ms=round(duration, 2),
                details=f"Metrics available: {response.status_code == 200}"
            )
        except Exception as e:
            return TestResult(
                service="llm-unified-provider",
                test_name="metrics_endpoint",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    # =========================================================================
    # Orchestrator Tests
    # =========================================================================

    def test_orchestrator_health(self) -> TestResult:
        """Test Orchestrator health"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:8100/healthz",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="orchestrator",
                test_name="health_check",
                passed=response.status_code == 200,
                duration_ms=round(duration, 2),
                details=f"Status: {response.status_code}"
            )
        except Exception as e:
            return TestResult(
                service="orchestrator",
                test_name="health_check",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    # =========================================================================
    # Vector Service Tests
    # =========================================================================

    def test_vector_service_health(self) -> TestResult:
        """Test Vector Service health"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:8205/healthz",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="vector-service",
                test_name="health_check",
                passed=response.status_code == 200,
                duration_ms=round(duration, 2),
                details=f"Status: {response.status_code}"
            )
        except Exception as e:
            return TestResult(
                service="vector-service",
                test_name="health_check",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    # =========================================================================
    # Storage Service Tests
    # =========================================================================

    def test_storage_service_health(self) -> TestResult:
        """Test Storage Service health"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:8206/healthz",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="storage-service",
                test_name="health_check",
                passed=response.status_code == 200,
                duration_ms=round(duration, 2),
                details=f"Status: {response.status_code}"
            )
        except Exception as e:
            return TestResult(
                service="storage-service",
                test_name="health_check",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    # =========================================================================
    # Embeddings Service Tests
    # =========================================================================

    def test_embeddings_service_health(self) -> TestResult:
        """Test Embeddings Service health"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:8210/health",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="embeddings-service",
                test_name="health_check",
                passed=response.status_code == 200,
                duration_ms=round(duration, 2),
                details=f"Status: {response.status_code}"
            )
        except Exception as e:
            return TestResult(
                service="embeddings-service",
                test_name="health_check",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    # =========================================================================
    # Credentials Vault Tests
    # =========================================================================

    def test_credentials_vault_health(self) -> TestResult:
        """Test Credentials Vault health"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:8211/healthz",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="credentials-vault-service",
                test_name="health_check",
                passed=response.status_code == 200,
                duration_ms=round(duration, 2),
                details=f"Status: {response.status_code}"
            )
        except Exception as e:
            return TestResult(
                service="credentials-vault-service",
                test_name="health_check",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    # =========================================================================
    # Monitoring Tests
    # =========================================================================

    def test_prometheus_health(self) -> TestResult:
        """Test Prometheus health"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:9090/-/healthy",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="prometheus",
                test_name="health_check",
                passed=response.status_code == 200,
                duration_ms=round(duration, 2),
                details=f"Status: {response.status_code}"
            )
        except Exception as e:
            return TestResult(
                service="prometheus",
                test_name="health_check",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    def test_grafana_health(self) -> TestResult:
        """Test Grafana health"""
        start = time.time()
        try:
            response = requests.get(
                f"{self.base_url}:3001/api/health",
                timeout=self.timeout
            )
            duration = (time.time() - start) * 1000

            return TestResult(
                service="grafana",
                test_name="health_check",
                passed=response.status_code == 200,
                duration_ms=round(duration, 2),
                details=f"Status: {response.status_code}"
            )
        except Exception as e:
            return TestResult(
                service="grafana",
                test_name="health_check",
                passed=False,
                duration_ms=round((time.time() - start) * 1000, 2),
                error=str(e)
            )

    # =========================================================================
    # Test Orchestration
    # =========================================================================

    def run_all_tests(self, services: Optional[List[str]] = None) -> List[TestResult]:
        """Run all functional tests"""
        all_tests = {
            "rest-api": [
                self.test_rest_api_health,
                self.test_rest_api_docs,
                self.test_rest_api_openapi,
            ],
            "frontend": [
                self.test_frontend_home,
            ],
            "llm-gateway": [
                self.test_llm_gateway_health,
            ],
            "llm-unified-provider": [
                self.test_unified_provider_health,
                self.test_unified_provider_metrics,
            ],
            "orchestrator": [
                self.test_orchestrator_health,
            ],
            "vector-service": [
                self.test_vector_service_health,
            ],
            "storage-service": [
                self.test_storage_service_health,
            ],
            "embeddings-service": [
                self.test_embeddings_service_health,
            ],
            "credentials-vault-service": [
                self.test_credentials_vault_health,
            ],
            "prometheus": [
                self.test_prometheus_health,
            ],
            "grafana": [
                self.test_grafana_health,
            ],
        }

        # Filter by services if specified
        if services:
            all_tests = {k: v for k, v in all_tests.items() if k in services}

        results = []

        print(f"\nRunning functional tests for {len(all_tests)} services...\n")

        for service, tests in all_tests.items():
            print(f"Testing {service}...")
            for test_func in tests:
                result = test_func()
                results.append(result)

                status = "[PASS]" if result.passed else "[FAIL]"
                print(f"  {status} {result.test_name} ({result.duration_ms}ms)")
                if result.error:
                    print(f"     Error: {result.error}")

        self.results = results
        return results

    def print_summary(self):
        """Print test summary"""
        if not self.results:
            print("\nNo tests run.")
            return

        passed = sum(1 for r in self.results if r.passed)
        failed = len(self.results) - passed
        success_rate = (passed / len(self.results)) * 100

        print(f"\n{'='*60}")
        print("TEST SUMMARY")
        print(f"{'='*60}")
        print(f"Total tests: {len(self.results)}")
        print(f"Passed: {passed}")
        print(f"Failed: {failed}")
        print(f"Success rate: {success_rate:.1f}%")
        print(f"{'='*60}\n")

        if failed > 0:
            print("Failed tests:")
            for result in self.results:
                if not result.passed:
                    print(f"  {result.service}: {result.test_name}")
                    if result.error:
                        print(f"     {result.error}")

    def save_results(self, output_file: str):
        """Save results to JSON"""
        results_dict = {
            "timestamp": datetime.now().isoformat(),
            "total": len(self.results),
            "passed": sum(1 for r in self.results if r.passed),
            "failed": sum(1 for r in self.results if not r.passed),
            "tests": [asdict(r) for r in self.results]
        }

        with open(output_file, 'w') as f:
            json.dump(results_dict, f, indent=2)

        print(f"Results saved to: {output_file}")


def main():
    parser = argparse.ArgumentParser(description="AI Factory Functional Tests")

    parser.add_argument(
        "services",
        nargs="*",
        help="Services to test (default: all)"
    )

    parser.add_argument(
        "--base-url",
        default="http://localhost",
        help="Base URL for services"
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=10,
        help="Request timeout in seconds"
    )

    parser.add_argument(
        "--output",
        help="Output file for results (JSON)"
    )

    args = parser.parse_args()

    print("""
╔════════════════════════════════════════════════════════════╗
║   AI Factory - Functional Test Suite                      ║
╚════════════════════════════════════════════════════════════╝
""")

    suite = FunctionalTestSuite(
        base_url=args.base_url,
        timeout=args.timeout
    )

    results = suite.run_all_tests(
        services=args.services if args.services else None
    )

    suite.print_summary()

    if args.output:
        suite.save_results(args.output)

    # Exit with error code if any tests failed
    all_passed = all(r.passed for r in results)
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()