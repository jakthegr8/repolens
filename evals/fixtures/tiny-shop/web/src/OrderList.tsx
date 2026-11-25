import { useEffect, useState } from "react";

import type { ApiClient, OrderSummary } from "./api";

const formatCents = (cents: number) => `$${(cents / 100).toFixed(2)}`;

export function OrderList({ client }: { client: ApiClient }) {
  const [orders, setOrders] = useState<OrderSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    client.listOrders().then(setOrders, (err: Error) => setError(err.message));
  }, [client]);

  if (error) {
    return <p role="alert">Could not load orders: {error}</p>;
  }
  return (
    <ul>
      {orders.map((order) => (
        <li key={order.id}>
          Order #{order.id}: {order.items} items, {formatCents(order.total_cents)}
        </li>
      ))}
    </ul>
  );
}
