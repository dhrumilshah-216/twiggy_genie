import type {
  AuthResponse,
  Cart,
  DietType,
  Order,
  OrderPreview,
  UserProfile,
} from "./types";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL ||
  (process.env.NODE_ENV === "production" ? "" : "http://localhost:8000");

function getApiUrl(): string {
  if (!API_URL) {
    throw new Error("NEXT_PUBLIC_API_URL is not configured for production");
  }
  return API_URL;
}
const TOKEN_KEY = "twiggy_genie_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  if (typeof window !== "undefined") {
    localStorage.setItem(TOKEN_KEY, token);
  }
}

export function clearToken(): void {
  if (typeof window !== "undefined") {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${getApiUrl()}${path}`, { ...init, headers });
  if (!res.ok) {
    if (res.status === 401) {
      clearToken();
    }
    const errBody = await res.json().catch(() => ({}));
    const msg =
      errBody?.error?.message ||
      errBody?.detail ||
      `Request failed (${res.status})`;
    throw new ApiError(msg, res.status);
  }
  return res.json() as Promise<T>;
}

export async function createEvalToken(payload: {
  diet: DietType;
  allergens: string[];
  city: string;
  budget: number;
}): Promise<{ token: string }> {
  return apiFetch<{ token: string }>("/api/eval/token", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function signUp(payload: {
  name: string;
  email: string;
  password: string;
  city: string;
  diet: DietType;
  allergens: string[];
  budget: number;
}): Promise<AuthResponse> {
  return apiFetch<AuthResponse>("/api/auth/signup", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function login(payload: {
  email: string;
  password: string;
}): Promise<AuthResponse> {
  return apiFetch<AuthResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function logout(): Promise<void> {
  try {
    await apiFetch<{ status: string }>("/api/auth/logout", {
      method: "POST",
    });
  } catch {
    // Ignore network/401 errors on logout
  } finally {
    clearToken();
  }
}

export async function upgradeAccount(payload: {
  name: string;
  email: string;
  password: string;
}): Promise<AuthResponse> {
  return apiFetch<AuthResponse>("/api/auth/upgrade", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function getProfile(): Promise<UserProfile> {
  return apiFetch<UserProfile>("/api/profile");
}

export async function updateProfile(
  payload: Partial<Omit<UserProfile, "user_id">>
): Promise<UserProfile> {
  return apiFetch<UserProfile>("/api/profile", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export async function getCart(): Promise<Cart> {
  return apiFetch<Cart>("/api/cart");
}

export async function updateCartItem(
  dishId: string,
  quantity: number
): Promise<Cart> {
  return apiFetch<Cart>(`/api/cart/items/${dishId}`, {
    method: "PATCH",
    body: JSON.stringify({ quantity }),
  });
}

export async function removeCartItem(dishId: string): Promise<Cart> {
  return apiFetch<Cart>(`/api/cart/items/${dishId}`, {
    method: "DELETE",
  });
}

export async function clearCart(): Promise<Cart> {
  return apiFetch<Cart>("/api/cart", { method: "DELETE" });
}

export async function previewOrder(): Promise<OrderPreview> {
  return apiFetch<OrderPreview>("/api/orders/preview", { method: "POST" });
}

export async function placeOrder(
  confirmationId: string,
  highValueApproved = false
): Promise<Order> {
  return apiFetch<Order>("/api/orders", {
    method: "POST",
    body: JSON.stringify({
      confirmation_id: confirmationId,
      high_value_approved: highValueApproved,
    }),
  });
}

export async function listOrders(): Promise<Order[]> {
  return apiFetch<Order[]>("/api/orders");
}

export async function cancelOrder(orderId: string): Promise<Order> {
  return apiFetch<Order>(`/api/orders/${orderId}/cancel`, { method: "POST" });
}

export async function streamChat(
  message: string,
  sessionId: string | null,
  onEvent: (event: Record<string, unknown>) => void
): Promise<void> {
  const token = getToken();
  const res = await fetch(`${getApiUrl()}/api/chat`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ message, session_id: sessionId }),
  });

  if (!res.ok || !res.body) {
    if (res.status === 401) {
      clearToken();
    }
    const errBody = await res.json().catch(() => ({}));
    throw new ApiError(
      errBody?.error?.message || `Chat failed (${res.status})`,
      res.status
    );
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";
    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed.startsWith("data:")) continue;
      const raw = trimmed.slice(5).trim();
      if (!raw || raw === "[DONE]") continue;
      try {
        onEvent(JSON.parse(raw));
      } catch {
        // Ignore malformed SSE chunk
      }
    }
  }
}
