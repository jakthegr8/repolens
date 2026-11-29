<?php

namespace Shop;

use Shop\Item;
use JsonSerializable;

/** An order and its lines. */
class Order implements JsonSerializable
{
    private array $items;

    public function __construct(array $items)
    {
        $this->items = $items;
    }

    /** The order's total, in cents. */
    public function total(): int
    {
        $sum = 0;
        foreach ($this->items as $item) {
            $sum += $item->price * $item->quantity;
        }
        return $sum;
    }

    public function jsonSerialize(): mixed
    {
        return ['total' => $this->total()];
    }
}

interface Store
{
    public function get(int $id): ?Order;
}

enum Status
{
    case Open;
    case Paid;
}

trait Describes
{
    public function describe(): string
    {
        return 'order';
    }
}

function describe(Order $order): string
{
    return 'order';
}
