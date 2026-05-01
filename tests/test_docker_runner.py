"""Tests for the Docker runner."""

import pytest
from unittest.mock import patch, MagicMock
from chaincode_test_agent.docker_runner import DockerTestRunner


class TestDockerTestRunner:
    def test_default_config(self):
        runner = DockerTestRunner()
        assert runner.network_name == "fabric_test_net"
        assert runner.timeout == 300

    def test_custom_config(self):
        runner = DockerTestRunner({"network_name": "custom_net", "timeout_seconds": 60})
        assert runner.network_name == "custom_net"
        assert runner.timeout == 60

    @patch("subprocess.run")
    @patch("pathlib.Path.exists")
    def test_run_tests_success(self, mock_exists, mock_run):
        mock_exists.return_value = True
        mock_run.return_value = MagicMock(
            stdout="PASS",
            stderr="",
            returncode=0,
        )

        runner = DockerTestRunner()
        with patch.object(runner, "_generate_html_coverage"):
            result = runner.run_tests("/fake/path")

        assert result["success"] is True
        assert result["return_code"] == 0

    def test_run_tests_file_not_found(self):
        runner = DockerTestRunner()
        with pytest.raises(FileNotFoundError):
            runner.run_tests("/nonexistent/path")

    @patch("subprocess.run")
    @patch("pathlib.Path.exists")
    def test_run_tests_failure(self, mock_exists, mock_run):
        mock_exists.return_value = True
        mock_run.return_value = MagicMock(
            stdout="",
            stderr="FAIL",
            returncode=1,
        )

        runner = DockerTestRunner()
        with patch.object(runner, "_generate_html_coverage"):
            result = runner.run_tests("/fake/path")

        assert result["success"] is False
        assert result["return_code"] == 1
