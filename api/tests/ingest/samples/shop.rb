require "json"
require_relative "item"

# An order and its lines.
class Order
  attr_reader :items

  def initialize(items)
    @items = items
  end

  # The order's total, in cents.
  def total
    items.sum { |item| item.price * item.quantity }
  end

  def self.empty
    new([])
  end
end

module Store
  def self.get(id)
    nil
  end
end

def describe(order)
  "order with #{order.items.size} items"
end
