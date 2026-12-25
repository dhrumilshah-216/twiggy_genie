"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { createEvalToken, setToken } from "../lib/api";
import type { DietType } from "../lib/types";

export default function LandingPage() {
  const router = useRouter();
  const [city, setCity] = useState("Bengaluru");
  const [diet, setDiet] = useState<DietType>("veg");
  const [allergens, setAllergens] = useState("");
  const [budget, setBudget] = useState("600");
  const [existingToken, setExistingToken] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleStart = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const parsedAllergens = allergens
        .split(",")
        .map((a) => a.trim().toLowerCase())
        .filter(Boolean);
      const res = await createEvalToken({
        city,
        diet,
        allergens: parsedAllergens,
        budget: Number(budget) || 500,
      });
      setToken(res.token);
      router.push("/chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start session");
    } finally {
      setLoading(false);
    }
  };

  const handleTokenSignIn = (e: React.FormEvent) => {
    e.preventDefault();
    if (!existingToken.trim()) return;
    setToken(existingToken.trim());
    router.push("/chat");
  };

  return (
    <main className="min-h-screen bg-stone-50 px-4 py-12 text-stone-900">
      <div className="mx-auto max-w-4xl">
        <div className="mb-10 text-center">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-orange-600 text-lg font-bold text-white shadow-sm">
            TG
          </div>
          <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">
            Twiggy Genie
          </h1>
          <p className="mt-2 text-stone-600">
            Your AI-powered Indian food delivery assistant over MCP.
          </p>
        </div>

        <div className="grid gap-6 md:grid-cols-2">
          <form
            onSubmit={handleStart}
            className="space-y-4 rounded-2xl border border-stone-200 bg-white p-6 shadow-sm"
          >
            <h2 className="text-lg font-semibold">Create Session</h2>
            {error && (
              <div className="rounded-lg bg-red-50 p-3 text-xs text-red-700">
                {error}
              </div>
            )}
            <div>
              <label htmlFor="city" className="mb-1 block text-xs font-medium text-stone-600">
                City
              </label>
              <select
                id="city"
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
              >
                {["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"].map(
                  (c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  )
                )}
              </select>
            </div>
            <div>
              <label htmlFor="diet" className="mb-1 block text-xs font-medium text-stone-600">
                Dietary Preference
              </label>
              <select
                id="diet"
                value={diet}
                onChange={(e) => setDiet(e.target.value as DietType)}
                className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
              >
                <option value="veg">Veg</option>
                <option value="jain">Jain</option>
                <option value="eggetarian">Eggetarian</option>
                <option value="nonveg">Non-Veg</option>
              </select>
            </div>
            <div>
              <label htmlFor="allergens" className="mb-1 block text-xs font-medium text-stone-600">
                Allergens (comma-separated)
              </label>
              <input
                id="allergens"
                type="text"
                value={allergens}
                onChange={(e) => setAllergens(e.target.value)}
                placeholder="e.g. peanut, gluten, dairy"
                className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label htmlFor="budget" className="mb-1 block text-xs font-medium text-stone-600">
                Budget (₹)
              </label>
              <input
                type="number"
                min={50}
                id="budget"
                value={budget}
                onChange={(e) => setBudget(e.target.value)}
                className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-xl bg-orange-600 py-2.5 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
            >
              {loading ? "Starting..." : "Start Ordering"}
            </button>
          </form>

          <form
            onSubmit={handleTokenSignIn}
            className="flex flex-col justify-between rounded-2xl border border-stone-200 bg-white p-6 shadow-sm"
          >
            <div className="space-y-4">
              <h2 className="text-lg font-semibold">Sign In with Token</h2>
              <p className="text-sm text-stone-600">
                Already have an evaluation or session bearer token? Paste it below
                to resume your cart and orders.
              </p>
              <input
                type="password"
                value={existingToken}
                onChange={(e) => setExistingToken(e.target.value)}
                placeholder="Paste bearer token..."
                className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              className="mt-6 w-full rounded-xl border border-stone-300 bg-stone-900 py-2.5 text-sm font-semibold text-white hover:bg-stone-800"
            >
              Continue with Token
            </button>
          </form>
        </div>
      </div>
    </main>
  );
}
