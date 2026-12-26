"use client";

import { useEffect, useState } from "react";
import Navbar from "../../components/Navbar";
import { cancelOrder, listOrders } from "../../lib/api";
import { useRequireAuth } from "../../lib/useRequireAuth";
import type { Order } from "../../lib/types";

export default function OrdersPage() {
  const { profile, loading: authLoading, error: authError } = useRequireAuth();
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOrders = () => {
    listOrders()
      .then(setOrders)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load orders"))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (!profile) return;
    loadOrders();
  }, [profile]);

  const handleCancel = async (orderId: string) => {
    setError(null);
    try {
      const updated = await cancelOrder(orderId);
      setOrders((prev) => prev.map((o) => (o.id === orderId ? updated : o)));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Cancellation failed");
    }
  };

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      <Navbar />
      <main className="mx-auto max-w-4xl px-4 py-8">
        <div className="mb-6 flex items-center justify-between">
          <h1 className="text-2xl font-bold">Order History & Tracking</h1>
          <button
            onClick={loadOrders}
            className="rounded-lg border border-stone-200 bg-white px-3 py-1.5 text-xs font-medium hover:bg-stone-100"
          >
            Refresh
          </button>
        </div>

        {(error || authError) && (
          <div className="mb-4 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
            {error || authError}
          </div>
        )}

        {authLoading || loading ? (
          <p className="text-sm text-stone-500">Loading orders...</p>
        ) : orders.length === 0 ? (
          <div className="rounded-2xl border border-stone-200 bg-white p-10 text-center text-sm text-stone-500">
            No orders yet. Start chatting with Genie to place your first order!
          </div>
        ) : (
          <div className="space-y-4">
            {orders.map((order) => (
              <div
                key={order.id}
                className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 pb-3">
                  <div>
                    <p className="font-mono text-xs text-stone-500">{order.id}</p>
                    <p className="text-sm font-semibold">
                      Restaurant {order.restaurant_id} • ETA ~{order.estimated_eta_minutes} mins
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
                      {order.status}
                    </span>
                    {(order.status === "PLACED" || order.status === "ACCEPTED") && (
                      <button
                        onClick={() => handleCancel(order.id)}
                        className="rounded-lg border border-red-200 px-2.5 py-1 text-xs font-medium text-red-600 hover:bg-red-50"
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                </div>
                <ul className="mt-3 space-y-1 text-sm text-stone-700">
                  {order.items.map((it) => (
                    <li key={it.id} className="flex justify-between">
                      <span>
                        {it.quantity}x {it.dish_name}
                      </span>
                      <span>₹{it.line_total.toFixed(2)}</span>
                    </li>
                  ))}
                </ul>
                <div className="mt-3 flex justify-between border-t border-stone-100 pt-2 text-sm font-semibold">
                  <span>Total Paid</span>
                  <span>₹{order.total.toFixed(2)}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
