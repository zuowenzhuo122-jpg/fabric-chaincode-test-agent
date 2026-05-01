package main

import (
	"encoding/json"
	"fmt"
	"time"

	"github.com/hyperledger/fabric-chaincode-go/shim"
	"github.com/hyperledger/fabric-protos-go/peer"
)

// SupplyChainChaincode implements the chaincode interface for supply chain traceability
type SupplyChainChaincode struct{}

// Product represents a product in the supply chain
type Product struct {
	ID          string    `json:"id"`
	Name        string    `json:"name"`
	Origin      string    `json:"origin"`
	Owner       string    `json:"owner"`
	Status      string    `json:"status"`      // created, in_transit, delivered
	CreatedAt   time.Time `json:"created_at"`
	UpdatedAt   time.Time `json:"updated_at"`
	BatchNumber string    `json:"batch_number"`
}

// TransferRecord represents a product transfer event
type TransferRecord struct {
	ProductID string    `json:"product_id"`
	From      string    `json:"from"`
	To        string    `json:"to"`
	Timestamp time.Time `json:"timestamp"`
	Location  string    `json:"location"`
}

// Init initializes the chaincode
func (s *SupplyChainChaincode) Init(stub shim.ChaincodeStubInterface) peer.Response {
	return shim.Success(nil)
}

// Invoke routes function calls
func (s *SupplyChainChaincode) Invoke(stub shim.ChaincodeStubInterface) peer.Response {
	fn, args := stub.GetFunctionAndParameters()

	switch fn {
	case "createProduct":
		return s.createProduct(stub, args)
	case "queryProduct":
		return s.queryProduct(stub, args)
	case "transferProduct":
		return s.transferProduct(stub, args)
	case "updateStatus":
		return s.updateStatus(stub, args)
	case "getHistory":
		return s.getHistory(stub, args)
	default:
		return shim.Error(fmt.Sprintf("Unknown function: %s", fn))
	}
}

// createProduct registers a new product on the ledger
func (s *SupplyChainChaincode) createProduct(stub shim.ChaincodeStubInterface, args []string) peer.Response {
	if len(args) != 5 {
		return shim.Error("Invalid number of arguments. Expected 5: id, name, origin, owner, batchNumber")
	}

	id, name, origin, owner, batchNumber := args[0], args[1], args[2], args[3], args[4]

	if id == "" {
		return shim.Error("Product ID cannot be empty")
	}
	if name == "" {
		return shim.Error("Product name cannot be empty")
	}
	if owner == "" {
		return shim.Error("Product owner cannot be empty")
	}

	// Check if product already exists
	existing, err := stub.GetState(id)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to check product existence: %s", err.Error()))
	}
	if existing != nil {
		return shim.Error(fmt.Sprintf("Product %s already exists", id))
	}

	now := time.Now()
	product := Product{
		ID:          id,
		Name:        name,
		Origin:      origin,
		Owner:       owner,
		Status:      "created",
		CreatedAt:   now,
		UpdatedAt:   now,
		BatchNumber: batchNumber,
	}

	data, err := json.Marshal(product)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to marshal product: %s", err.Error()))
	}

	err = stub.PutState(id, data)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to store product: %s", err.Error()))
	}

	return shim.Success(data)
}

// queryProduct retrieves product information by ID
func (s *SupplyChainChaincode) queryProduct(stub shim.ChaincodeStubInterface, args []string) peer.Response {
	if len(args) != 1 {
		return shim.Error("Invalid number of arguments. Expected 1: id")
	}

	id := args[0]
	if id == "" {
		return shim.Error("Product ID cannot be empty")
	}

	data, err := stub.GetState(id)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to query product: %s", err.Error()))
	}
	if data == nil {
		return shim.Error(fmt.Sprintf("Product %s not found", id))
	}

	return shim.Success(data)
}

