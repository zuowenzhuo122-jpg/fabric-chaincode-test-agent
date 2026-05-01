"""Tests for the chaincode analyzer."""

import pytest
from chaincode_test_agent.analyzer import ChaincodeAnalyzer


class MockLLMBackend:
    """Mock LLM backend for testing."""

    async def analyze(self, source, context=None):
        return {
            "test_cases": [
                {
                    "name": "TestCreate_Success",
                    "function": "createProduct",
                    "description": "Test successful product creation",
                    "args": {"id": "P001", "name": "Rice"},
                    "expected": "success",
                    "branch": "happy path",
                }
            ],
            "uncovered_paths": [],
        }

    async def generate(self, analysis, source):
        return "// generated test"

    async def chat(self, messages, **kwargs):
        return '{"test_cases": [], "uncovered_paths": []}'

    @property
    def name(self):
        return "Mock"


SAMPLE_CHAINCODE = """package main

import (
    "github.com/hyperledger/fabric-chaincode-go/shim"
    "github.com/hyperledger/fabric-protos-go/peer"
)

type SimpleChaincode struct{}

func (s *SimpleChaincode) Init(stub shim.ChaincodeStubInterface) peer.Response {
    return shim.Success(nil)
}

func (s *SimpleChaincode) Invoke(stub shim.ChaincodeStubInterface) peer.Response {
    fn, args := stub.GetFunctionAndParameters()
    if fn == "create" {
        return s.create(stub, args)
    } else if fn == "query" {
        return s.query(stub, args)
    }
    return shim.Error("Unknown function")
}

func (s *SimpleChaincode) create(stub shim.ChaincodeStubInterface, args []string) peer.Response {
    if len(args) != 2 {
        return shim.Error("Invalid args")
    }
    if args[0] == "" {
        return shim.Error("Empty ID")
    }
    return shim.Success([]byte("created"))
}

func (s *SimpleChaincode) query(stub shim.ChaincodeStubInterface, args []string) peer.Response {
    if len(args) != 1 {
        return shim.Error("Invalid args")
    }
    return shim.Success([]byte("result"))
}
"""


class TestChaincodeAnalyzer:
    def test_extract_functions(self):
        analyzer = ChaincodeAnalyzer(MockLLMBackend())
        functions = analyzer.extract_functions(SAMPLE_CHAINCODE)

        func_names = [f["name"] for f in functions]
        assert "create" in func_names
        assert "query" in func_names
        assert "Init" in func_names
        assert "Invoke" in func_names

    def test_extract_structs(self):
        analyzer = ChaincodeAnalyzer(MockLLMBackend())
        structs = analyzer.extract_structs(SAMPLE_CHAINCODE)

        assert len(structs) == 1
        assert structs[0]["name"] == "SimpleChaincode"

    def test_count_branches(self):
        analyzer = ChaincodeAnalyzer(MockLLMBackend())
        branches = analyzer.count_branches(SAMPLE_CHAINCODE)

        assert branches["if_statements"] >= 2
        assert branches["total_branches"] >= 2

    def test_analyze_merges_results(self):
        analyzer = ChaincodeAnalyzer(MockLLMBackend())
        import asyncio
        result = asyncio.get_event_loop().run_until_complete(
            analyzer.analyze(SAMPLE_CHAINCODE)
        )

        assert "functions" in result
        assert "test_cases" in result
        assert "structs" in result
        assert "branches" in result

    def test_parse_params(self):
        analyzer = ChaincodeAnalyzer(MockLLMBackend())
        params = analyzer._parse_params("name string, value int")

        assert len(params) == 2
        assert params[0]["name"] == "name"
        assert params[0]["type"] == "string"

    def test_parse_params_empty(self):
        analyzer = ChaincodeAnalyzer(MockLLMBackend())
        params = analyzer._parse_params("")
        assert len(params) == 0
