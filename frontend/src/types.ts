export type MatchStatus = "likely" | "possible" | "low_confidence" | "unknown";

export interface CurrentUser {
  id: string;
  email: string;
  full_name: string;
  role: "staff" | "admin";
  is_active: boolean;
}

export interface Photo {
  id: string;
  storage_path: string;
  source: string;
  created_at: string;
}

export interface CustomerSummary {
  id: string;
  full_name: string;
  consent_status: string;
  created_at: string;
  photos: Photo[];
}

export interface CustomerDetail extends CustomerSummary {
  email: string | null;
  phone: string | null;
  notes: string | null;
}

export interface Detection {
  id: string;
  camera_id: string;
  status: MatchStatus;
  score: number;
  confidence_pct: number;
  matched_customer_id: string | null;
  matched_customer_name: string | null;
  matched_customer_photo: string | null;
  thumbnail_path: string | null;
  confirmed: boolean;
  warning?: string | null;
  created_at: string;
}

export interface IdentifyResult {
  status: MatchStatus;
  score: number;
  confidence_pct: number;
  matched_customer_id: string | null;
  matched_customer_name: string | null;
  detection_id: string | null;
  warning: string | null;
}

export interface AuditLog {
  id: string;
  user_id: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  ip_address: string | null;
  detail: Record<string, unknown> | null;
  created_at: string;
}

export interface UserOut {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}
