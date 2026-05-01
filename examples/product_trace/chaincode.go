package main

import (
	"encoding/json"
	"fmt"
	"time"

	"github.com/hyperledger/fabric-chaincode-go/shim"
	"github.com/hyperledger/fabric-protos-go/peer"
)

// ProductTraceChaincode implements chaincode for product traceability
type ProductTraceChaincode struct{}

// TraceItem represents a traceable item in the supply chain
type TraceItem struct {
	ID          string        `json:"id"`
	Name        string        `json:"name"`
	Category    string        `json:"category"`
	BatchNumber string        `json:"batch_number"`
	Origin      string        `json:"origin"`
	Producer    string        `json:"producer"`
	Stage       string        `json:"stage"` // production, processing, distribution, retail
	Events      []TraceEvent  `json:"events"`
	CreatedAt   time.Time     `json:"created_at"`
	UpdatedAt   time.Time     `json:"updated_at"`
}

// TraceEvent represents a single event in the trace chain
type TraceEvent struct {
	Stage     string    `json:"stage"`
	Operator  string    `json:"operator"`
	Location  string    `json:"location"`
	Timestamp time.Time `json:"timestamp"`
	Details   string    `json:"details"`
}

// Init initializes the chaincode
func (s *ProductTraceChaincode) Init(stub shim.ChaincodeStubInterface) peer.Response {
	return shim.Success(nil)
}

// Invoke routes to the appropriate function
func (s *ProductTraceChaincode) Invoke(stub shim.ChaincodeStubInterface) peer.Response {
	fn, args := stub.GetFunctionAndParameters()

	switch fn {
	case "registerItem":
		return s.registerItem(stub, args)
	case "recordEvent":
		return s.recordEvent(stub, args)
	case "queryItem":
		return s.queryItem(stub, args)
	case "queryByBatch":
		return s.queryByBatch(stub, args)
	case "verifyAuthenticity":
		return s.verifyAuthenticity(stub, args)
	default:
		return shim.Error(fmt.Sprintf("Unknown function: %s", fn))
	}
}

// registerItem registers a new traceable item
func (s *ProductTraceChaincode) registerItem(stub shim.ChaincodeStubInterface, args []string) peer.Response {
	if len(args) != 6 {
		return shim.Error("Invalid number of arguments. Expected 6: id, name, category, batchNumber, origin, producer")
	}

	id, name, category, batchNumber, origin, producer := args[0], args[1], args[2], args[3], args[4], args[5]

	if id == "" || name == "" || producer == "" {
		return shim.Error("ID, name, and producer cannot be empty")
	}

	// Check uniqueness
	existing, _ := stub.GetState(id)
	if existing != nil {
		return shim.Error(fmt.Sprintf("Item %s already registered", id))
	}

	now := time.Now()
	item := TraceItem{
		ID:          id,
		Name:        name,
		Category:    category,
		BatchNumber: batchNumber,
		Origin:      origin,
		Producer:    producer,
		Stage:       "production",
		CreatedAt:   now,
		UpdatedAt:   now,
	}

	data, err := json.Marshal(item)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to marshal item: %s", err.Error()))
	}

	if err := stub.PutState(id, data); err != nil {
		return shim.Error(fmt.Sprintf("Failed to store item: %s", err.Error()))
	}

	return shim.Success(data)
}

