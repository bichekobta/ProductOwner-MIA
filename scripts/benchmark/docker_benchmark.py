#!/usr/bin/env python3
"""
Docker Benchmark & Functional Testing Suite
============================================

Comprehensive benchmarking and functional testing tool for validating
Dockerfiles against performance and functionality objectives.

Features:
- Image size analysis
- Build time measurement
- Startup time benchmarking
- Memory and CPU usage monitoring
- Health check validation
- API functional tests
- Comparative analysis (before/after)
- Detailed reporting (JSON + HTML)
"""

import argparse
import json
import subprocess
import time
import sys
import os
import socket
import docker
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from urllib.parse import urlparse, urlunparse
from dataclasses import dataclass, asdict
from concurrent.futures import ThreadPoolExecutor, as_completed


@dataclass
class ServiceConfig:
    """Configuration for a service to test"""
    name: str
    dockerfile_path: str
    context_path: str
    healthcheck_url: str
    healthcheck_timeout: int = 60
    functional_tests: List[Dict[str, Any]] = None
    dependencies: List[str] = None
    env: Dict[str, str] = None
    build_target: Optional[str] = None

    def __post_init__(self):
        if self.functional_tests is None:
            self.functional_tests = []
        if self.dependencies is None:
            self.dependencies = []
        if self.env is None:
            self.env = {}


@dataclass
class BenchmarkResult:
    """Results from benchmarking a service"""
    service_name: str
    timestamp: str
    build_time_seconds: float
    image_size_mb: float
    startup_time_seconds: float
    memory_usage_mb: float
    cpu_percent: float
    healthcheck_passed: bool
    functional_tests_passed: int
    functional_tests_failed: int
    functional_test_details: List[Dict[str, Any]]
    errors: List[str]

    def success_rate(self) -> float:
        """Calculate test success rate"""
        total = self.functional_tests_passed + self.functional_tests_failed
        return (self.functional_tests_passed / total * 100) if total > 0 else 0.0


