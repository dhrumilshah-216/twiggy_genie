"use client";

import { useState } from "react";
import Navbar from "../../components/Navbar";
import { updateProfile } from "../../lib/api";
import { useRequireAuth } from "../../lib/useRequireAuth";
import type { DietType } from "../../lib/types";

export default function ProfilePage() {
  const { profile, setProfile, loading, error: authError } = useRequireAuth();
  const [city, setCity] = useState<string | null>(null);
  const [diet, setDiet] = useState<DietType | null>(null);
  const [allergens, setAllergens] = useState<string | null>(null);
  const [budget, setBudget] = useState<string | null>(null);
  const [address, setAddress] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const effectiveCity = city ?? profile?.city ?? "Bengaluru";
  const effectiveDiet = diet ?? profile?.diet ?? "veg";
  const effectiveAllergens = allergens ?? (profile ? profile.allergens.join(", ") : "");
  const effectiveBudget = budget ?? (profile ? String(profile.budget) : "500");
  const effectiveAddress = address ?? profile?.address ?? "";

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMessage(null);
    setError(null);
    try {
      const updated = await updateProfile({
        city: effectiveCity,
        diet: effectiveDiet,
        allergens: effectiveAllergens
          .split(",")
          .map((a) => a.trim().toLowerCase())
          .filter(Boolean),
        budget: Number(effectiveBudget) || 500,
        address: effectiveAddress.trim() || null,
      });
      setProfile(updated);
      setMessage(`Profile updated for ${updated.city} (${updated.diet}).`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to update profile");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      <Navbar />
      <main className="mx-auto max-w-2xl px-4 py-8">
        <h1 className="mb-6 text-2xl font-bold">Profile & Preferences</h1>
        {loading ? (
          <p className="text-sm text-stone-500">Loading profile...</p>
        ) : (
          <form
            onSubmit={handleSave}
            className="space-y-4 rounded-2xl border border-stone-200 bg-white p-6 shadow-sm"
          >
            {message && (
              <div className="rounded-lg bg-emerald-50 p-3 text-xs text-emerald-800">
                {message}
              </div>
            )}
            {(error || authError) && (
              <div className="rounded-lg bg-red-50 p-3 text-xs text-red-700">
                {error || authError}
              </div>
            )}
            <div>
              <label htmlFor="address" className="mb-1 block text-xs font-medium text-stone-600">
                Delivery Address
              </label>
              <input
                id="address"
                type="text"
                value={effectiveAddress}
                onChange={(e) => setAddress(e.target.value)}
                placeholder="Flat, Street, Landmark"
                className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
              />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="city" className="mb-1 block text-xs font-medium text-stone-600">
                  City
                </label>
                <input
                  id="city"
                  type="text"
                  value={effectiveCity}
                  onChange={(e) => setCity(e.target.value)}
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="diet" className="mb-1 block text-xs font-medium text-stone-600">
                  Diet
                </label>
                <select
                  id="diet"
                  value={effectiveDiet}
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
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="allergens" className="mb-1 block text-xs font-medium text-stone-600">
                  Allergens
                </label>
                <input
                  id="allergens"
                  type="text"
                  value={effectiveAllergens}
                  onChange={(e) => setAllergens(e.target.value)}
                  placeholder="peanut, gluten"
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="budget" className="mb-1 block text-xs font-medium text-stone-600">
                  Budget (₹)
                </label>
                <input
                  id="budget"
                  type="number"
                  min={50}
                  value={effectiveBudget}
                  onChange={(e) => setBudget(e.target.value)}
                  className="w-full rounded-xl border border-stone-200 px-3 py-2 text-sm"
                />
              </div>
            </div>
            <button
              type="submit"
              disabled={saving}
              className="rounded-xl bg-orange-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-orange-700 disabled:opacity-50"
            >
              {saving ? "Saving..." : "Save Changes"}
            </button>
          </form>
        )}
      </main>
    </div>
  );
}
