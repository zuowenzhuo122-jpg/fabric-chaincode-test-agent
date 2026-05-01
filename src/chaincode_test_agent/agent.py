"""Main agent orchestrator.

Coordinates the full pipeline: analyze -> generate -> run -> collect -> report.
"""

import asyncio
import logging
import time
from pathlib import Path
from typing import Any

from .config import Config
from .models import LLMBackend, OpenAIBackend, ClaudeBackend, LocalBackend
from .analyzer import ChaincodeAnalyzer
from .test_generator import TestGenerator
from .docker_runner import DockerTestRunner
from .coverage_collector import CoverageCollector
from .report_generator import ReportGenerator

logger = logging.getLogger(__name__)


def create_backend(config: Config) -> LLMBackend:
    """Create LLM backend from config."""
    backend_type = config.get("ai_backend", "openai")
    kwargs = {
        "model": config.get("model"),
        "temperature": config.get("temperature", 0.2),
        "max_tokens": config.get("max_tokens", 8192),
    }
    if config.get("api_key"):
        kwargs["api_key"] = config.get("api_key")
    if config.get("base_url"):
        kwargs["base_url"] = config.get("base_url")

    backends = {
        "openai": OpenAIBackend,
        "claude": ClaudeBackend,
        "local": LocalBackend,
    }

    backend_cls = backends.get(backend_type, OpenAIBackend)
    return backend_cls(**kwargs)


class ChaincodeTestAgent:
    """Orchestrates the chaincode testing pipeline."""

    def __init__(self, config: Config | None = None, config_path: str | None = None):
        self.config = config or Config(config_path)
        self.backend = create_backend(self.config)
        self.analyzer = ChaincodeAnalyzer(self.backend)
        self.generator = TestGenerator()
        self.docker_runner = DockerTestRunner(self.config.get("docker", {}))
        self.coverage = CoverageCollector()
        self.report_gen = ReportGenerator()

    async def analyze(self, chaincode_path: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        """Analyze chaincode and return test case design."""
        source = self._read_chaincode(chaincode_path)
        project_name = Path(chaincode_path).parent.name

        logger.info(f"Analyzing chaincode from {chaincode_path} using {self.backend.name}")
        analysis = await self.analyzer.analyze(source, context=context)
        analysis["source"] = source
        analysis["project_name"] = project_name

        logger.info(f"Analysis complete: {len(analysis.get('test_cases', []))} test cases designed")
        return analysis

    async def generate(self, analysis: dict[str, Any], output_path: str | None = None) -> str:
        """Generate Go test code from analysis."""
        source = analysis.get("source", "")
        chaincode_type = self._detect_type(source)
        package_name = "main"

        test_code = self.generator.generate(
            analysis=analysis,
            chaincode_source=source,
            package_name=package_name,
            chaincode_type=chaincode_type,
        )

        if output_path:
            saved = self.generator.save(test_code, output_path)
            logger.info(f"Test code saved to {saved}")

        return test_code

    async def run(self, chaincode_path: str, output_dir: str | None = None) -> dict[str, Any]:
        """Run the full pipeline: analyze -> generate -> test -> report.

        Returns:
            dict with analysis, test_results, coverage_report, report_path.
        """
        start = time.time()
        chaincode_dir = Path(chaincode_path).parent if Path(chaincode_path).is_file() else Path(chaincode_path)
        project_name = chaincode_dir.name

        # Step 1: Analyze
        logger.info("Step 1/5: Analyzing chaincode...")
        analysis = await self.analyze(chaincode_path)
        logger.info(f"  Found {len(analysis.get('functions', []))} functions, {len(analysis.get('test_cases', []))} test cases")

        # Step 2: Generate test code
        logger.info("Step 2/5: Generating test code...")
        test_filename = f"{analysis['project_name']}_generated_test.go"
        test_path = str(chaincode_dir / test_filename)
        test_code = await self.generate(analysis, test_path)
        logger.info(f"  Generated {len(test_code)} bytes of test code")

        # Step 3: Run tests
        logger.info("Step 3/5: Running tests...")
        test_results = self.docker_runner.run_tests(str(chaincode_dir))
        logger.info(f"  Tests {'passed' if test_results['success'] else 'failed'} in {test_results['duration']:.1f}s")

        # Step 4: Collect coverage
        logger.info("Step 4/5: Collecting coverage data...")
        coverage_report = None
        if test_results.get("coverage_profile"):
            coverage_report = self.coverage.parse_profile(test_results["coverage_profile"])
            logger.info(f"  Coverage: {coverage_report.percentage}%")

        # Step 5: Generate report
        logger.info("Step 5/5: Generating report...")
        report_dir = output_dir or str(chaincode_dir / "reports")
        report_path = str(Path(report_dir) / "test_report.md")

        if coverage_report:
            report_content = self.report_gen.generate_markdown(
                coverage_report=coverage_report,
                analysis=analysis,
                test_results=test_results,
                project_name=project_name,
                ai_backend=self.backend.name,
            )
            self.report_gen.save(report_content, report_path)

            # Also generate HTML
            html_path = str(Path(report_dir) / "test_report.html")
            self.report_gen.generate_html(report_content, html_path)
        else:
            report_content = "No coverage data available."

        duration = time.time() - start
        logger.info(f"Pipeline complete in {duration:.1f}s")

        return {
            "analysis": analysis,
            "test_results": test_results,
            "coverage_report": coverage_report,
            "report_path": report_path,
            "duration": duration,
        }

    def _read_chaincode(self, path: str) -> str:
        """Read chaincode source file(s)."""
        p = Path(path)
        if p.is_file() and p.suffix == ".go":
            return p.read_text(encoding="utf-8")
        if p.is_dir():
            # Read all .go files
            sources = []
            for go_file in sorted(p.glob("*.go")):
                if not go_file.name.endswith("_test.go"):
                    sources.append(go_file.read_text(encoding="utf-8"))
            return "\n\n".join(sources)
        raise FileNotFoundError(f"Chaincode not found: {path}")

    def _detect_type(self, source: str) -> str:
        """Detect chaincode struct type name."""
        import re
        match = re.search(r"type\s+(\w*Chaincode\w*)\s+struct", source)
        if match:
            return match.group(1)
        match = re.search(r"type\s+(\w+)\s+struct", source)
        if match:
            return match.group(1)
        return "Chaincode"
