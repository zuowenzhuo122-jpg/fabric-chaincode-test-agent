package main

import (
	"testing"

	"github.com/hyperledger/fabric-chaincode-go/shim"
	"github.com/hyperledger/fabric-chaincode-go/shimtest"
	"github.com/stretchr/testify/assert"
)

// TestInit tests chaincode initialization
func TestInit(t *testing.T) {
	chaincode := &ProductTraceChaincode{}
	stub := shimtest.NewMockStub("product_trace", chaincode)
	assert.NotNil(t, stub)

	response := stub.MockInit("1", [][]byte{})
	assert.Equal(t, int(shim.OK), int(response.Status), "Init should succeed")
}

// TestRegisterItem tests item registration
func TestRegisterItem(t *testing.T) {
	chaincode := &ProductTraceChaincode{}
	stub := shimtest.NewMockStub("product_trace", chaincode)

	testCases := []struct {
		name           string
		args           [][]byte
		expectStatus   int
		expectContains string
	}{
		{
			"Register_Success",
			[][]byte{[]byte("registerItem"), []byte("ITEM001"), []byte("Premium Olive Oil"), []byte("food"), []byte("BATCH-OLIVE-001"), []byte("Greece"), []byte("farm_alpha")},
			int(shim.OK),
			"production",
		},
		{
			"Register_MissingArgs",
			[][]byte{[]byte("registerItem"), []byte("ITEM002")},
			int(shim.ERROR),
			"Invalid number of arguments",
		},
		{
			"Register_EmptyID",
			[][]byte{[]byte("registerItem"), []byte(""), []byte("Rice"), []byte("food"), []byte("B001"), []byte("China"), []byte("farmer")},
			int(shim.ERROR),
			"cannot be empty",
		},
		{
			"Register_Duplicate",
			[][]byte{[]byte("registerItem"), []byte("ITEM001"), []byte("Duplicate"), []byte("food"), []byte("B002"), []byte("Italy"), []byte("farm_beta")},
			int(shim.ERROR),
			"already registered",
		},
	}

	for _, tc := range testCases {
		t.Run(tc.name, func(t *testing.T) {
			response := stub.MockInvoke("tx-"+tc.name, tc.args)
			assert.Equal(t, tc.expectStatus, int(response.Status), "unexpected status for %s: %s", tc.name, string(response.Payload))
			if tc.expectContains != "" {
				assert.Contains(t, string(response.Payload), tc.expectContains, "unexpected payload for %s", tc.name)
			}
		})
	}
}

// TestRecordEvent tests trace event recording with stage validation
func TestRecordEvent(t *testing.T) {
	chaincode := &ProductTraceChaincode{}
	stub := shimtest.NewMockStub("product_trace", chaincode)

	// Register an item first
	stub.MockInvoke("tx1", [][]byte{[]byte("registerItem"), []byte("ITEM010"), []byte("Coffee Beans"), []byte("beverage"), []byte("BATCH-COFFEE"), []byte("Ethiopia"), []byte("farm_gamma")})

	testCases := []struct {
		name           string
		args           [][]byte
		expectStatus   int
		expectContains string
	}{
		{
			"RecordEvent_ProductionToProcessing",
			[][]byte{[]byte("recordEvent"), []byte("ITEM010"), []byte("processing"), []byte("factory_a"), []byte("Addis Ababa"), []byte("Roasted beans")},
			int(shim.OK),
			"processing",
		},
		{
			"RecordEvent_ProcessingToDistribution",
			[][]byte{[]byte("recordEvent"), []byte("ITEM010"), []byte("distribution"), []byte("logistics_b"), []byte("Djibouti Port"), []byte("Shipped to export")},
			int(shim.OK),
			"distribution",
		},
		{
			"RecordEvent_StageRegression",
			[][]byte{[]byte("recordEvent"), []byte("ITEM010"), []byte("processing"), []byte("factory_a"), []byte("Addis Ababa"), []byte("Cannot go back")},
			int(shim.ERROR),
			"Cannot regress stage",
		},
		{
			"RecordEvent_InvalidStage",
			[][]byte{[]byte("recordEvent"), []byte("ITEM010"), []byte("expired"), []byte("nobody"), []byte("nowhere"), []byte("invalid")},
			int(shim.ERROR),
			"Invalid stage",
		},
		{
			"RecordEvent_ItemNotFound",
			[][]byte{[]byte("recordEvent"), []byte("NONEXISTENT"), []byte("processing"), []byte("factory"), []byte("loc"), []byte("details")},
			int(shim.ERROR),
			"not found",
		},
		{
			"RecordEvent_MissingArgs",
			[][]byte{[]byte("recordEvent"), []byte("ITEM010"), []byte("retail")},
			int(shim.ERROR),
			"Invalid number of arguments",
		},
	}

	for _, tc := range testCases {
		t.Run(tc.name, func(t *testing.T) {
			response := stub.MockInvoke("tx-"+tc.name, tc.args)
			assert.Equal(t, tc.expectStatus, int(response.Status), "unexpected status for %s: %s", tc.name, string(response.Payload))
			assert.Contains(t, string(response.Payload), tc.expectContains, "unexpected payload for %s", tc.name)
		})
	}
}

