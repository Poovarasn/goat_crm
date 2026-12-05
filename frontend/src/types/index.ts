export type UserRole = 'admin' | 'user'

export interface User {
  id: number
  farm_id: number
  username: string
  email: string
  full_name: string
  phone?: string | null
  role: UserRole
  google_email?: string | null
  avatar_url?: string | null
  is_active: boolean
  last_login_at?: string | null
  created_at: string
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  total_pages: number
}

export interface Season {
  id: number
  name: string
  code: string
  start_date: string
  expected_sale_date?: string | null
  starting_avg_weight_kg: number
  target_weight_kg: number
  status: string
  notes?: string | null
  is_sample: boolean
  goat_count: number
  live_count: number
  sold_count: number
  ready_count: number
  avg_current_weight_kg: number
  total_purchase_investment: number
  total_expenses: number
  total_sales_revenue: number
  net_profit: number
}

export interface Cage {
  id: number
  cage_number: string
  name: string
  shed_name?: string | null
  max_capacity: number
  status: string
  purchase_cost: number
  maintenance_notes?: string | null
  is_sample: boolean
  current_goat_count: number
  available_capacity: number
  occupancy_pct: number
  avg_weight_kg: number
  total_expenses: number
  total_sales_revenue: number
}

export interface Goat {
  id: number
  goat_code: string
  qr_code_value: string
  qr_image_path?: string | null
  name?: string | null
  breed: string
  gender: 'Male' | 'Female'
  age_group: 'Kid' | 'Mature'
  date_of_birth?: string | null
  purchase_id?: number | null
  supplier_id?: number | null
  supplier_name?: string | null
  purchase_date?: string | null
  initial_weight_kg: number
  current_weight_kg: number
  target_weight_kg: number
  purchase_price: number
  estimated_value: number
  current_cage_id?: number | null
  cage_number?: string | null
  cage_name?: string | null
  season_id?: number | null
  season_name?: string | null
  batch_id?: number | null
  health_status: string
  vaccination_status: string
  deworming_status: string
  sale_status: string
  death_status: boolean
  death_date?: string | null
  death_reason?: string | null
  primary_photo_path?: string | null
  notes?: string | null
  is_sample: boolean
}

export interface Supplier {
  id: number
  supplier_code: string
  name: string
  phone?: string | null
  email?: string | null
  address?: string | null
  notes?: string | null
  is_sample: boolean
  total_purchases: number
  total_purchase_value: number
  total_paid: number
  pending_payments: number
}

export interface Customer {
  id: number
  customer_code: string
  name: string
  phone?: string | null
  whatsapp_number?: string | null
  email?: string | null
  address?: string | null
  notes?: string | null
  is_sample: boolean
  total_orders: number
  total_purchase_amount: number
  outstanding_amount: number
  last_purchase_date?: string | null
  whatsapp_link?: string | null
}