// transferProduct transfers ownership of a product
func (s *SupplyChainChaincode) transferProduct(stub shim.ChaincodeStubInterface, args []string) peer.Response {
	if len(args) != 3 {
		return shim.Error("Invalid number of arguments. Expected 3: productId, from, to")
	}

	productID, from, to := args[0], args[1], args[2]

	if productID == "" || from == "" || to == "" {
		return shim.Error("Product ID, from and to fields cannot be empty")
	}

	// Get existing product
	data, err := stub.GetState(productID)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to query product: %s", err.Error()))
	}
	if data == nil {
		return shim.Error(fmt.Sprintf("Product %s not found", productID))
	}

	var product Product
	if err := json.Unmarshal(data, &product); err != nil {
		return shim.Error(fmt.Sprintf("Failed to unmarshal product: %s", err.Error()))
	}

	if product.Owner != from {
		return shim.Error(fmt.Sprintf("Owner mismatch. Expected %s, got %s", from, product.Owner))
	}
	if product.Status == "delivered" {
		return shim.Error("Product already delivered, cannot transfer")
	}

	product.Owner = to
	product.Status = "in_transit"
	product.UpdatedAt = time.Now()

	updatedData, err := json.Marshal(product)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to marshal updated product: %s", err.Error()))
	}

	err = stub.PutState(productID, updatedData)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to update product: %s", err.Error()))
	}

	// Record transfer event
	record := TransferRecord{
		ProductID: productID,
		From:      from,
		To:        to,
		Timestamp: time.Now(),
		Location:  "",
	}
	recordData, _ := json.Marshal(record)
	recordKey := fmt.Sprintf("transfer_%s_%d", productID, time.Now().UnixNano())
	stub.PutState(recordKey, recordData)

	return shim.Success(updatedData)
}

// updateStatus updates the status of a product
func (s *SupplyChainChaincode) updateStatus(stub shim.ChaincodeStubInterface, args []string) peer.Response {
	if len(args) != 2 {
		return shim.Error("Invalid number of arguments. Expected 2: productId, newStatus")
	}

	productID, newStatus := args[0], args[1]

	if productID == "" || newStatus == "" {
		return shim.Error("Product ID and status cannot be empty")
	}

	validStatuses := map[string]bool{
		"created":    true,
		"in_transit": true,
		"delivered":  true,
	}
	if !validStatuses[newStatus] {
		return shim.Error(fmt.Sprintf("Invalid status: %s. Must be one of: created, in_transit, delivered", newStatus))
	}

	data, err := stub.GetState(productID)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to query product: %s", err.Error()))
	}
	if data == nil {
		return shim.Error(fmt.Sprintf("Product %s not found", productID))
	}

	var product Product
	if err := json.Unmarshal(data, &product); err != nil {
		return shim.Error(fmt.Sprintf("Failed to unmarshal product: %s", err.Error()))
	}

	product.Status = newStatus
	product.UpdatedAt = time.Now()

	updatedData, err := json.Marshal(product)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to marshal product: %s", err.Error()))
	}

	err = stub.PutState(productID, updatedData)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to update product: %s", err.Error()))
	}

	return shim.Success(updatedData)
}

// getHistory retrieves transfer history for a product
func (s *SupplyChainChaincode) getHistory(stub shim.ChaincodeStubInterface, args []string) peer.Response {
	if len(args) != 1 {
		return shim.Error("Invalid number of arguments. Expected 1: productId")
	}

	productID := args[0]
	if productID == "" {
		return shim.Error("Product ID cannot be empty")
	}

	// Query transfer records with prefix
	keyPrefix := fmt.Sprintf("transfer_%s_", productID)
	iterator, err := stub.GetStateByPartialCompositeKey("transferRecord", []string{productID})
	if err != nil {
		// Fallback: try direct key prefix
		return shim.Error(fmt.Sprintf("No transfer history found for product %s", productID))
	}
	defer iterator.Close()

	var records []TransferRecord
	for iterator.HasNext() {
		kv, _ := iterator.Next()
		var record TransferRecord
		if err := json.Unmarshal(kv.Value, &record); err == nil {
			records = append(records, record)
		}
	}

	data, err := json.Marshal(records)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to marshal history: %s", err.Error()))
	}

	return shim.Success(data)
}

func main() {
	err := shim.Start(new(SupplyChainChaincode))
	if err != nil {
		fmt.Printf("Error starting chaincode: %s", err.Error())
	}
}
