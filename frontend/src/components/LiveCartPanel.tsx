"use client";

import { useState } from "react";
import {
  clearCart,
  placeOrder,
  previewOrder,
  removeCartItem,
  updateCartItem,
} from "../lib/api";
import type { Cart, Order, OrderPreview, UserProfile } from "../lib/types";

interface LiveCartPanelProps {
  cart: Cart | null;
  profile: UserProfile | null;
  onCartChange: (cart: Cart) => void;
  onOrderPlaced: (order: Order) => void;
}

export default function LiveCartPanel({
  cart,
  profile,
  onCartChange,
  onOrderPlaced,
}: LiveCartPanelProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [preview, setPreview] = useState<OrderPreview | null>(null);
  const [highValueApproved, setHighValueApproved] = useState(false);

  const handleQty = async (dishId: string, nextQty: number) => {
    setLoading(true);
    setError(null);
    setPreview(null);
    try {
      const updated =
        nextQty <= 0
          ? await removeCartItem(dishId)
          : await updateCartItem(dishId, nextQty);
      onCartChange(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update cart");
    } finally {
      setLoading(false);
    }
  };

  const handleClear = async () => {
    setLoading(true);
    setError(null);
    setPreview(null);
    try {
      onCartChange(await clearCart());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to clear cart");
    } finally {
      setLoading(false);
    }
  };

  const handlePreview = async () => {
    setLoading(true);
    setError(null);
    setHighValueApproved(false);
    try {
      setPreview(await previewOrder());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Preview failed");
    } finally {
      setLoading(false);
    }
  };

  const handlePlaceOrder = async () => {
    if (!preview) return;
    setLoading(true);
    setError(null);
    try {
      const order = await placeOrder(preview.confirmation_id, highValueApproved);
      setPreview(null);
      onCartChange(await clearCart().catch(() => ({ id: "", restaurant_id: null, subtotal: 0, delivery_fee: 0, total: 0, items: [] })));
      onOrderPlaced(order);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Order placement failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <aside className="flex flex-col rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-base font-semibold text-stone-900">Your Cart</h2>
        {cart && cart.items.length > 0 && (
          <button
            onClick={handleClear}
            disabled={loading}
            className="text-xs font-medium text-stone-500 hover:text-red-600"
          >
            Clear
          </button>
        )}
      </div>

      {profile && (
        <div className="mb-3 flex flex-wrap gap-1.5 text-xs">
          <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 font-medium text-emerald-700">
            Diet: {profile.diet}
          </span>
          {profile.allergens.length > 0 && (
            <span className="rounded-full bg-amber-50 px-2.5 py-0.5 font-medium text-amber-800">
              No: {profile.allergens.join(", ")}
            </span>
          )}
        </div>
      )}

      {error && (
        <div className="mb-3 rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-700">
          {error}
        </div>
      )}

      {!cart || cart.items.length === 0 ? (
        <div className="py-10 text-center text-sm text-stone-500">
          Your cart is empty. Ask Genie to search restaurants and add dishes.
        </div>
      ) : (
        <>
          <div className="mb-2 text-xs font-medium text-stone-500">
            Restaurant: {cart.restaurant_id}
          </div>
          <ul className="divide-y divide-stone-100">
            {cart.items.map((item) => (
              <li key={item.id} className="flex items-center justify-between py-2.5">
                <div className="flex items-center gap-2.5">
                  <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-orange-50 text-xs font-semibold text-orange-700">
                    {item.dish_name.slice(0, 2).toUpperCase()}
                  </div>
                  <div>
                    <p className="text-sm font-medium text-stone-900">{item.dish_name}</p>
                    <p className="text-xs text-stone-500">₹{item.unit_price}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => handleQty(item.dish_id, item.quantity - 1)}
                    disabled={loading}
                    className="h-6 w-6 rounded border border-stone-200 text-xs hover:bg-stone-100"
                  >
                    -
                  </button>
                  <span className="w-4 text-center text-xs font-medium">{item.quantity}</span>
                  <button
                    onClick={() => handleQty(item.dish_id, item.quantity + 1)}
                    disabled={loading}
                    className="h-6 w-6 rounded border border-stone-200 text-xs hover:bg-stone-100"
                  >
                    +
                  </button>
                </div>
              </li>
            ))}
          </ul>

          <div className="mt-3 space-y-1 border-t border-stone-100 pt-3 text-sm">
            <div className="flex justify-between text-stone-600">
              <span>Subtotal</span>
              <span>₹{cart.subtotal.toFixed(2)}</span>
            </div>
            <div className="flex justify-between text-stone-600">
              <span>Delivery Fee</span>
              <span>₹{cart.delivery_fee.toFixed(2)}</span>
            </div>
            <div className="flex justify-between font-semibold text-stone-900">
              <span>Total</span>
              <span>₹{cart.total.toFixed(2)}</span>
            </div>
          </div>

          {!preview ? (
            <button
              onClick={handlePreview}
              disabled={loading}
              className="mt-4 w-full rounded-xl bg-orange-600 py-2.5 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
            >
              {loading ? "Loading..." : "Preview Order"}
            </button>
          ) : (
            <div className="mt-4 space-y-2.5 rounded-xl border border-emerald-200 bg-emerald-50/70 p-3">
              <div className="text-xs text-emerald-900">
                <p className="font-semibold">Ready to Place Order</p>
                <p>ETA: ~{preview.estimated_eta_minutes} mins</p>
                <p>Total: ₹{preview.total_amount.toFixed(2)}</p>
              </div>
              {preview.requires_high_value_approval && (
                <label className="flex items-start gap-2 text-xs text-amber-900">
                  <input
                    type="checkbox"
                    checked={highValueApproved}
                    onChange={(e) => setHighValueApproved(e.target.checked)}
                    className="mt-0.5"
                  />
                  <span>I explicitly approve this order above ₹2000.</span>
                </label>
              )}
              <div className="flex gap-2">
                <button
                  onClick={handlePlaceOrder}
                  disabled={loading || (preview.requires_high_value_approval && !highValueApproved)}
                  className="flex-1 rounded-lg bg-emerald-600 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  Confirm & Place Order
                </button>
                <button
                  onClick={() => setPreview(null)}
                  disabled={loading}
                  className="rounded-lg border border-stone-300 bg-white px-3 py-2 text-xs font-medium text-stone-700"
                >
                  Cancel
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </aside>
  );
}
