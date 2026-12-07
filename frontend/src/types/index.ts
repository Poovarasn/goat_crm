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
  species: 'Goat' | 'Sheep'
  breed: string
  gender: 'Male' | 'Female'
  purpose: 'Breeding' | 'Sale'
  is_for_sale: boolean
  age_group: 'Kid' | 'Mature'
  date_of_birth?: string | null
  parent_sire_id?: number | null
  parent_dam_id?: number | null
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

export interface BreedingRecord {
  id: number
  breeding_code: string
  dam_id: number
  dam_code: string
  dam_name?: string | null
  sire_id?: number | null
  sire_code?: string | null
  sire_name?: string | null
  species: 'Goat' | 'Sheep'
  mating_date?: string | null
  expected_due_date?: string | null
  actual_delivery_date?: string | null
  status: 'Planned' | 'Bred / Pregnant' | 'Delivered' | 'Aborted / Failed'
  kids_born_count: number
  male_kids_count: number
  female_kids_count: number
  stillborn_count: number
  notes?: string | null
  is_sample: boolean
  created_at: string
}

export interface BreedingFemaleMonitor {
  goat_id: number
  goat_code: string
  name?: string | null
  species: 'Goat' | 'Sheep'
  breed: string
  age_group: string
  purpose: string
  is_for_sale: boolean
  sale_status: string
  health_status: string
  current_weight_kg: number
  cage_number?: string | null
  season_name?: string | null
  deliveries_this_year: number
  yearly_target: number
  total_deliveries: number
  total_kids_born: number
  total_male_kids: number
  total_female_kids: number
  last_delivery_date?: string | null
  active_breeding_id?: number | null
  active_breeding_code?: string | null
  active_mating_date?: string | null
  expected_due_date?: string | null
  days_until_due?: number | null
  next_recommended_breeding_date?: string | null
  monitoring_status: string
}

export interface BreedingMonitorSummary {
  total_breeding_females: number
  goat_females: number
  sheep_females: number
  pregnant_count: number
  due_soon_count: number
  overdue_breeding_count: number
  target_met_count: number
  deliveries_this_year: number
  kids_born_this_year: number
  male_kids_this_year: number
  female_kids_this_year: number
}

export interface BreedingMonitorResponse {
  summary: BreedingMonitorSummary
  females: BreedingFemaleMonitor[]
}
