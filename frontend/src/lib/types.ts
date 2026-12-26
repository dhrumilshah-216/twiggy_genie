export type DietType = "veg" | "jain" | "eggetarian" | "nonveg";

export interface UserProfile {
  user_id: string;
  diet: DietType;
  allergens: string[];
  city: string;
  budget: number;
  address: string | null;
}

export interface CartItem {
  id: string;
  dish_id: string;
  dish_name: string;
  unit_price: number;
  quantity: number;
  line_total: number;
}

export interface Cart {
  id: string;
  restaurant_id: string | null;
  subtotal: number;
  delivery_fee: number;
  total: number;
  items: CartItem[];
}

export interface OrderPreview {
  confirmation_id: string;
  cart_id: string;
  total_amount: number;
  estimated_eta_minutes: number;
  requires_high_value_approval: boolean;
  expires_at: string;
}

export interface OrderItem {
  id: string;
  dish_id: string;
  dish_name: string;
  unit_price: number;
  quantity: number;
  line_total: number;
}

export interface Order {
  id: string;
  restaurant_id: string;
  confirmation_id: string;
  status: string;
  subtotal: number;
  delivery_fee: number;
  total: number;
  estimated_eta_minutes: number;
  delivery_address: string | null;
  created_at: string;
  items: OrderItem[];
}

export interface ToolEvent {
  type: "tool_call" | "tool_result";
  tool: string;
  arguments: Record<string, unknown>;
  status: "running" | "ok" | "error";
  summary?: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  tools?: ToolEvent[];
}

export interface AuthResponse {
  token: string;
  user_id: string;
  email: string;
  name: string;
}
