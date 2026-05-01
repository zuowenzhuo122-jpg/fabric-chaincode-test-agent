"""Tests for the test code generator."""

import pytest
from chaincode_test_agent.test_generator import TestGenerator as CodeGen


SAMPLE_ANALYSIS = {
    "functions": [
        {"name": "createProduct", "type": "method", "params": [], "returns": "error"},
        {"name": "queryProduct", "type": "method", "params": [], "returns": "error"},
    ],
    "test_cases": [
        {
            "name": "TestCreateProduct_Success",
            "function": "createProduct",
            "description": "Test product creation",
            "args": {"id": "P001", "name": "Rice"},
            "expected": "success",
            "branch": "happy path",
        },
        {
            "name": "TestCreateProduct_EmptyID",
            "function": "createProduct",
            "description": "Test empty ID validation",
            "args": {"id": ""},
            "expected": "error",
            "branch": "error handling",
        },
    ],
}

SAMPLE_CHAINCODE = """package main

type SupplyChainChaincode struct{}

func (s *SupplyChainChaincode) createProduct(args []string) error {
    return nil
}

func (s *SupplyChainChaincode) queryProduct(args []string) error {
    return nil
}
"""


class TestCodeGen:
    def test_generate_produces_valid_go(self):
        gen = CodeGen()
        code = gen.generate(SAMPLE_ANALYSIS, SAMPLE_CHAINCODE, chaincode_type="SupplyChainChaincode")

        assert "package main" in code
        assert "import" in code
        assert "TestCreateProduct" in code
        assert "TestQueryProduct" in code
        assert "TestInit" in code
        assert "MockStub" in code
        assert "testCases" in code

    def test_generate_includes_table_pattern(self):
        gen = CodeGen()
        code = gen.generate(SAMPLE_ANALYSIS, SAMPLE_CHAINCODE, chaincode_type="SupplyChainChaincode")

        assert "[]struct" in code
        assert "t.Run" in code

    def test_generate_handles_empty_test_cases(self):
        analysis = {"functions": [{"name": "foo", "type": "method"}], "test_cases": []}
        gen = CodeGen()
        code = gen.generate(analysis, SAMPLE_CHAINCODE)

        assert "TestFoo" in code
        assert "testCases" in code

    def test_detect_chaincode_type(self):
        gen = CodeGen()
        result = gen._detect_chaincode_type(SAMPLE_CHAINCODE)
        assert result == "SupplyChainChaincode"

    def test_detect_chaincode_type_fallback(self):
        gen = CodeGen()
        result = gen._detect_chaincode_type("type Foo struct {}")
        assert result == "Foo"

    def test_dict_to_go_bytes(self):
        gen = CodeGen()
        result = gen._dict_to_go_bytes({"id": "P001", "name": "Rice"})
        assert '[]byte("id")' in result
        assert '[]byte("P001")' in result