// recordEvent records a new trace event for an item
func (s *ProductTraceChaincode) recordEvent(stub shim.ChaincodeStubInterface, args []string) peer.Response {
	if len(args) != 5 {
		return shim.Error("Invalid number of arguments. Expected 5: itemId, stage, operator, location, details")
	}

	itemID, stage, operator, location, details := args[0], args[1], args[2], args[3], args[4]

	if itemID == "" || stage == "" || operator == "" {
		return shim.Error("Item ID, stage, and operator cannot be empty")
	}

	data, err := stub.GetState(itemID)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to query item: %s", err.Error()))
	}
	if data == nil {
		return shim.Error(fmt.Sprintf("Item %s not found", itemID))
	}

	var item TraceItem
	if err := json.Unmarshal(data, &item); err != nil {
		return shim.Error(fmt.Sprintf("Failed to unmarshal item: %s", err.Error()))
	}

	// Validate stage progression
	validStages := []string{"production", "processing", "distribution", "retail"}
	stageOrder := map[string]int{
		"production":   0,
		"processing":   1,
		"distribution": 2,
		"retail":       3,
	}

	currentOrder, ok := stageOrder[item.Stage]
	if !ok {
		return shim.Error(fmt.Sprintf("Unknown current stage: %s", item.Stage))
	}
	newOrder, ok := stageOrder[stage]
	if !ok {
		return shim.Error(fmt.Sprintf("Invalid stage: %s", stage))
	}

	if newOrder <= currentOrder {
		return shim.Error(fmt.Sprintf("Cannot regress stage from %s to %s", item.Stage, stage))
	}

	event := TraceEvent{
		Stage:     stage,
		Operator:  operator,
		Location:  location,
		Timestamp: time.Now(),
		Details:   details,
	}

	item.Events = append(item.Events, event)
	item.Stage = stage
	item.UpdatedAt = time.Now()

	updatedData, err := json.Marshal(item)
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to marshal item: %s", err.Error()))
	}

	if err := stub.PutState(itemID, updatedData); err != nil {
		return shim.Error(fmt.Sprintf("Failed to update item: %s", err.Error()))
	}

	return shim.Success(updatedData)
}

// queryItem retrieves a trace item by ID
func (s *ProductTraceChaincode) queryItem(stub shim.ChaincodeStubInterface, args []string) peer.Response {
	if len(args) != 1 {
		return shim.Error("Invalid number of arguments. Expected 1: itemId")
	}

	data, err := stub.GetState(args[0])
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to query: %s", err.Error()))
	}
	if data == nil {
		return shim.Error(fmt.Sprintf("Item %s not found", args[0]))
	}

	return shim.Success(data)
}

// queryByBatch retrieves all items with the same batch number
func (s *ProductTraceChaincode) queryByBatch(stub shim.ChaincodeStubInterface, args []string) peer.Response {
	if len(args) != 1 {
		return shim.Error("Invalid number of arguments. Expected 1: batchNumber")
	}

	batchNumber := args[0]
	if batchNumber == "" {
		return shim.Error("Batch number cannot be empty")
	}

	// For mockstub testing, we store batch index as composite key
	iterator, err := stub.GetStateByPartialCompositeKey("batchIndex", []string{batchNumber})
	if err != nil {
		return shim.Error(fmt.Sprintf("No items found for batch %s", batchNumber))
	}
	defer iterator.Close()

	var items []TraceItem
	for iterator.HasNext() {
		kv, _ := iterator.Next()
		var item TraceItem
		if err := json.Unmarshal(kv.Value, &item); err == nil {
			items = append(items, item)
		}
	}

	data, _ := json.Marshal(items)
	return shim.Success(data)
}

// verifyAuthenticity verifies if a product is authentic based on its trace chain
func (s *ProductTraceChaincode) verifyAuthenticity(stub shim.ChaincodeStubInterface, args []string) peer.Response {
	if len(args) != 1 {
		return shim.Error("Invalid number of arguments. Expected 1: itemId")
	}

	data, err := stub.GetState(args[0])
	if err != nil {
		return shim.Error(fmt.Sprintf("Failed to query: %s", err.Error()))
	}
	if data == nil {
		return shim.Error(fmt.Sprintf("Item %s not found", args[0]))
	}

	var item TraceItem
	if err := json.Unmarshal(data, &item); err != nil {
		return shim.Error(fmt.Sprintf("Failed to unmarshal: %s", err.Error()))
	}

	// Authenticity check: must have at least 2 events and reach distribution or retail
	result := map[string]interface{}{
		"id":           item.ID,
		"authentic":    len(item.Events) >= 2 && (item.Stage == "distribution" || item.Stage == "retail"),
		"stage":        item.Stage,
		"event_count":  len(item.Events),
		"producer":     item.Producer,
		"origin":       item.Origin,
	}

	resultData, _ := json.Marshal(result)
	return shim.Success(resultData)
}

func main() {
	err := shim.Start(new(ProductTraceChaincode))
	if err != nil {
		fmt.Printf("Error starting chaincode: %s", err.Error())
	}
}
