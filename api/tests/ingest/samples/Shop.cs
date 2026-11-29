using System;
using System.Collections.Generic;

namespace Shop
{
    /// <summary>An order and its lines.</summary>
    public class Order
    {
        public List<Item> Items { get; } = new();

        public Order(List<Item> items)
        {
            Items = items;
        }

        /// <summary>The order's total, in cents.</summary>
        public int Total()
        {
            var sum = 0;
            foreach (var item in Items)
            {
                sum += item.Price * item.Quantity;
            }
            return sum;
        }
    }

    public interface IStore
    {
        Order Get(int id);
    }

    public enum Status { Open, Paid }

    public record Item(int Price, int Quantity);

    [Serializable]
    public struct Money
    {
        public int Cents;
    }
}
