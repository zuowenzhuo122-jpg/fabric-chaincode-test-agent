"""Go test code generator for Hyperledger Fabric chaincode.

Generates table-driven test files using Fabric's MockStub pattern.
"""

import re
from pathlib import Path
from typing import Any


# Go test template
GO_TEST_HEADER = """package {package_name}

import (
\t"fmt"
\t"testing"

\t"github.com/hyperledger/fabric-chaincode-go/shim"
\t"github.com/hyperledger/fabric-chaincode-go/shimtest"
\t"github.com/stretchr/testify/assert"
)

"""

GO_TEST_FUNC_TEMPLATE = """func Test{func_name}(t *testing.T) {{
\tchaincode := &{chaincode_type}{{}}
\tstub := shimtest.NewMockStub("{chaincode_name}", chaincode)
\tassert.NotNil(t, stub)

{test_body}
}}

"""

TABLE_DRIVEN_TEST_TEMPLATE = """\ttestCases := []struct {{
\t\tname            string
\t\tfunction        string
\t\targs            [][]byte
\t\texpectStatus    int
\t\texpectContains  string
\t}}{{
{table_entries}
\t}}

\tfor _, tc := range testCases {{
\t\tt.Run(tc.name, func(t *testing.T) {{
\t\t\tresponse := stub.MockInvoke("tx-{function}", tc.args)
\t\t\tassert.Equal(t, tc.expectStatus, int(response.Status), "unexpected status for %s", tc.name)
\t\t\tif tc.expectContains != "" {{
\t\t\t\tassert.Contains(t, string(response.Payload), tc.expectContains, "unexpected payload for %s", tc.name)
\t\t\t}}
\t\t}})
\t}}"""


class TestGenerator:
    """Generates Go test code from analysis results."""

    def __init__(self):
        pass

    def generate(
        self,
        analysis: dict[str, Any],
        chaincode_source: str,
        package_name: str = "main",
        chaincode_type: str = "Chaincode",
    ) -> str:
        """Generate complete Go test file source.

        Args:
            analysis: Test case analysis from the analyzer.
            chaincode_source: Original chaincode source code.
            package_name: Go package name for the test file.
            chaincode_type: Name of the chaincode struct type.

        Returns:
            Complete Go test file source code.
        """
        # Detect chaincode type name from source if not provided
        chaincode_type = chaincode_type or self._detect_chaincode_type(chaincode_source)

        # Extract invoke functions from test cases
        test_cases = analysis.get("test_cases", [])
        functions = analysis.get("functions", [])

        # Group test cases by target function
        func_test_map: dict[str, list[dict]] = {}
        for tc in test_cases:
            func_name = tc.get("function", "Invoke")
            func_test_map.setdefault(func_name, []).append(tc)

        # Build test file
        output = GO_TEST_HEADER.format(package_name=package_name)

        # Generate a test for each function
        for func in functions:
            func_name = func["name"]
            cases = func_test_map.get(func_name, [])
            test_body = self._generate_table_test(func_name, cases, chaincode_type)
            output += GO_TEST_FUNC_TEMPLATE.format(
                func_name=func_name,
                chaincode_type=chaincode_type,
                chaincode_name=chaincode_type.lower(),
                test_body=test_body,
            )

        # If there are test cases not tied to known functions, add a general Invoke test
        all_known_funcs = {f["name"] for f in functions}
        orphan_cases = [tc for tc in test_cases if tc.get("function", "Invoke") not in all_known_funcs]
        if orphan_cases:
            test_body = self._generate_table_test("Invoke", orphan_cases, chaincode_type)
            output += GO_TEST_FUNC_TEMPLATE.format(
                func_name="Invoke",
                chaincode_type=chaincode_type,
                chaincode_name=chaincode_type.lower(),
                test_body=test_body,
            )

        # Add Init test
        output += self._generate_init_test(chaincode_type)

        return output

    def _generate_table_test(self, func_name: str, test_cases: list[dict], chaincode_type: str) -> str:
        """Generate a single table-driven test function body."""
        if not test_cases:
            test_cases = [
                {
                    "name": "BasicInvoke",
                    "function": func_name,
                    "args": f'[][]byte{{[]byte("{func_name.lower()}")}}',
                    "expectStatus": 200,
                    "expectContains": "",
                },
            ]

        entries = []
        for tc in test_cases:
            args = tc.get("args", "[][]byte{}")
            if isinstance(args, dict):
                args_str = self._dict_to_go_bytes(args)
            else:
                args_str = str(args)
            expect_status = tc.get("expectStatus", 200)
            expect_contains = tc.get("expectContains", tc.get("expected", ""))
            # Escape Go string literals
            expect_contains = expect_contains.replace('"', '\\"')

            name = tc.get("name", "TestCase")
            entry = f'\t\t{{"{name}", "{func_name.lower()}", {args_str}, {expect_status}, "{expect_contains}"}},'
            entries.append(entry)

        if not entries:
            entries.append(f'\t\t{{"BasicTest", "{func_name.lower()}", [][]byte{{}}, 200, ""}},')

        return TABLE_DRIVEN_TEST_TEMPLATE.format(
            function=func_name.lower(),
            table_entries="\n".join(entries),
        )

    def _generate_init_test(self, chaincode_type: str) -> str:
        """Generate TestInit function."""
        return f"""func TestInit(t *testing.T) {{
\tchaincode := &{chaincode_type}{{}}
\tstub := shimtest.NewMockStub("init", chaincode)
\tassert.NotNil(t, stub)

\tresponse := stub.MockInit("1", [][]byte{{}})
\tassert.Equal(t, int(shim.OK), int(response.Status), "Init should succeed")
}}
"""

    def _detect_chaincode_type(self, source: str) -> str:
        """Detect the chaincode struct type name from source."""
        # Look for "type Xxx struct {" pattern, first one is usually the chaincode
        match = re.search(r"type\s+(\w+Chaincode\w*)\s+struct", source)
        if match:
            return match.group(1)
        match = re.search(r"type\s+(\w+)\s+struct", source)
        if match:
            return match.group(1)
        return "Chaincode"

    def _dict_to_go_bytes(self, args: dict) -> str:
        """Convert a dict of args to Go [][]byte format."""
        parts = []
        for k, v in args.items():
            parts.append(f'[]byte("{k}")')
            parts.append(f'[]byte("{v}")')
        return "[][]byte{" + ", ".join(parts) + "}"

    def save(self, source: str, output_path: str) -> str:
        """Generate and save test file to disk.

        Returns:
            The path to the saved test file.
        """
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
        return str(path)