class DockerBenchmark:
    """Main benchmarking orchestrator"""

    def __init__(self, output_dir: str = "./benchmark-results"):
        self.client = docker.from_env()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.project_root = Path(__file__).resolve().parents[2]
        self.quick_mode = os.environ.get("QUICK_MODE", "").lower() in ("1", "true", "yes")
        # Detect CI environment (Bitbucket Pipelines, GitHub Actions, etc.)
        self.is_ci = any(os.environ.get(v) for v in [
            "BITBUCKET_PIPELINE_UUID", "BITBUCKET_BUILD_NUMBER",
            "CI", "GITHUB_ACTIONS", "GITLAB_CI", "JENKINS_URL"
        ])
        # Use host network in CI for better Docker-in-Docker compatibility
        self.use_host_network = self.is_ci or os.environ.get("BENCHMARK_HOST_NETWORK", "").lower() in ("1", "true", "yes")
        self.network_name = os.environ.get("BENCHMARK_NETWORK", f"benchmark-net-{os.getpid()}")
        self.http_probe_image = os.environ.get("BENCHMARK_HTTP_PROBE_IMAGE", "curlimages/curl:8.7.1")
        self.tcp_probe_image = os.environ.get("BENCHMARK_TCP_PROBE_IMAGE", "busybox:1.36.1")
        self.network = None if self.use_host_network else self._ensure_network()
        if self.is_ci:
            print(f"[CI MODE] Detected CI environment, using host network for better DinD compatibility")
        self.dependency_specs = {
            "redis": {
                "image": "redis:7-alpine",
                "ports": [6379],
            },
            "postgres": {
                "image": "postgres:15-alpine",
                "ports": [5432],
                "environment": {
                    "POSTGRES_PASSWORD": "postgres",
                    "POSTGRES_USER": "postgres",
                    "POSTGRES_DB": "postgres",
                },
            },
            "qdrant": {
                "image": "qdrant/qdrant:latest",
                "ports": [6333],
            },
            "minio": {
                "image": "minio/minio:latest",
                "ports": [9000],
                "environment": {
                    "MINIO_ROOT_USER": "minioadmin",
                    "MINIO_ROOT_PASSWORD": "minioadmin",
                },
                "command": "server /data --console-address :9001",
            },
        }
        self.services = self._load_service_configs()

    def _ensure_network(self):
        """Create or reuse a dedicated network for benchmark containers."""
        try:
            return self.client.networks.get(self.network_name)
        except docker.errors.NotFound:
            return self.client.networks.create(self.network_name, driver="bridge")

    def _ensure_network_connected(self, container, aliases: Optional[List[str]] = None):
        """Attach container to benchmark network if not already connected."""
        try:
            container.reload()
            networks = container.attrs.get("NetworkSettings", {}).get("Networks", {})
            if self.network_name in networks:
                return
            self.network.connect(container, aliases=aliases or [])
        except Exception:
            pass

    def _rewrite_url_for_container(self, url: str, container_name: str) -> str:
        """Replace localhost with container name for in-network probing."""
        parsed = urlparse(url)
        host = parsed.hostname or ""
        if host in ("localhost", "127.0.0.1"):
            netloc = container_name
            if parsed.port:
                netloc = f"{container_name}:{parsed.port}"
            return urlunparse(parsed._replace(netloc=netloc))
        return url

    def _probe_http(self, url: str, timeout: int = 2) -> bool:
        """Probe an HTTP endpoint from inside the benchmark network."""
        try:
            self.client.containers.run(
                self.http_probe_image,
                ["-fsS", "--max-time", str(timeout), url],
                network=self.network_name,
                remove=True,
            )
            return True
        except docker.errors.ContainerError:
            return False
        except docker.errors.APIError:
            return False

    def _probe_http_status(self, url: str, timeout: int = 10, method: str = "GET", body: Optional[Dict[str, Any]] = None) -> Optional[int]:
        """Probe an HTTP endpoint and return status code (or None on error)."""
        try:
            cmd = ["-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", str(timeout)]
            method = method.upper()
            if method == "POST":
                cmd += ["-X", "POST", "-H", "Content-Type: application/json", "-d", json.dumps(body or {})]
            elif method != "GET":
                return None
            cmd.append(url)
            output = self.client.containers.run(
                self.http_probe_image,
                cmd,
                network=self.network_name,
                remove=True,
            )
            status_str = output.decode("utf-8", errors="replace").strip()
            return int(status_str) if status_str.isdigit() else None
        except docker.errors.ContainerError:
            return None
        except docker.errors.APIError:
            return None

    def _probe_tcp(self, host: str, port: int) -> bool:
        """Probe a TCP port from inside the benchmark network."""
        try:
            cmd = f"nc -z -w 1 {host} {port}"
            self.client.containers.run(
                self.tcp_probe_image,
                ["/bin/sh", "-lc", cmd],
                network=self.network_name,
                remove=True,
            )
            return True
        except docker.errors.ContainerError:
            return False
        except docker.errors.APIError:
            return False

    def _load_service_configs(self) -> Dict[str, ServiceConfig]:
        """Load service configurations"""
        return {
            "frontend": ServiceConfig(
                name="frontend",
                dockerfile_path="services/frontend/Dockerfile",
                context_path=".",
                healthcheck_url="http://localhost:3000/",
                functional_tests=[
                    {"endpoint": "/", "method": "GET", "expected_status": 200},
                ],
                build_target="runner",
            ),
            "rest-api": ServiceConfig(
                name="rest-api",
                dockerfile_path="services/core/api-layer/rest-api/Dockerfile",
                context_path=".",
                healthcheck_url="http://localhost:8000/healthz",
                functional_tests=[
                    {"endpoint": "/healthz", "method": "GET", "expected_status": 200},
                    {"endpoint": "/docs", "method": "GET", "expected_status": 200},
                ],
                dependencies=["postgres", "redis"]
            ),
            "llm-gateway": ServiceConfig(
                name="llm-gateway",
                dockerfile_path="Dockerfile",
                context_path="services/external/llm-gateway/gateway",
                healthcheck_url="http://localhost:8082/health",
                functional_tests=[
                    {"endpoint": "/health", "method": "GET", "expected_status": 200},
                ]
            ),
            "orchestrator": ServiceConfig(
                name="orchestrator",
                dockerfile_path="services/core/orchestration/orchestrator/Dockerfile",
                context_path=".",
                healthcheck_url="http://localhost:8100/healthz",
                functional_tests=[
                    {"endpoint": "/healthz", "method": "GET", "expected_status": 200},
                ],
                dependencies=["postgres", "redis", "qdrant"]
            ),
            "vector-service": ServiceConfig(
                name="vector-service",
                dockerfile_path="services/data/vector-service/Dockerfile",
                context_path=".",
                healthcheck_url="http://localhost:8205/healthz",
                functional_tests=[
                    {"endpoint": "/healthz", "method": "GET", "expected_status": 200},
                ],
                dependencies=["qdrant"]
            ),
            "storage-service": ServiceConfig(
                name="storage-service",
                dockerfile_path="services/data/storage-service/Dockerfile",
                context_path=".",
                healthcheck_url="http://localhost:8206/healthz",
                functional_tests=[
                    {"endpoint": "/healthz", "method": "GET", "expected_status": 200},
                ],
                dependencies=["postgres", "minio"]
            ),
            "embeddings-service": ServiceConfig(
                name="embeddings-service",
                dockerfile_path="services/data/embeddings-service/Dockerfile",
                context_path=".",
                healthcheck_url="http://localhost:8210/health",
                functional_tests=[
                    {"endpoint": "/health", "method": "GET", "expected_status": 200},
                ]
            ),
            "credentials-vault-service": ServiceConfig(
                name="credentials-vault-service",
                dockerfile_path="services/data/credentials-vault-service/Dockerfile",
                context_path=".",
                healthcheck_url="http://localhost:8211/healthz",
                functional_tests=[
                    {"endpoint": "/healthz", "method": "GET", "expected_status": 200},
                ],
                dependencies=["postgres"]
            ),
            # llm-unified-provider service does not exist in current structure
            # Uncomment when the service is implemented
            # "llm-unified-provider": ServiceConfig(
            #     name="llm-unified-provider",
            #     dockerfile_path="Dockerfile",
            #     context_path="services/external/llm-gateway/unified-provider",
            #     healthcheck_url="http://localhost:8086/health",
            #     functional_tests=[
            #         {"endpoint": "/health", "method": "GET", "expected_status": 200},
            #         {
            #             "endpoint": "/metrics",
            #             "method": "GET",
            #             "expected_status": 200,
            #             "base_url": "http://localhost:9095",
            #         },
            #     ],
            #     dependencies=["redis"],
            #     env={
            #         "APP_NAME": "llm-unified-provider",
            #         "HOST": "0.0.0.0",
            #         "PORT": "8086",
            #         "METRICS_PORT": "9095",
            #         "REDIS_URL": "redis://localhost:6379/0",
            #         "ENABLE_CACHE": "true",
            #         "GROQ_API_KEY": "test",
            #         "DEEPSEEK_API_KEY": "test",
            #         "GEMINI_API_KEY": "test",
            #         "ANTHROPIC_API_KEY": "test",
            #     },
            #     build_target="production",
            # ),
        }

    def benchmark_image_build(self, config: ServiceConfig) -> Dict[str, Any]:
        """Benchmark image build time and size"""
        print(f"Building image for {config.name}...")

        start_time = time.time()
        image_tag = f"ai-factory-{config.name}:benchmark"

        try:
            context_path = (self.project_root / config.context_path).resolve()
            dockerfile_path = Path(config.dockerfile_path)
            if not dockerfile_path.is_absolute():
                dockerfile_path = (context_path / dockerfile_path).resolve()

            env = os.environ.copy()
            env.setdefault("DOCKER_BUILDKIT", "1")

            build_cmd = [
                "docker",
                "build",
                "-f",
                str(dockerfile_path),
                "-t",
                image_tag,
                str(context_path),
            ]
            if config.build_target:
                build_cmd.insert(-1, "--target")
                build_cmd.insert(-1, config.build_target)

            build_proc = subprocess.run(
                build_cmd,
                cwd=str(self.project_root),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )

            build_time = time.time() - start_time

            if build_proc.returncode != 0:
                error_msg = build_proc.stderr.strip() or build_proc.stdout.strip() or "Docker build failed"
                return {
                    "success": False,
                    "error": error_msg,
                    "build_time": build_time,
                }

            image = self.client.images.get(image_tag)
            image_size_bytes = image.attrs.get("Size", 0)
            image_size_mb = image_size_bytes / (1024 * 1024)

            return {
                "success": True,
                "build_time": build_time,
                "image_size_mb": round(image_size_mb, 2),
                "image_tag": image_tag,
                "image_id": image.id
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "build_time": time.time() - start_time
            }

    def _extract_port_from_url(self, url: str) -> Optional[int]:
        """Extract port number from a URL."""
        parsed = urlparse(url)
        if parsed.port:
            return parsed.port
        # Default ports
        if parsed.scheme == "https":
            return 443
        return 80

    def _probe_http_direct(self, url: str, timeout: int = 2) -> bool:
        """Probe HTTP endpoint directly using subprocess curl (for host network mode)."""
        try:
            result = subprocess.run(
                ["curl", "-fsS", "--max-time", str(timeout), url],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout + 2
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False

    def benchmark_container_startup(self, config: ServiceConfig, image_tag: str) -> Dict[str, Any]:
        """Benchmark container startup time"""
        print(f"Starting container for {config.name}...")

        container = None
        start_time = time.time()
        container_name = f"benchmark-{config.name}"

        try:
            # Determine network configuration based on mode
            if self.use_host_network:
                # Host network mode: container shares host network stack
                container = self.client.containers.run(
                    image_tag,
                    detach=True,
                    name=container_name,
                    network_mode="host",
                    environment=config.env,
                    remove=False
                )
                # In host mode, use the original healthcheck URL (localhost)
                target_url = config.healthcheck_url
            else:
                # Bridge network mode: use custom network with container DNS
                container = self.client.containers.run(
                    image_tag,
                    detach=True,
                    name=container_name,
                    network=self.network_name,
                    environment=config.env,
                    remove=False
                )
                self._ensure_network_connected(container, aliases=[config.name])
                target_url = self._rewrite_url_for_container(config.healthcheck_url, container_name)

            # Wait for healthcheck
            healthcheck_start = time.time()
            timeout = config.healthcheck_timeout

            while time.time() - healthcheck_start < timeout:
                # Use direct probing in host mode, containerized probing otherwise
                if self.use_host_network:
                    healthy = self._probe_http_direct(target_url, timeout=2)
                else:
                    healthy = self._probe_http(target_url, timeout=2)

                if healthy:
                    startup_time = time.time() - start_time
                    print(f"{config.name} healthy in {startup_time:.2f}s")
                    return {
                        "success": True,
                        "startup_time": round(startup_time, 2),
                        "container_id": container.id
                    }

                time.sleep(1)

            # On timeout, try to get container logs for debugging
            logs_tail = ""
            if container:
                try:
                    logs_tail = container.logs(tail=20).decode("utf-8", errors="replace")
                except Exception:
                    pass

            error_msg = "Healthcheck timeout"
            if logs_tail:
                error_msg += f" | Last logs: {logs_tail[:500]}"

            return {
                "success": False,
                "error": error_msg,
                "startup_time": time.time() - start_time,
                "container_id": container.id if container else None
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "startup_time": time.time() - start_time,
                "container_id": container.id if container else None
            }
        finally:
            if container:
                try:
                    container.reload()
                except:
                    pass

    def _parse_size_to_mb(self, size_str: str) -> Optional[float]:
        """Parse Docker size strings into MB."""
        if not size_str:
            return None

        size_str = size_str.strip()
        value = ""
        unit = ""
        for ch in size_str:
            if ch.isdigit() or ch == ".":
                value += ch
            else:
                unit += ch

        if not value:
            return None

        unit = unit.strip()
        try:
            number = float(value)
        except ValueError:
            return None

        unit_multipliers = {
            "B": 1 / (1024 * 1024),
            "kB": 1 / 1024,
            "KB": 1 / 1024,
            "KiB": 1 / 1024,
            "MB": 1,
            "MiB": 1,
            "GB": 1024,
            "GiB": 1024,
        }

        multiplier = unit_multipliers.get(unit)
        if multiplier is None:
            return None

        return number * multiplier

    def benchmark_resource_usage(self, container_id: str, duration: int = 10) -> Dict[str, Any]:
        """Benchmark container resource usage"""
        print(f"Monitoring resource usage for {duration}s...")

        try:
            memory_samples = []
            cpu_samples = []

            for _ in range(duration):
                stats_proc = subprocess.run(
                    [
                        "docker",
                        "stats",
                        "--no-stream",
                        "--format",
                        "{{.CPUPerc}};{{.MemUsage}}",
                        container_id,
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )

                if stats_proc.returncode != 0:
                    raise RuntimeError(stats_proc.stderr.strip() or "docker stats failed")

                output = stats_proc.stdout.strip()
                if not output:
                    raise RuntimeError("docker stats returned no data")

                cpu_str, mem_str = output.split(";", 1)
                cpu_percent = float(cpu_str.strip().replace("%", "") or 0)
                mem_usage = mem_str.split("/")[0].strip()
                mem_mb = self._parse_size_to_mb(mem_usage)

                if mem_mb is not None:
                    memory_samples.append(mem_mb)
                cpu_samples.append(cpu_percent)

                time.sleep(1)

            if not memory_samples:
                raise RuntimeError("No memory samples collected")

            return {
                "success": True,
                "memory_avg_mb": round(sum(memory_samples) / len(memory_samples), 2),
                "memory_max_mb": round(max(memory_samples), 2),
                "cpu_avg_percent": round(sum(cpu_samples) / len(cpu_samples), 2) if cpu_samples else 0.0,
                "cpu_max_percent": round(max(cpu_samples), 2) if cpu_samples else 0.0
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }

    def _probe_http_status_direct(self, url: str, timeout: int = 10, method: str = "GET", body: Optional[Dict[str, Any]] = None) -> Optional[int]:
        """Probe HTTP endpoint directly and return status code (for host network mode)."""
        try:
            cmd = ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", str(timeout)]
            method = method.upper()
            if method == "POST":
                cmd += ["-X", "POST", "-H", "Content-Type: application/json", "-d", json.dumps(body or {})]
            elif method != "GET":
                return None
            cmd.append(url)

            result = subprocess.run(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout + 2
            )
            status_str = result.stdout.decode("utf-8", errors="replace").strip()
            return int(status_str) if status_str.isdigit() else None
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return None

    def run_functional_tests(self, config: ServiceConfig, container_name: str) -> List[Dict[str, Any]]:
        """Run functional tests for a service"""
        print(f"Running functional tests for {config.name}...")

        results = []

        for test in config.functional_tests:
            test_name = f"{test['method']} {test['endpoint']}"
            print(f"  Testing: {test_name}")

            try:
                base_url = test.get("base_url") or config.healthcheck_url.rsplit('/', 1)[0]
                # In host mode, use original URL; in bridge mode, rewrite to container name
                if not self.use_host_network:
                    base_url = self._rewrite_url_for_container(base_url, container_name)
                url = base_url + test['endpoint']

                start_time = time.time()
                # Use direct probing in host mode
                if self.use_host_network:
                    status_code = self._probe_http_status_direct(
                        url,
                        timeout=10,
                        method=test['method'],
                        body=test.get('body')
                    )
                else:
                    status_code = self._probe_http_status(
                        url,
                        timeout=10,
                        method=test['method'],
                        body=test.get('body')
                    )
                if status_code is None:
                    raise ValueError(f"Unsupported method or probe failed: {test['method']}")

                elapsed_ms = round((time.time() - start_time) * 1000, 2)
                passed = status_code == test['expected_status']

                results.append({
                    "test": test_name,
                    "passed": passed,
                    "expected_status": test['expected_status'],
                    "actual_status": status_code,
                    "response_time_ms": elapsed_ms
                })

                status_icon = "[PASS]" if passed else "[FAIL]"
                print(f"    {status_icon} {status_code} ({elapsed_ms:.0f}ms)")

            except Exception as e:
                results.append({
                    "test": test_name,
                    "passed": False,
                    "error": str(e)
                })
                print(f"    Error: {e}")

        return results

    def cleanup_container(self, container_id: str):
        """Stop and remove container"""
        try:
            container = self.client.containers.get(container_id)
            container.stop(timeout=5)
            container.remove()
            print(f"Cleaned up container {container_id[:12]}")
        except Exception as e:
            print(f"[WARNING] Cleanup error: {e}")

    def _probe_tcp_direct(self, host: str, port: int) -> bool:
        """Probe TCP port directly using socket (for host network mode)."""
        try:
            with socket.create_connection((host, port), timeout=2):
                return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            return False

    def _wait_for_port(self, host: str, port: int, timeout: int = 30) -> bool:
        """Wait for a TCP port to accept connections."""
        start = time.time()
        while time.time() - start < timeout:
            # Use direct socket in host mode, containerized probe otherwise
            if self.use_host_network:
                if self._probe_tcp_direct(host, port):
                    return True
            else:
                if self._probe_tcp(host, port):
                    return True
            time.sleep(1)
        return False

    def ensure_dependencies(self, config: ServiceConfig) -> List[str]:
        """Ensure dependency containers are running."""
        started = []

        for dep in config.dependencies:
            spec = self.dependency_specs.get(dep)
            if not spec:
                continue

            container_name = f"benchmark-dep-{dep}"
            container = None

            # Build port mappings for host network mode
            port_bindings = {}
            if self.use_host_network:
                for port in spec.get("ports", []):
                    port_bindings[f"{port}/tcp"] = port

            try:
                container = self.client.containers.get(container_name)
                if container.status != "running":
                    container.start()
                if not self.use_host_network:
                    self._ensure_network_connected(container, aliases=[dep])
            except docker.errors.NotFound:
                try:
                    if self.use_host_network:
                        # Host network mode: use host networking
                        container = self.client.containers.run(
                            spec["image"],
                            name=container_name,
                            detach=True,
                            network_mode="host",
                            environment=spec.get("environment"),
                            command=spec.get("command"),
                            remove=False,
                        )
                    else:
                        # Bridge network mode
                        container = self.client.containers.run(
                            spec["image"],
                            name=container_name,
                            detach=True,
                            network=self.network_name,
                            environment=spec.get("environment"),
                            command=spec.get("command"),
                            remove=False,
                        )
                    started.append(container.id)
                except docker.errors.APIError:
                    try:
                        container = self.client.containers.get(container_name)
                    except docker.errors.NotFound:
                        raise

            # Wait for ports - in host mode use localhost, otherwise container name
            wait_host = "localhost" if self.use_host_network else container_name
            for port in spec.get("ports", []):
                self._wait_for_port(wait_host, port, timeout=30)

        return started

    def benchmark_service(self, service_name: str) -> BenchmarkResult:
        """Run complete benchmark for a service"""
        print(f"\n{'='*60}")
        print(f"[BENCHMARK] Service: {service_name}")
        print(f"{'='*60}\n")

        config = self.services.get(service_name)
        if not config:
            raise ValueError(f"Service {service_name} not configured")

        errors = []
        container_id = None
        dependency_container_ids = []

        # 1. Build benchmark
        build_result = self.benchmark_image_build(config)
        if not build_result['success']:
            errors.append(f"Build failed: {build_result.get('error')}")
            return BenchmarkResult(
                service_name=service_name,
                timestamp=datetime.now().isoformat(),
                build_time_seconds=build_result['build_time'],
                image_size_mb=0,
                startup_time_seconds=0,
                memory_usage_mb=0,
                cpu_percent=0,
                healthcheck_passed=False,
                functional_tests_passed=0,
                functional_tests_failed=0,
                functional_test_details=[],
                errors=errors
            )

        # 2. Dependencies and startup benchmark
        try:
            if config.dependencies:
                dependency_container_ids = self.ensure_dependencies(config)
        except Exception as e:
            errors.append(f"Dependency setup failed: {e}")

        startup_result = self.benchmark_container_startup(
            config,
            build_result['image_tag']
        )
        container_id = startup_result.get('container_id')
        if not startup_result['success']:
            errors.append(f"Startup failed: {startup_result.get('error')}")
            healthcheck_passed = False
            startup_time = startup_result.get('startup_time', 0)
        else:
            healthcheck_passed = True
            startup_time = startup_result['startup_time']
            container_id = startup_result['container_id']

        # 3. Resource usage benchmark (if started successfully)
        if container_id and healthcheck_passed and not self.quick_mode:
            resource_result = self.benchmark_resource_usage(container_id)
            if not resource_result['success']:
                errors.append(f"Resource monitoring failed: {resource_result.get('error')}")
                memory_usage = 0
                cpu_percent = 0
            else:
                memory_usage = resource_result['memory_avg_mb']
                cpu_percent = resource_result['cpu_avg_percent']
        else:
            memory_usage = 0
            cpu_percent = 0

        # 4. Functional tests (if running)
        if container_id and healthcheck_passed:
            test_results = self.run_functional_tests(config, f"benchmark-{config.name}")
            tests_passed = sum(1 for t in test_results if t['passed'])
            tests_failed = len(test_results) - tests_passed
        else:
            test_results = []
            tests_passed = 0
            tests_failed = len(config.functional_tests)

        # 5. Cleanup
        if container_id:
            self.cleanup_container(container_id)
        for dep_id in dependency_container_ids:
            self.cleanup_container(dep_id)

        return BenchmarkResult(
            service_name=service_name,
            timestamp=datetime.now().isoformat(),
            build_time_seconds=round(build_result['build_time'], 2),
            image_size_mb=build_result['image_size_mb'],
            startup_time_seconds=round(startup_time, 2),
            memory_usage_mb=memory_usage,
            cpu_percent=cpu_percent,
            healthcheck_passed=healthcheck_passed,
            functional_tests_passed=tests_passed,
            functional_tests_failed=tests_failed,
            functional_test_details=test_results,
            errors=errors
        )

    def benchmark_all(self, services: Optional[List[str]] = None, parallel: bool = False) -> Dict[str, BenchmarkResult]:
        """Benchmark all or selected services"""
        services_to_test = services or list(self.services.keys())
        results = {}

        # Force sequential execution in host network mode to avoid port conflicts
        if parallel and self.use_host_network:
            print(f"[CI MODE] Host network mode detected - forcing sequential execution to avoid port conflicts")
            parallel = False

        if parallel:
            print(f"Running benchmarks in parallel for {len(services_to_test)} services...")
            with ThreadPoolExecutor(max_workers=3) as executor:
                future_to_service = {
                    executor.submit(self.benchmark_service, svc): svc
                    for svc in services_to_test
                }

                for future in as_completed(future_to_service):
                    service = future_to_service[future]
                    try:
                        results[service] = future.result()
                    except Exception as e:
                        print(f"{service} benchmark failed: {e}")
        else:
            for service in services_to_test:
                try:
                    results[service] = self.benchmark_service(service)
                except Exception as e:
                    print(f"{service} benchmark failed: {e}")

        return results

    def save_results(self, results: Dict[str, BenchmarkResult], filename: str = None):
        """Save benchmark results to JSON"""
        if filename is None:
            filename = f"benchmark-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"

        filepath = self.output_dir / filename

        results_dict = {
            name: asdict(result)
            for name, result in results.items()
        }

        with open(filepath, 'w') as f:
            json.dump(results_dict, f, indent=2)

        print(f"\nResults saved to: {filepath}")
        return filepath

    def compare_results(self, baseline_file: str, current_results: Dict[str, BenchmarkResult]):
        """Compare current results with baseline"""
        print(f"\n{'='*60}")
        print("COMPARISON WITH BASELINE")
        print(f"{'='*60}\n")

        with open(baseline_file, 'r') as f:
            baseline = json.load(f)

        comparison = {}

        for service, current in current_results.items():
            if service not in baseline:
                print(f"[WARNING] {service}: No baseline data")
                continue

            base = baseline[service]

            # Calculate deltas
            deltas = {
                "build_time_delta_pct": self._calc_delta(
                    base['build_time_seconds'],
                    current.build_time_seconds
                ),
                "image_size_delta_pct": self._calc_delta(
                    base['image_size_mb'],
                    current.image_size_mb
                ),
                "startup_time_delta_pct": self._calc_delta(
                    base['startup_time_seconds'],
                    current.startup_time_seconds
                ),
                "memory_delta_pct": self._calc_delta(
                    base['memory_usage_mb'],
                    current.memory_usage_mb
                ),
                "cpu_delta_pct": self._calc_delta(
                    base['cpu_percent'],
                    current.cpu_percent
                ),
            }

            comparison[service] = deltas

            # Print comparison
            print(f"{service}")
            print(f"  Build time: {base['build_time_seconds']}s → {current.build_time_seconds}s " +
                  f"({self._format_delta(deltas['build_time_delta_pct'])})")
            print(f"  Image size: {base['image_size_mb']}MB → {current.image_size_mb}MB " +
                  f"({self._format_delta(deltas['image_size_delta_pct'])})")
            print(f"  Startup: {base['startup_time_seconds']}s → {current.startup_time_seconds}s " +
                  f"({self._format_delta(deltas['startup_time_delta_pct'])})")
            print(f"  Memory: {base['memory_usage_mb']}MB → {current.memory_usage_mb}MB " +
                  f"({self._format_delta(deltas['memory_delta_pct'])})")
            print(f"  CPU: {base['cpu_percent']}% → {current.cpu_percent}% " +
                  f"({self._format_delta(deltas['cpu_delta_pct'])})")
            print()

        return comparison

    def _calc_delta(self, baseline: float, current: float) -> float:
        """Calculate percentage delta"""
        if baseline == 0:
            return 0.0
        return round(((current - baseline) / baseline) * 100, 2)

    def _format_delta(self, delta: float) -> str:
        """Format delta with color indicator"""
        if delta > 0:
            return f"+{delta}%"
        elif delta < 0:
            return f"{delta}%"
        else:
            return "0%"

    def generate_html_report(self, results: Dict[str, BenchmarkResult], output_file: str = None):
        """Generate HTML report"""
        if output_file is None:
            output_file = self.output_dir / f"report-{datetime.now().strftime('%Y%m%d-%H%M%S')}.html"

        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Docker Benchmark Report - {datetime.now().strftime('%Y-%m-%d %H:%M')}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 40px; background: #f5f5f5; }}
        .container {{ max-width: 1200px; margin: 0 auto; background: white; padding: 40px; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }}
        h1 {{ color: #333; border-bottom: 3px solid #4CAF50; padding-bottom: 10px; }}
        h2 {{ color: #555; margin-top: 30px; }}
        .summary {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin: 30px 0; }}
        .card {{ background: #f9f9f9; padding: 20px; border-radius: 8px; border-left: 4px solid #4CAF50; }}
        .card.error {{ border-left-color: #f44336; }}
        .card h3 {{ margin: 0 0 10px 0; color: #666; font-size: 14px; text-transform: uppercase; }}
        .card .value {{ font-size: 32px; font-weight: bold; color: #333; }}
        table {{ width: 100%; border-collapse: collapse; margin: 20px 0; }}
        th {{ background: #4CAF50; color: white; padding: 12px; text-align: left; }}
        td {{ padding: 12px; border-bottom: 1px solid #ddd; }}
        tr:hover {{ background: #f5f5f5; }}
        .passed {{ color: #4CAF50; font-weight: bold; }}
        .failed {{ color: #f44336; font-weight: bold; }}
        .metric {{ font-family: monospace; }}
        .test-details {{ margin-top: 10px; font-size: 12px; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Docker Benchmark Report</h1>
        <p><strong>Generated:</strong> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}</p>

        <div class="summary">
            <div class="card">
                <h3>Services Tested</h3>
                <div class="value">{len(results)}</div>
            </div>
            <div class="card">
                <h3>Total Build Time</h3>
                <div class="value">{sum(r.build_time_seconds for r in results.values()):.1f}s</div>
            </div>
            <div class="card">
                <h3>Total Image Size</h3>
                <div class="value">{sum(r.image_size_mb for r in results.values()):.0f}MB</div>
            </div>
            <div class="card {'passed' if all(r.healthcheck_passed for r in results.values()) else 'failed'}">
                <h3>Healthchecks</h3>
                <div class="value">{sum(r.healthcheck_passed for r in results.values())}/{len(results)}</div>
            </div>
        </div>

        <h2>Detailed Results</h2>
        <table>
            <thead>
                <tr>
                    <th>Service</th>
                    <th>Build (s)</th>
                    <th>Size (MB)</th>
                    <th>Startup (s)</th>
                    <th>Memory (MB)</th>
                    <th>CPU (%)</th>
                    <th>Tests</th>
                    <th>Status</th>
                </tr>
            </thead>
            <tbody>
"""

        for name, result in sorted(results.items()):
            status_class = "passed" if result.healthcheck_passed and result.functional_tests_failed == 0 else "failed"
            status_text = "PASS" if result.healthcheck_passed and result.functional_tests_failed == 0 else "FAIL"

            html += f"""
                <tr>
                    <td><strong>{name}</strong></td>
                    <td class="metric">{result.build_time_seconds}</td>
                    <td class="metric">{result.image_size_mb}</td>
                    <td class="metric">{result.startup_time_seconds}</td>
                    <td class="metric">{result.memory_usage_mb}</td>
                    <td class="metric">{result.cpu_percent}</td>
                    <td class="metric">{result.functional_tests_passed}/{result.functional_tests_passed + result.functional_tests_failed}</td>
                    <td class="{status_class}">{status_text}</td>
                </tr>
"""

            if result.errors:
                html += f"""
                <tr>
                    <td colspan="8" class="test-details">
                        <strong>Errors:</strong> {'; '.join(result.errors)}
                    </td>
                </tr>
"""

        html += """
            </tbody>
        </table>

        <h2>Functional Test Details</h2>
"""

        for name, result in sorted(results.items()):
            if result.functional_test_details:
                html += f"<h3>{name}</h3><table><thead><tr><th>Test</th><th>Status</th><th>Response Time</th></tr></thead><tbody>"
                for test in result.functional_test_details:
                    status = "PASS" if test['passed'] else "FAIL"
                    html += f"<tr><td>{test['test']}</td><td>{status}</td><td>{test.get('response_time_ms', 'N/A')}ms</td></tr>"
                html += "</tbody></table>"

        html += """
    </div>
</body>
</html>
"""

        with open(output_file, 'w') as f:
            f.write(html)

        print(f"HTML report generated: {output_file}")


def main():
    parser = argparse.ArgumentParser(
        description="Docker Benchmark & Functional Testing Suite",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument(
        "services",
        nargs="*",
        help="Services to benchmark (default: all)"
    )

    parser.add_argument(
        "--baseline",
        help="Baseline JSON file for comparison"
    )

    parser.add_argument(
        "--output-dir",
        default="./benchmark-results",
        help="Output directory for results"
    )

    parser.add_argument(
        "--parallel",
        action="store_true",
        help="Run benchmarks in parallel"
    )

    parser.add_argument(
        "--html",
        action="store_true",
        help="Generate HTML report"
    )

    args = parser.parse_args()

    print("""
╔════════════════════════════════════════════════════════════╗
║   Docker Benchmark & Functional Testing Suite             ║
║   AI Factory - Performance Validation                      ║
╚════════════════════════════════════════════════════════════╝
""")

    benchmark = DockerBenchmark(output_dir=args.output_dir)

    # Run benchmarks
    results = benchmark.benchmark_all(
        services=args.services if args.services else None,
        parallel=args.parallel
    )

    # Save results
    results_file = benchmark.save_results(results)

    # Compare with baseline if provided
    if args.baseline:
        benchmark.compare_results(args.baseline, results)

    # Generate HTML report
    if args.html:
        benchmark.generate_html_report(results)

    # Print summary
    print(f"\n{'='*60}")
    print("BENCHMARK SUMMARY")
    print(f"{'='*60}\n")

    for name, result in sorted(results.items()):
        status = "[PASS]" if result.healthcheck_passed and result.functional_tests_failed == 0 else "[FAIL]"
        print(f"{status} {name:30s} | Build: {result.build_time_seconds:6.1f}s | " +
              f"Size: {result.image_size_mb:6.1f}MB | " +
              f"Startup: {result.startup_time_seconds:5.1f}s | " +
              f"Tests: {result.functional_tests_passed}/{result.functional_tests_passed + result.functional_tests_failed}")

    # Exit code based on results
    all_passed = all(
        r.healthcheck_passed and r.functional_tests_failed == 0
        for r in results.values()
    )

    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