// TestQueryItem tests item querying
func TestQueryItem(t *testing.T) {
	chaincode := &ProductTraceChaincode{}
	stub := shimtest.NewMockStub("product_trace", chaincode)

	stub.MockInvoke("tx1", [][]byte{[]byte("registerItem"), []byte("ITEM020"), []byte("Honey"), []byte("food"), []byte("BATCH-HONEY"), []byte("New Zealand"), []byte("apiary"})

	testCases := []struct {
		name           string
		args           [][]byte
		expectStatus   int
		expectContains string
	}{
		{
			"QueryItem_Success",
			[][]byte{[]byte("queryItem"), []byte("ITEM020")},
			int(shim.OK),
			"Honey",
		},
		{
			"QueryItem_NotFound",
			[][]byte{[]byte("queryItem"), []byte("NONEXISTENT")},
			int(shim.ERROR),
			"not found",
		},
	}

	for _, tc := range testCases {
		t.Run(tc.name, func(t *testing.T) {
			response := stub.MockInvoke("tx-"+tc.name, tc.args)
			assert.Equal(t, tc.expectStatus, int(response.Status))
			assert.Contains(t, string(response.Payload), tc.expectContains)
		})
	}
}

// TestVerifyAuthenticity tests authenticity verification
func TestVerifyAuthenticity(t *testing.T) {
	chaincode := &ProductTraceChaincode{}
	stub := shimtest.NewMockStub("product_trace", chaincode)

	// Register item and advance to distribution
	stub.MockInvoke("tx1", [][]byte{[]byte("registerItem"), []byte("ITEM030"), []byte("Organic Milk"), []byte("dairy"), []byte("BATCH-MILK"), []byte("New Zealand"), []byte("dairy_farm")})
	stub.MockInvoke("tx2", [][]byte{[]byte("recordEvent"), []byte("ITEM030"), []byte("processing"), []byte("plant"), []byte("Auckland"), []byte("Pasteurized")})
	stub.MockInvoke("tx3", [][]byte{[]byte("recordEvent"), []byte("ITEM030"), []byte("distribution"), []byte("truck"), []byte("Wellington"), []byte("In transit")})

	response := stub.MockInvoke("tx4", [][]byte{[]byte("verifyAuthenticity"), []byte("ITEM030")})
	assert.Equal(t, int(shim.OK), int(response.Status))
	assert.Contains(t, string(response.Payload), `"authentic":true`)

	// Test item with only one event (not authentic)
	stub.MockInvoke("tx5", [][]byte{[]byte("registerItem"), []byte("ITEM031"), []byte("Fresh Milk"), []byte("dairy"), []byte("BATCH-MILK2"), []byte("Australia"), []byte("farm_delta")})
	stub.MockInvoke("tx6", [][]byte{[]byte("recordEvent"), []byte("ITEM031"), []byte("processing"), []byte("plant"), []byte("Sydney"), []byte("Processed")})

	response = stub.MockInvoke("tx7", [][]byte{[]byte("verifyAuthenticity"), []byte("ITEM031")})
	assert.Contains(t, string(response.Payload), `"authentic":false`)
}

// TestInvokeUnknownFunction tests unknown function handling
func TestInvokeUnknownFunction(t *testing.T) {
	chaincode := &ProductTraceChaincode{}
	stub := shimtest.NewMockStub("product_trace", chaincode)

	response := stub.MockInvoke("tx1", [][]byte{[]byte("nonExistent")})
	assert.Equal(t, int(shim.ERROR), int(response.Status))
	assert.Contains(t, string(response.Payload), "Unknown function")
}
