# Goat Farm CRM & ERP — User Manual

## Roles
- **Admin**: Full access to all 18 modules, including User Management, Settings, OAuth Integrations, Cage Capacity Override, Sample Data removal, and Database Backup & Restore.
- **Normal User**: Full operational access (Dashboard, Goats, Purchases, Cages, Seasons & Batches, Weights, Vaccination & Health, Expenses, Sales, Billing, Customers, Suppliers, Social Media Composer, Notifications, Reports).

## Core Workflows

### 1. Recording a Bulk Purchase & Auto-Generating Goats
1. Go to **Purchases -> New Purchase**.
2. Select an existing supplier or enter a new supplier name.
3. Choose the **Season** and target **Cage** (optional).
4. Enter Quantity, Breed, Male/Female counts, Average Weight, Price per Goat, Transport & Other expenses, and Amount Paid.
5. Keep **Auto-generate Goat IDs & QR Codes** checked and click **Confirm Purchase**.
6. The backend calculates `goat_purchase_amount`, `total_amount`, creates a Purchase Bill, generates unique Goat IDs + QR PNG images, creates initial weight records, and assigns goats to the cage.

### 2. Cage Capacity & Transfers
- Cages visually display occupancy (`current / max_capacity`).
- Assigning or transferring goats beyond `max_capacity` is blocked unless an **Admin** checks **Administrator Override**.
- All transfers are logged in **Recent Cage Transfers** and on each goat's profile.

### 3. Weight Tracking & Ready-for-Sale Status
- Record individual measurements via **Weight Management -> Record Weight**, or enter dozens at once via **Bulk Weight Entry** (`SG0016, 25.4`).
- The backend computes Weight Gained, Days Elapsed, Average Daily Gain (ADG), Monthly Gain, Remaining Weight, and Estimated Maturity Date.
- When `current_weight >= target_weight`, the goat automatically changes to **Ready for Sale** (it is never marked Sold automatically).

### 4. Vaccination, Deworming & Liver Tonic Schedules
- Configure schedules and records in **Vaccination & Health** for a single goat, an entire cage, or an entire season.
- Medical intervals and dosages are never hardcoded—enter the veterinarian's prescribed dosage and due date.
- Any medical record with `cost > 0` automatically creates/updates one linked entry in **Expenses** without double-counting.

### 5. Sales & PDF Invoices
- Go to **Sales -> New Sale** and choose **Per Goat**, **Per Kilogram**, **Per Cage** (e.g., 10 cages × ₹450 = ₹4,500), or **Custom Negotiated Amount**.
- Confirmed sales automatically mark selected goats as **Sold** and prevent selling the same goat twice.
- Download or print PDF invoices from **Sales** or **Billing & Invoices** (INR `₹` default; optional GST configurable in **Settings -> Farm & Billing**).
