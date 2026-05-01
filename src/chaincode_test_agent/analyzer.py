"""Chaincode source code analyzer.

Parses Go chaincode files using AST analysis and AI-powered semantic
understanding to design comprehensive test case matrices.
"""

import ast as go_ast  # placeholder — we parse Go manually via regex + AI
import re
from typing import Any


class ChaincodeAnalyzer:
    """Analyzes Hyperledger Fabric Go chaincode for test generation."""

    # Go struct definition pattern
    STRUCT_RE = re.compile(r"type\s+(\w+)\s+struct\s*\{([^}]*)\}", re.DOTALL)
    # Go function definition pattern
    FUNC_RE = re.compile(r"(?:func\s+\(\s*\w+\s+\*\w+\s*\)\s+)(\w+)\s*\(([^)]*)\)\s*(\([^)]*\)|\w+)?")
    # Simple function (no receiver)
    SIMPLE_FUNC_RE = re.compile(r"func\s+(\w+)\s*\(([^)]*)\)\s*(\([^)]*\)|\w+)?")
    # If/else branches
    IF_RE = re.compile(r"if\s+(.+?)\s*\{")
    # Switch statements
    SWITCH_RE = re.compile(r"switch\s+(.+?)\s*\{")
    # Error checks
    ERROR_CHECK_RE = re.compile(r"if\s+err\s*!=\s*nil")
    # Return statements
    RETURN_RE = re.compile(r"return\s+(.*)")
    # Invoke function (Fabric entry point)
    INVOKE_PATTERN = re.compile(r"func\s+\(\w+\s+\*\w+\)\s+Invoke\s*\(")

    def __init__(self, llm_backend):
        self.llm = llm_backend

    def extract_functions(self, source: str) -> list[dict[str, Any]]:
        """Extract callable function definitions from chaincode source."""
        functions = []

        # Find methods (functions with receivers)
        for match in self.FUNC_RE.finditer(source):
            func_name = match.group(1)
            if func_name in ("Invoke", "Init"):
                continue
            params = self._parse_params(match.group(2))
            returns = match.group(3) or "error"
            functions.append({
                "name": func_name,
                "type": "method",
                "params": params,
                "returns": returns,
            })

        # Find Init and Invoke
        for name in ("Init", "Invoke"):
            if name in source:
                functions.append({
                    "name": name,
                    "type": "fabric_entry",
                    "params": [{"name": "stub", "type": "ChaincodeStubInterface"}],
                    "returns": "pb.Response",
                })

        return functions

    def extract_structs(self, source: str) -> list[dict[str, Any]]:
        """Extract struct definitions (chaincode types)."""
        structs = []
        for match in self.STRUCT_RE.finditer(source):
            name = match.group(1)
            fields_raw = match.group(2).strip()
            fields = []
            for line in fields_raw.split("\n"):
                line = line.strip()
                if line:
                    parts = line.split()
                    if len(parts) >= 2:
                        fields.append({"name": parts[0], "type": parts[1]})
            structs.append({"name": name, "fields": fields})
        return structs

    def count_branches(self, source: str) -> dict[str, int]:
        """Count branching complexity metrics."""
        if_count = len(self.IF_RE.findall(source))
        switch_count = len(self.SWITCH_RE.findall(source))
        error_count = len(self.ERROR_CHECK_RE.findall(source))
        return {
            "if_statements": if_count,
            "switch_statements": switch_count,
            "error_checks": error_count,
            "total_branches": if_count + switch_count + error_count,
        }

    async def analyze(self, source: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        """Full analysis: static extraction + AI reasoning for test design."""
        # Static analysis
        functions = self.extract_functions(source)
        structs = self.extract_structs(source)
        branches = self.count_branches(source)

        # AI-powered test case design
        analysis = await self.llm.analyze(source, context=context)

        # Merge static and AI results
        result = {
            "functions": functions,
            "structs": structs,
            "branches": branches,
            "test_cases": analysis.get("test_cases", []),
            "uncovered_paths": analysis.get("uncovered_paths", []),
        }

        # If AI didn't return test cases, generate defaults from static analysis
        if not result["test_cases"]:
            result["test_cases"] = self._generate_default_test_cases(functions, branches)

        return result

    def _generate_default_test_cases(self, functions: list[dict], branches: dict) -> list[dict[str, Any]]:
        """Generate basic test cases when AI analysis is unavailable."""
        test_cases = []
        for func in functions:
            name = func["name"]
            test_cases.append({
                "name": f"Test{name}_Success",
                "function": name,
                "description": f"Test successful {name} invocation",
                "args": {},
                "expected": f"successful response from {name}",
                "branch": "happy path",
            })
            test_cases.append({
                "name": f"Test{name}_Failure",
                "function": name,
                "description": f"Test {name} with invalid input",
                "args": {},
                "expected": "error response",
                "branch": "error handling",
            })
        return test_cases

    def _parse_params(self, param_str: str) -> list[dict[str, str]]:
        """Parse Go function parameter string into structured format."""
        params = []
        if not param_str.strip():
            return params
        for p in param_str.split(","):
            p = p.strip()
            if not p:
                continue
            parts = p.split()
            if len(parts) >= 2:
                params.append({"name": parts[0], "type": parts[1]})
            elif len(parts) == 1:
                params.append({"name": "", "type": parts[0]})
        return params
