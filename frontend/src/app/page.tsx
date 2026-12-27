"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { getToken, login, setToken, signUp, upgradeAccount } from "../lib/api";
import type { DietType } from "../lib/types";

type AuthMode = "signin" | "signup" | "upgrade";

export default function LandingPage() {
  const router = useRouter();
  const [mode, setMode] = useState<AuthMode>("signin");
  const [hasExistingToken] = useState(() => Boolean(getToken()));

  // Shared fields
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // Sign-up profile fields
  const [city, setCity] = useState("Bengaluru");
  const [diet, setDiet] = useState<DietType>("veg");
  const [allergens, setAllergens] = useState("");
  const [budget, setBudget] = useState("600");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSignIn = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    setLoading(true);
    setError(null);
    try {
      const res = await login({ email: email.trim(), password });
      setToken(res.token);
      router.push("/chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed");
    } finally {
      setLoading(false);
    }
  };

  const handleSignUp = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    if (password.length < 8) {
      setError("Password must be at least 8 characters");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const parsedAllergens = allergens
        .split(",")
        .map((a) => a.trim().toLowerCase())
        .filter(Boolean);
      const res = await signUp({
        name: name.trim(),
        email: email.trim(),
        password,
        city,
        diet,
        allergens: parsedAllergens,
        budget: Number(budget) || 500,
      });
      setToken(res.token);
      router.push("/chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign up failed");
    } finally {
      setLoading(false);
    }
  };

  const handleUpgrade = async (e: React.FormEvent) => {
    e.preventDefault();
    if (loading) return;
    if (password.length < 8) {
      setError("Password must be at least 8 characters");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await upgradeAccount({
        name: name.trim(),
        email: email.trim(),
        password,
      });
      setToken(res.token);
      router.push("/chat");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Account upgrade failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="min-h-screen bg-stone-50 px-4 py-12 text-stone-900">
      <div className="mx-auto max-w-md">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-orange-600 text-lg font-bold text-white shadow-sm">
            TG
          </div>
          <h1 className="text-3xl font-bold tracking-tight">Twiggy Genie</h1>
          <p className="mt-2 text-sm text-stone-600">
            Your AI-powered Indian food delivery assistant over MCP.
          </p>
        </div>

        {hasExistingToken && mode !== "upgrade" && (
          <div className="mb-5 flex items-center justify-between rounded-2xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs text-emerald-900">
            <span>You have an active anonymous session.</span>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  setMode("upgrade");
                }}
                className="font-semibold text-emerald-800 underline"
              >
                Save this session
              </button>
              <button
                type="button"
                onClick={() => router.push("/chat")}
                className="font-semibold text-orange-700 underline"
              >
                Resume
              </button>
            </div>
          </div>
        )}

        <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm">
          <div className="mb-5 grid grid-cols-2 gap-1 rounded-xl bg-stone-100 p-1 text-sm font-medium">
            <button
              type="button"
              onClick={() => {
                setError(null);
                setMode("signin");
              }}
              className={`rounded-lg py-2 transition-colors ${
                mode === "signin"
                  ? "bg-white text-stone-900 shadow-sm"
                  : "text-stone-600 hover:text-stone-900"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => {
                setError(null);
                setMode("signup");
              }}
              className={`rounded-lg py-2 transition-colors ${
                mode === "signup"
                  ? "bg-white text-stone-900 shadow-sm"
                  : "text-stone-600 hover:text-stone-900"
              }`}
            >
              Sign Up
            </button>
          </div>

          {error && (
            <div className="mb-4 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              {error}
            </div>
          )}

          {mode === "signin" && (
            <form onSubmit={handleSignIn} className="space-y-4">
              <div>
                <label htmlFor="signin-email" className="mb-1 block text-xs font-medium text-stone-600">
                  Email
                </label>
                <input
                  id="signin-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="signin-password" className="mb-1 block text-xs font-medium text-stone-600">
                  Password
                </label>
                <input
                  id="signin-password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-xl bg-orange-600 py-2.5 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
              >
                {loading ? "Signing in..." : "Sign In"}
              </button>
            </form>
          )}

          {mode === "signup" && (
            <form onSubmit={handleSignUp} className="space-y-3.5">
              <div>
                <label htmlFor="signup-name" className="mb-1 block text-xs font-medium text-stone-600">
                  Name
                </label>
                <input
                  id="signup-name"
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Aarav Mehta"
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="signup-email" className="mb-1 block text-xs font-medium text-stone-600">
                  Email
                </label>
                <input
                  id="signup-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="aarav@example.com"
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="signup-password" className="mb-1 block text-xs font-medium text-stone-600">
                  Password (min 8 chars)
                </label>
                <input
                  id="signup-password"
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="signup-city" className="mb-1 block text-xs font-medium text-stone-600">
                    City
                  </label>
                  <select
                    id="signup-city"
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
                  <label htmlFor="signup-diet" className="mb-1 block text-xs font-medium text-stone-600">
                    Diet
                  </label>
                  <select
                    id="signup-diet"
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
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor="signup-allergens" className="mb-1 block text-xs font-medium text-stone-600">
                    Allergens
                  </label>
                  <input
                    id="signup-allergens"
                    type="text"
                    value={allergens}
                    onChange={(e) => setAllergens(e.target.value)}
                    placeholder="peanut, gluten"
                    className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="signup-budget" className="mb-1 block text-xs font-medium text-stone-600">
                    Budget (₹)
                  </label>
                  <input
                    id="signup-budget"
                    type="number"
                    min={50}
                    required
                    value={budget}
                    onChange={(e) => setBudget(e.target.value)}
                    className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-xl bg-orange-600 py-2.5 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
              >
                {loading ? "Creating account..." : "Create Account"}
              </button>
            </form>
          )}

          {mode === "upgrade" && (
            <form onSubmit={handleUpgrade} className="space-y-4">
              <p className="text-xs text-stone-600">
                Save your current cart, profile, and order history to a permanent account.
              </p>
              <div>
                <label htmlFor="upgrade-name" className="mb-1 block text-xs font-medium text-stone-600">
                  Name
                </label>
                <input
                  id="upgrade-name"
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Aarav Mehta"
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="upgrade-email" className="mb-1 block text-xs font-medium text-stone-600">
                  Email
                </label>
                <input
                  id="upgrade-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="aarav@example.com"
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="upgrade-password" className="mb-1 block text-xs font-medium text-stone-600">
                  Password (min 8 chars)
                </label>
                <input
                  id="upgrade-password"
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-xl bg-emerald-600 py-2.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
              >
                {loading ? "Saving..." : "Save Session & Continue"}
              </button>
            </form>
          )}
        </div>
      </div>
    </main>
  );
}
