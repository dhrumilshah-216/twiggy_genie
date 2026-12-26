"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, clearToken, getProfile, getToken } from "./api";
import type { UserProfile } from "./types";

export function useRequireAuth() {
  const router = useRouter();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    const token = getToken();
    if (!token) {
      router.replace("/");
      return;
    }

    getProfile()
      .then((p) => {
        if (!cancelled) {
          setProfile(p);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiError && err.status === 401) {
          clearToken();
          router.replace("/");
          return;
        }
        setError(err instanceof Error ? err.message : "Failed to verify session");
        setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [router]);

  return { profile, setProfile, loading, error };
}
