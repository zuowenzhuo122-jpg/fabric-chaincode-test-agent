"""Coverage data collector and parser.

Parses Go coverage profiles and computes coverage statistics.
"""

import re
import logging
from pathlib import Path
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class FunctionCoverage:
    """Coverage data for a single function."""
    name: str
    file: str
    start_line: int
    end_line: int
    total_stmts: int = 0
    covered_stmts: int = 0

    @property
    def percentage(self) -> float:
        if self.total_stmts == 0:
            return 0.0
        return round(self.covered_stmts / self.total_stmts * 100, 1)

    @property
    def is_fully_covered(self) -> bool:
        return self.covered_stmts == self.total_stmts


@dataclass
class FileCoverage:
    """Coverage data for a single file."""
    path: str
    functions: list[FunctionCoverage] = field(default_factory=list)
    total_stmts: int = 0
    covered_stmts: int = 0

    @property
    def percentage(self) -> float:
        if self.total_stmts == 0:
            return 0.0
        return round(self.covered_stmts / self.total_stmts * 100, 1)


@dataclass
class CoverageReport:
    """Complete coverage report."""
    files: list[FileCoverage] = field(default_factory=list)
    total_stmts: int = 0
    total_covered: int = 0
    threshold: float = 80.0

    @property
    def percentage(self) -> float:
        if self.total_stmts == 0:
            return 0.0
        return round(self.total_covered / self.total_stmts * 100, 1)

    @property
    def meets_threshold(self) -> bool:
        return self.percentage >= self.threshold

    @property
    def uncovered_functions(self) -> list[FunctionCoverage]:
        return [f for f in self.functions if not f.is_fully_covered]

    def functions_by_coverage(self) -> list[FunctionCoverage]:
        """Return functions sorted by coverage (worst first)."""
        return sorted(self.functions, key=lambda f: f.percentage)


class CoverageCollector:
    """Parses and analyzes Go coverage profiles."""

    # Go cover profile format: filename:startLine.startCol,endLine.endCol numStmts count
    PROFILE_LINE_RE = re.compile(
        r"(.+):(\d+)\.(\d+),(\d+)\.(\d+)\s+(\d+)\s+(\d+)"
    )
    MODE_LINE_RE = re.compile(r"mode:\s+(\w+)")

    def parse_profile(self, profile_path: str) -> CoverageReport:
        """Parse a Go coverage profile file.

        Args:
            profile_path: Path to the coverage.out file.

        Returns:
            CoverageReport with parsed data.
        """
        path = Path(profile_path)
        if not path.exists():
            raise FileNotFoundError(f"Coverage profile not found: {profile_path}")

        report = CoverageReport(threshold=self._get_threshold(profile_path))
        current_file: FileCoverage | None = None
        func_map: dict[str, FunctionCoverage] = {}

        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue

                # Skip mode line
                if self.MODE_LINE_RE.match(line):
                    continue

                match = self.PROFILE_LINE_RE.match(line)
                if not match:
                    continue

                filename = match.group(1)
                start_line = int(match.group(2))
                end_line = int(match.group(4))
                num_stmts = int(match.group(6))
                count = int(match.group(7))

                # New file
                if current_file is None or current_file.path != filename:
                    current_file = FileCoverage(path=filename)
                    report.files.append(current_file)

                current_file.total_stmts += num_stmts
                report.total_stmts += num_stmts

                if count > 0:
                    current_file.covered_stmts += num_stmts
                    report.total_covered += num_stmts

                # Track function coverage
                func_name = self._infer_function(filename, start_line)
                if func_name:
                    if func_name not in func_map:
                        fc = FunctionCoverage(
                            name=func_name,
                            file=filename,
                            start_line=start_line,
                            end_line=end_line,
                        )
                        func_map[func_name] = fc
                        current_file.functions.append(fc)
                    fc = func_map[func_name]
                    fc.total_stmts += num_stmts
                    if count > 0:
                        fc.covered_stmts += num_stmts

        return report

    def parse_profile_text(self, text: str) -> CoverageReport:
        """Parse coverage from raw text output."""
        import tempfile
        with tempfile.NamedTemporaryFile(mode="w", suffix=".out", delete=False) as f:
            f.write(text)
            f.flush()
            return self.parse_profile(f.name)

    def get_uncovered_lines(self, report: CoverageReport) -> list[dict[str, Any]]:
        """Get a list of uncovered line ranges across all files."""
        uncovered = []
        for fc in report.functions_by_coverage():
            if not fc.is_fully_covered:
                uncovered.append({
                    "function": fc.name,
                    "file": fc.file,
                    "start_line": fc.start_line,
                    "end_line": fc.end_line,
                    "coverage": fc.percentage,
                })
        return uncovered

    def summary(self, report: CoverageReport) -> str:
        """Generate a human-readable coverage summary."""
        lines = []
        lines.append(f"Overall Coverage: {report.percentage}%")
        lines.append(f"Threshold: {report.threshold}%")
        lines.append(f"Status: {'PASS' if report.meets_threshold else 'FAIL'}")
        lines.append("")
        lines.append("Files:")
        for fc in report.files:
            status = "✓" if fc.percentage >= report.threshold else "✗"
            lines.append(f"  {status} {fc.path}: {fc.percentage}% ({fc.covered_stmts}/{fc.total_stmts})")
        lines.append("")
        lines.append("Functions (sorted by coverage):")
        for fc in report.functions_by_coverage():
            lines.append(f"  {fc.name} ({fc.file}): {fc.percentage}%")
        return "\n".join(lines)

    def _infer_function(self, filename: str, line: int) -> str | None:
        """Infer function name from filename and line (approximation)."""
        from pathlib import Path
        p = Path(filename)
        if not p.exists():
            return None
        try:
            source = p.read_text(encoding="utf-8")
            func_lines = source.split("\n")
            # Search backwards from the line to find 'func '
            for i in range(min(line - 1, len(func_lines)) - 1, max(0, line - 50), -1):
                line_text = func_lines[i].strip()
                if line_text.startswith("func "):
                    import re
                    match = re.search(r"func\s+(?:\([^)]+\)\s+)?(\w+)", line_text)
                    if match:
                        return match.group(1)
        except Exception:
            pass
        return None

    def _get_threshold(self, profile_path: str) -> float:
        """Get coverage threshold from config or default."""
        return 80.0
