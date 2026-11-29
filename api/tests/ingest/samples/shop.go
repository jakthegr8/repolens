// Package shop computes order totals.
package shop

import (
	"errors"
	"fmt"
)

// Order is one customer's order.
type Order struct {
	ID    int
	Items []Item
}

// Item is a line of an order.
type Item struct {
	Price    int
	Quantity int
}

// Total sums the order's lines.
func (o *Order) Total() int {
	total := 0
	for _, item := range o.Items {
		total += item.Price * item.Quantity
	}
	return total
}

// Store keeps orders.
type Store interface {
	Get(id int) (*Order, error)
}

// ErrMissing says no order has the id.
var ErrMissing = errors.New("missing")

func describe(o *Order) string {
	return fmt.Sprintf("order %d", o.ID)
}
