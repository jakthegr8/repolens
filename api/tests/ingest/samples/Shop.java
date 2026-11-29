package shop;

import java.util.List;
import java.util.Map;

/** An order and its lines. */
public class Order {
    private final List<Item> items;

    public Order(List<Item> items) {
        this.items = items;
    }

    /** The order's total, in cents. */
    public int total() {
        int sum = 0;
        for (Item item : items) {
            sum += item.price() * item.quantity();
        }
        return sum;
    }

    @Override
    public String toString() {
        return "Order(" + items.size() + ")";
    }
}

interface Store {
    Order get(int id);

    Map<Integer, Order> all();
}

enum Status { OPEN, PAID }

record Item(int price, int quantity) {}
