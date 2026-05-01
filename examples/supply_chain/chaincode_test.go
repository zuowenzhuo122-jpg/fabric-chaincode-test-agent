package main

import (
	"encoding/json"
	"fmt"
	"testing"
	"time"

	"github.com/hyperledger/fabric-chaincode-go/shim"
	"github.com/hyperledger/fabric-chaincode-go/shimtest"
	"github.com/stretchr/testify/assert"
)

// TestInit tests chaincode initialization
func TestInit(t *testing.T) {
	chaincode := &SupplyChainChaincode{}
	stub := shimtest.NewMockStub("supply_chain", chaincode)
	assert.NotNil(t, stub)

	response := stub.MockInit("1", [][]byte{})
	assert.Equal(t, int(shim.OK), int(response.Status), "Init should succeed")
}

// TestCreateProduct tests product creation
func TestCreateProduct(t *testing.T) {
	chaincode := &SupplyChainChaincode{}
	stub := shimtest.NewMockStub("supply_chain", chaincode)

	testCases := []struct {
		name           string
		args           [][]byte
		expectStatus   int
		expectContains string
	}{
		{
			"CreateProduct_Success",
			[][]byte{[]byte("createProduct"), []byte("P001"), []byte("Organic Rice"), []byte("Vietnam"), []byte("farmer_a"), []byte("BATCH-2024-001")},
			int(shim.OK),
			"P001",
		},
		{
			"CreateProduct_MissingArgs",
			[][]byte{[]byte("createProduct"), []byte("P002")},
			int(shim.ERROR),
			"Invalid number of arguments",
		},
		{
			"CreateProduct_EmptyID",
			[][]byte{[]byte("createProduct"), []byte(""), []byte("Rice"), []byte("China"), []byte("farmer_b"), []byte("BATCH-002")},
			int(shim.ERROR),
			"Product ID cannot be empty",
		},
		{
			"CreateProduct_EmptyName",
			[][]byte{[]byte("createProduct"), []byte("P003"), []byte(""), []byte("China"), []byte("farmer_c"), []byte("BATCH-003")},
			int(shim.ERROR),
			"Product name cannot be empty",
		},
		{
			"CreateProduct_EmptyOwner",
			[][]byte{[]byte("createProduct"), []byte("P004"), []byte("Wheat"), []byte("USA"), []byte(""), []byte("BATCH-004")},
			int(shim.ERROR),
			"Product owner cannot be empty",
		},
		{
			"CreateProduct_DuplicateID",
			[][]byte{[]byte("createProduct"), []byte("P001"), []byte("Organic Rice"), []byte("Vietnam"), []byte("farmer_a"), []byte("BATCH-2024-001")},
			int(shim.ERROR),
			"already exists",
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

// TestQueryProduct tests product querying
func TestQueryProduct(t *testing.T) {
	chaincode := &SupplyChainChaincode{}
	stub := shimtest.NewMockStub("supply_chain", chaincode)

	// First create a product
	stub.MockInvoke("tx1", [][]byte{[]byte("createProduct"), []byte("P100"), []byte("Green Tea"), []byte("China"), []byte("producer_x"), []byte("BATCH-TEA-001")})

	testCases := []struct {
		name           string
		args           [][]byte
		expectStatus   int
		expectContains string
	}{
		{
			"QueryProduct_Success",
			[][]byte{[]byte("queryProduct"), []byte("P100")},
			int(shim.OK),
			"Green Tea",
		},
		{
			"QueryProduct_NotFound",
			[][]byte{[]byte("queryProduct"), []byte("NONEXISTENT")},
			int(shim.ERROR),
			"not found",
		},
		{
			"QueryProduct_EmptyID",
			[][]byte{[]byte("queryProduct"), []byte("")},
			int(shim.ERROR),
			"cannot be empty",
		},
	}

	for _, tc := range testCases {
		t.Run(tc.name, func(t *testing.T) {
			response := stub.MockInvoke("tx-"+tc.name, tc.args)
			assert.Equal(t, tc.expectStatus, int(response.Status), "unexpected status for %s", tc.name)
			assert.Contains(t, string(response.Payload), tc.expectContains, "unexpected payload for %s", tc.name)
		})
	}
}

// TestTransferProduct tests ownership transfer
func TestTransferProduct(t *testing.T) {
	chaincode := &SupplyChainChaincode{}
	stub := shimtest.NewMockStub("supply_chain", chaincode)

	// Create and setup
	stub.MockInvoke("tx1", [][]byte{[]byte("createProduct"), []byte("P200"), []byte("Coffee Beans"), []byte("Brazil"), []byte("producer_y"), []byte("BATCH-COFFEE-001")})

	testCases := []struct {
		name           string
		args           [][]byte
		expectStatus   int
		expectContains string
	}{
		{
			"TransferProduct_Success",
			[][]byte{[]byte("transferProduct"), []byte("P200"), []byte("producer_y"), []byte("distributor_a")},
			int(shim.OK),
			"distributor_a",
		},
		{
			"TransferProduct_OwnerMismatch",
			[][]byte{[]byte("transferProduct"), []byte("P200"), []byte("wrong_owner"), []byte("distributor_b")},
			int(shim.ERROR),
			"Owner mismatch",
		},
		{
			"TransferProduct_NotFound",
			[][]byte{[]byte("transferProduct"), []byte("NONEXISTENT"), []byte("a"), []byte("b")},
			int(shim.ERROR),
			"not found",
		},
		{
			"TransferProduct_MissingArgs",
			[][]byte{[]byte("transferProduct"), []byte("P200")},
			int(shim.ERROR),
			"Invalid number of arguments",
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

// TestUpdateStatus tests status update
func TestUpdateStatus(t *testing.T) {
	chaincode := &SupplyChainChaincode{}
	stub := shimtest.NewMockStub("supply_chain", chaincode)

	stub.MockInvoke("tx1", [][]byte{[]byte("createProduct"), []byte("P300"), []byte("Mango"), []byte("India"), []byte("farmer_z"), []byte("BATCH-MANGO-001")})

	testCases := []struct {
		name           string
		args           [][]byte
		expectStatus   int
		expectContains string
	}{
		{
			"UpdateStatus_ToInTransit",
			[][]byte{[]byte("updateStatus"), []byte("P300"), []byte("in_transit")},
			int(shim.OK),
			"in_transit",
		},
		{
			"UpdateStatus_ToDelivered",
			[][]byte{[]byte("updateStatus"), []byte("P300"), []byte("delivered")},
			int(shim.OK),
			"delivered",
		},
		{
			"UpdateStatus_InvalidStatus",
			[][]byte{[]byte("updateStatus"), []byte("P300"), []byte("invalid_status")},
			int(shim.ERROR),
			"Invalid status",
		},
		{
			"UpdateStatus_NotFound",
			[][]byte{[]byte("updateStatus"), []byte("NONEXISTENT"), []byte("delivered")},
			int(shim.ERROR),
			"not found",
		},
		{
			"UpdateStatus_MissingArgs",
			[][]byte{[]byte("updateStatus"), []byte("P300")},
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

// TestInvokeUnknownFunction tests unknown function handling
func TestInvokeUnknownFunction(t *testing.T) {
	chaincode := &SupplyChainChaincode{}
	stub := shimtest.NewMockStub("supply_chain", chaincode)

	response := stub.MockInvoke("tx1", [][]byte{[]byte("nonExistentFunc")})
	assert.Equal(t, int(shim.ERROR), int(response.Status))
	assert.Contains(t, string(response.Payload), "Unknown function")
}

// TestTransferAfterDelivery tests that delivered products cannot be transferred
func TestTransferAfterDelivery(t *testing.T) {
	chaincode := &SupplyChainChaincode{}
	stub := shimtest.NewMockStub("supply_chain", chaincode)

	// Create product
	stub.MockInvoke("tx1", [][]byte{[]byte("createProduct"), []byte("P400"), []byte("Wine"), []byte("France"), []byte("vineyard"), []byte("BATCH-WINE-001")})
	// Transfer to distributor
	stub.MockInvoke("tx2", [][]byte{[]byte("transferProduct"), []byte("P400"), []byte("vineyard"), []byte("distributor")})
	// Update to delivered
	stub.MockInvoke("tx3", [][]byte{[]byte("updateStatus"), []byte("P400"), []byte("delivered")})

	// Try to transfer after delivery
	response := stub.MockInvoke("tx4", [][]byte{[]byte("transferProduct"), []byte("P400"), []byte("distributor"), []byte("retailer")})
	assert.Equal(t, int(shim.ERROR), int(response.Status))
	assert.Contains(t, string(response.Payload), "already delivered")
}
