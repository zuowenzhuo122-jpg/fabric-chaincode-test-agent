"""Docker-based Fabric test network runner.

Manages Docker containers for running chaincode tests and collecting coverage.
"""

import subprocess
import time
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


class DockerTestRunner:
    """Runs Go chaincode tests inside Docker containers."""

    def __init__(self, config: dict[str, Any] | None = None):
        self.config = config or {}
        self.network_name = self.config.get("network_name", "fabric_test_net")
        self.timeout = self.config.get("timeout_seconds", 300)

    def run_tests(self, chaincode_dir: str, extra_args: list[str] | None = None) -> dict[str, Any]:
        """Run go test in a Docker container for the given chaincode directory.

        Args:
            chaincode_dir: Path to the Go chaincode module directory.
            extra_args: Additional arguments to pass to go test.

        Returns:
            dict with stdout, stderr, return_code, coverage_file, duration.
        """
        chaincode_path = Path(chaincode_dir).resolve()
        if not chaincode_path.exists():
            raise FileNotFoundError(f"Chaincode directory not found: {chaincode_dir}")

        # Build coverage profile path
        cover_profile = str(chaincode_path / "coverage.out")
        cover_html = str(chaincode_path / "coverage.html")

        cmd = [
            "go", "test",
            "-v",
            f"-coverprofile={cover_profile}",
            f"-coverpkg=./...",
            "-timeout", f"{self.timeout}s",
        ]
        if extra_args:
            cmd.extend(extra_args)

        logger.info(f"Running tests in {chaincode_dir}: {' '.join(cmd)}")
        start_time = time.time()

        try:
            result = subprocess.run(
                cmd,
                cwd=str(chaincode_path),
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
            duration = time.time() - start_time

            # Generate HTML coverage report
            self._generate_html_coverage(cover_profile, cover_html)

            return {
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.returncode,
                "coverage_profile": cover_profile,
                "coverage_html": cover_html,
                "duration": duration,
                "success": result.returncode == 0,
            }
        except subprocess.TimeoutExpired:
            duration = time.time() - start_time
            return {
                "stdout": "",
                "stderr": f"Test execution timed out after {self.timeout}s",
                "return_code": -1,
                "coverage_profile": None,
                "coverage_html": None,
                "duration": duration,
                "success": False,
            }

    def run_tests_docker(self, chaincode_dir: str, image: str = "golang:1.21") -> dict[str, Any]:
        """Run tests inside a Docker container with the Go toolchain.

        Useful when the host doesn't have Go installed.
        """
        import docker

        client = docker.from_env()
        chaincode_path = Path(chaincode_dir).resolve()

        container_cmd = (
            "cd /chaincode && "
            "go mod tidy && "
            f"go test -v -coverprofile=/chaincode/coverage.out -coverpkg=./... -timeout {self.timeout}s && "
            "go tool cover -html=coverage.out -o coverage.html"
        )

        logger.info(f"Running tests in Docker container (image: {image})")
        container = client.containers.run(
            image,
            command=["sh", "-c", container_cmd],
            volumes={str(chaincode_path): {"bind": "/chaincode", "mode": "rw"}},
            working_dir="/chaincode",
            detach=True,
            remove=False,
        )

        try:
            exit_code = container.wait(timeout=self.timeout)
            logs = container.logs().decode("utf-8")
            result_code = exit_code.get("StatusCode", 1) if isinstance(exit_code, dict) else exit_code

            return {
                "stdout": logs,
                "stderr": "",
                "return_code": result_code,
                "coverage_profile": str(chaincode_path / "coverage.out"),
                "coverage_html": str(chaincode_path / "coverage.html"),
                "duration": 0,
                "success": result_code == 0,
            }
        finally:
            try:
                container.remove(force=True)
            except Exception:
                pass

    def _generate_html_coverage(self, profile_path: str, html_path: str) -> None:
        """Generate HTML coverage report from profile."""
        if not Path(profile_path).exists():
            logger.warning(f"Coverage profile not found: {profile_path}")
            return
        try:
            subprocess.run(
                ["go", "tool", "cover", f"-html={profile_path}", f"-o={html_path}"],
                capture_output=True,
                timeout=30,
            )
        except (subprocess.TimeoutExpired, FileNotFoundError):
            logger.warning("Failed to generate HTML coverage report")

    def cleanup(self) -> None:
        """Clean up any Docker resources."""
        try:
            import docker
            client = docker.from_env()
            # Remove any stopped test containers
            for container in client.containers.list(all=True):
                if "fabric_test" in container.name:
                    container.remove(force=True)
        except Exception as e:
            logger.debug(f"Cleanup error (non-fatal): {e}")
