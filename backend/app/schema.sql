-- Portable across PostgreSQL (production) and SQLite (default, tests). {pk} and {ts} are filled in by db.py.
-- Money = integer minor units (paise). Dates = DATE. Hours = 0..23 (hourly slots). No semicolons inside comments or strings.
CREATE TABLE IF NOT EXISTS users (
  id {pk},
  name VARCHAR(100) NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(10) NOT NULL DEFAULT 'customer' CHECK (role IN ('customer', 'provider')),
  phone VARCHAR(20),
  created_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS categories (
  id {pk},
  slug VARCHAR(40) NOT NULL UNIQUE,
  name VARCHAR(60) NOT NULL,
  icon VARCHAR(8)
);
CREATE TABLE IF NOT EXISTS provider_profiles (
  id {pk},
  user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  category_id INTEGER NOT NULL REFERENCES categories(id),
  headline VARCHAR(120) NOT NULL,
  bio TEXT,
  hourly_rate_minor INTEGER NOT NULL CHECK (hourly_rate_minor > 0),
  city VARCHAR(80) NOT NULL,
  lat DOUBLE PRECISION NOT NULL,
  lng DOUBLE PRECISION NOT NULL,
  service_radius_km INTEGER NOT NULL DEFAULT 10,
  experience_years INTEGER NOT NULL DEFAULT 0,
  is_active BOOLEAN NOT NULL DEFAULT TRUE
);
CREATE INDEX IF NOT EXISTS provider_profiles_category ON provider_profiles (category_id);
CREATE INDEX IF NOT EXISTS provider_profiles_geo ON provider_profiles (lat, lng);
CREATE TABLE IF NOT EXISTS availability (
  id {pk},
  provider_id INTEGER NOT NULL REFERENCES provider_profiles(id) ON DELETE CASCADE,
  weekday INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
  start_hour INTEGER NOT NULL CHECK (start_hour BETWEEN 0 AND 23),
  end_hour INTEGER NOT NULL CHECK (end_hour BETWEEN 1 AND 24),
  CHECK (end_hour > start_hour),
  UNIQUE (provider_id, weekday)
);
CREATE TABLE IF NOT EXISTS time_off (
  id {pk},
  provider_id INTEGER NOT NULL REFERENCES provider_profiles(id) ON DELETE CASCADE,
  date DATE NOT NULL,
  reason VARCHAR(120),
  UNIQUE (provider_id, date)
);
CREATE TABLE IF NOT EXISTS bookings (
  id {pk},
  customer_id INTEGER NOT NULL REFERENCES users(id),
  provider_id INTEGER NOT NULL REFERENCES provider_profiles(id),
  date DATE NOT NULL,
  start_hour INTEGER NOT NULL CHECK (start_hour BETWEEN 0 AND 23),
  duration_hours INTEGER NOT NULL DEFAULT 1 CHECK (duration_hours BETWEEN 1 AND 8),
  address VARCHAR(255) NOT NULL,
  notes TEXT,
  rate_minor INTEGER NOT NULL,
  status VARCHAR(12) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'confirmed', 'completed', 'cancelled', 'rejected', 'expired')),
  hours_worked INTEGER,
  cancelled_by VARCHAR(10),
  cancel_reason VARCHAR(300),
  completed_at {ts},
  created_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS bookings_provider_date ON bookings (provider_id, date);
CREATE INDEX IF NOT EXISTS bookings_customer_date ON bookings (customer_id, date);
-- One row per provider-hour held by a live booking. The primary key is the double-booking guard:
-- two requests can never hold the same hour, even when they race. Rows are removed when a booking is cancelled, rejected or expired.
CREATE TABLE IF NOT EXISTS booking_slots (
  provider_id INTEGER NOT NULL REFERENCES provider_profiles(id) ON DELETE CASCADE,
  date DATE NOT NULL,
  hour INTEGER NOT NULL CHECK (hour BETWEEN 0 AND 23),
  booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
  PRIMARY KEY (provider_id, date, hour)
);
CREATE INDEX IF NOT EXISTS booking_slots_booking ON booking_slots (booking_id);
CREATE TABLE IF NOT EXISTS reviews (
  id {pk},
  booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id) ON DELETE CASCADE,
  customer_id INTEGER NOT NULL REFERENCES users(id),
  provider_id INTEGER NOT NULL REFERENCES provider_profiles(id),
  rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
  comment VARCHAR(1000),
  reply VARCHAR(500),
  replied_at {ts},
  created_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS reviews_provider ON reviews (provider_id);
CREATE TABLE IF NOT EXISTS favourites (
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  provider_id INTEGER NOT NULL REFERENCES provider_profiles(id) ON DELETE CASCADE,
  created_at {ts} DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (user_id, provider_id)
);
CREATE TABLE IF NOT EXISTS notifications (
  id {pk},
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  kind VARCHAR(30) NOT NULL,
  title VARCHAR(120) NOT NULL,
  body VARCHAR(300),
  booking_id INTEGER REFERENCES bookings(id) ON DELETE CASCADE,
  read_at {ts},
  created_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS notifications_user ON notifications (user_id, id);

-- Customer quote requests and provider estimates. Photos are limited, validated image payloads
-- stored in the database so they follow the same backup/retention lifecycle as the request.
CREATE TABLE IF NOT EXISTS quote_requests (
  id {pk},
  customer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  category_id INTEGER NOT NULL REFERENCES categories(id),
  title VARCHAR(120) NOT NULL,
  description TEXT NOT NULL,
  address VARCHAR(255) NOT NULL,
  city VARCHAR(80) NOT NULL,
  lat DOUBLE PRECISION,
  lng DOUBLE PRECISION,
  status VARCHAR(12) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'awarded', 'cancelled', 'completed')),
  awarded_quote_id INTEGER,
  created_at {ts} DEFAULT CURRENT_TIMESTAMP,
  updated_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS quote_requests_customer ON quote_requests (customer_id, created_at);
CREATE INDEX IF NOT EXISTS quote_requests_category_status ON quote_requests (category_id, status, created_at);
CREATE TABLE IF NOT EXISTS quote_request_photos (
  id {pk},
  request_id INTEGER NOT NULL REFERENCES quote_requests(id) ON DELETE CASCADE,
  filename VARCHAR(100) NOT NULL,
  content_type VARCHAR(30) NOT NULL,
  data_base64 TEXT NOT NULL,
  size_bytes INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS quote_photos_request ON quote_request_photos (request_id);
CREATE TABLE IF NOT EXISTS quotes (
  id {pk},
  request_id INTEGER NOT NULL REFERENCES quote_requests(id) ON DELETE CASCADE,
  provider_id INTEGER NOT NULL REFERENCES provider_profiles(id) ON DELETE CASCADE,
  amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
  message VARCHAR(1200) NOT NULL,
  estimated_days INTEGER NOT NULL DEFAULT 1 CHECK (estimated_days BETWEEN 1 AND 365),
  status VARCHAR(12) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'accepted', 'declined')),
  created_at {ts} DEFAULT CURRENT_TIMESTAMP,
  updated_at {ts} DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (request_id, provider_id)
);
CREATE INDEX IF NOT EXISTS quotes_request ON quotes (request_id, created_at);
CREATE TABLE IF NOT EXISTS booking_tracking (
  booking_id INTEGER PRIMARY KEY REFERENCES bookings(id) ON DELETE CASCADE,
  stage VARCHAR(16) NOT NULL DEFAULT 'confirmed' CHECK (stage IN ('confirmed', 'on_the_way', 'arrived', 'completed')),
  note VARCHAR(300),
  share_location BOOLEAN NOT NULL DEFAULT FALSE,
  lat DOUBLE PRECISION,
  lng DOUBLE PRECISION,
  location_updated_at {ts},
  updated_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS booking_tracking_events (
  id {pk},
  booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
  actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  stage VARCHAR(16) NOT NULL CHECK (stage IN ('confirmed', 'on_the_way', 'arrived', 'completed')),
  note VARCHAR(300),
  created_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS tracking_events_booking ON booking_tracking_events (booking_id, id);
CREATE TABLE IF NOT EXISTS provider_verifications (
  id {pk},
  provider_id INTEGER NOT NULL UNIQUE REFERENCES provider_profiles(id) ON DELETE CASCADE,
  status VARCHAR(12) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'verified', 'rejected')),
  identity_document_type VARCHAR(40) NOT NULL,
  identity_name VARCHAR(100) NOT NULL,
  certificate_title VARCHAR(120),
  certificate_issuer VARCHAR(120),
  experience_years INTEGER NOT NULL DEFAULT 0 CHECK (experience_years BETWEEN 0 AND 60),
  portfolio_url VARCHAR(500),
  review_note VARCHAR(500),
  submitted_at {ts} DEFAULT CURRENT_TIMESTAMP,
  reviewed_at {ts}
);
CREATE INDEX IF NOT EXISTS provider_verifications_status ON provider_verifications (status, submitted_at);

-- Customer saved service addresses. Coordinates are optional so an address can still be saved without GPS.
CREATE TABLE IF NOT EXISTS saved_addresses (
  id {pk},
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  label VARCHAR(40) NOT NULL,
  address VARCHAR(255) NOT NULL,
  city VARCHAR(100) NOT NULL,
  postal_code VARCHAR(12),
  landmark VARCHAR(120),
  lat DOUBLE PRECISION,
  lng DOUBLE PRECISION,
  is_default BOOLEAN NOT NULL DEFAULT FALSE,
  created_at {ts} DEFAULT CURRENT_TIMESTAMP,
  updated_at {ts} DEFAULT CURRENT_TIMESTAMP,
  CHECK ((lat IS NULL AND lng IS NULL) OR (lat IS NOT NULL AND lng IS NOT NULL))
);
CREATE INDEX IF NOT EXISTS saved_addresses_user ON saved_addresses (user_id, is_default, id);
CREATE UNIQUE INDEX IF NOT EXISTS saved_addresses_one_default ON saved_addresses (user_id) WHERE is_default=TRUE;

-- One private conversation per booking. Only the booking's customer and assigned professional can participate.
CREATE TABLE IF NOT EXISTS conversations (
  id {pk},
  booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id) ON DELETE CASCADE,
  customer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  provider_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  created_at {ts} DEFAULT CURRENT_TIMESTAMP,
  updated_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS conversations_customer ON conversations (customer_id, updated_at);
CREATE INDEX IF NOT EXISTS conversations_provider ON conversations (provider_user_id, updated_at);
CREATE TABLE IF NOT EXISTS messages (
  id {pk},
  conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  sender_user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body VARCHAR(2000) NOT NULL,
  read_at {ts},
  created_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS messages_conversation ON messages (conversation_id, id);
CREATE INDEX IF NOT EXISTS messages_unread ON messages (conversation_id, sender_user_id, read_at);

-- Payment records. The gateway order is created server-side and only verified gateway events can change status to paid.
CREATE TABLE IF NOT EXISTS payment_orders (
  id {pk},
  booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
  customer_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  gateway VARCHAR(24) NOT NULL DEFAULT 'razorpay',
  gateway_order_id VARCHAR(80) NOT NULL UNIQUE,
  gateway_payment_id VARCHAR(80) UNIQUE,
  amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
  currency VARCHAR(3) NOT NULL DEFAULT 'INR',
  status VARCHAR(16) NOT NULL DEFAULT 'created' CHECK (status IN ('created', 'authorized', 'captured', 'failed', 'refunded')),
  created_at {ts} DEFAULT CURRENT_TIMESTAMP,
  updated_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS payment_orders_booking ON payment_orders (booking_id, created_at);

CREATE TABLE IF NOT EXISTS admin_audit_logs (
  id {pk},
  action VARCHAR(80) NOT NULL,
  subject_type VARCHAR(40) NOT NULL,
  subject_id INTEGER,
  note VARCHAR(500),
  created_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS admin_audit_created ON admin_audit_logs (created_at, id);
CREATE TABLE IF NOT EXISTS payment_webhook_events (
  id {pk},
  event_id VARCHAR(100) NOT NULL UNIQUE,
  event_type VARCHAR(80) NOT NULL,
  received_at {ts} DEFAULT CURRENT_TIMESTAMP
);

-- Operational completion: support cases, refunds, payout ledger and account controls.
-- These tables are additive and existing customer, provider, booking and payment records are preserved.
CREATE TABLE IF NOT EXISTS service_disputes (
  id {pk},
  booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id) ON DELETE RESTRICT,
  opened_by_user_id INTEGER NOT NULL REFERENCES users(id),
  customer_id INTEGER NOT NULL REFERENCES users(id),
  provider_user_id INTEGER NOT NULL REFERENCES users(id),
  reason VARCHAR(48) NOT NULL,
  description VARCHAR(2000) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'open' CHECK (status IN ('open','under_review','resolved_customer','resolved_provider','closed')),
  resolution_note VARCHAR(1000),
  reviewed_by VARCHAR(80),
  created_at {ts} DEFAULT CURRENT_TIMESTAMP,
  updated_at {ts} DEFAULT CURRENT_TIMESTAMP,
  resolved_at {ts}
);
CREATE INDEX IF NOT EXISTS service_disputes_status ON service_disputes(status, created_at);
CREATE INDEX IF NOT EXISTS service_disputes_customer ON service_disputes(customer_id, created_at);
CREATE INDEX IF NOT EXISTS service_disputes_provider ON service_disputes(provider_user_id, created_at);

CREATE TABLE IF NOT EXISTS refund_requests (
  id {pk},
  payment_order_id INTEGER NOT NULL REFERENCES payment_orders(id) ON DELETE RESTRICT,
  booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE RESTRICT,
  customer_id INTEGER NOT NULL REFERENCES users(id),
  amount_minor INTEGER NOT NULL CHECK (amount_minor > 0),
  reason VARCHAR(500) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'requested' CHECK (status IN ('requested','approved','processing','processed','rejected','failed')),
  gateway_refund_id VARCHAR(80) UNIQUE,
  external_reference VARCHAR(120),
  admin_note VARCHAR(1000),
  created_at {ts} DEFAULT CURRENT_TIMESTAMP,
  updated_at {ts} DEFAULT CURRENT_TIMESTAMP,
  processed_at {ts}
);
CREATE INDEX IF NOT EXISTS refund_requests_status ON refund_requests(status, created_at);
CREATE INDEX IF NOT EXISTS refund_requests_booking ON refund_requests(booking_id, created_at);

CREATE TABLE IF NOT EXISTS provider_payouts (
  id {pk},
  payment_order_id INTEGER NOT NULL UNIQUE REFERENCES payment_orders(id) ON DELETE RESTRICT,
  booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE RESTRICT,
  provider_id INTEGER NOT NULL REFERENCES provider_profiles(id) ON DELETE RESTRICT,
  gross_minor INTEGER NOT NULL CHECK (gross_minor >= 0),
  commission_bps INTEGER NOT NULL CHECK (commission_bps BETWEEN 0 AND 5000),
  commission_minor INTEGER NOT NULL CHECK (commission_minor >= 0),
  net_minor INTEGER NOT NULL CHECK (net_minor >= 0),
  status VARCHAR(16) NOT NULL DEFAULT 'held' CHECK (status IN ('held','eligible','approved','paid','failed')),
  transfer_reference VARCHAR(120),
  admin_note VARCHAR(1000),
  created_at {ts} DEFAULT CURRENT_TIMESTAMP,
  updated_at {ts} DEFAULT CURRENT_TIMESTAMP,
  paid_at {ts}
);
CREATE INDEX IF NOT EXISTS provider_payouts_status ON provider_payouts(status, created_at);
CREATE INDEX IF NOT EXISTS provider_payouts_provider ON provider_payouts(provider_id, status, created_at);

CREATE TABLE IF NOT EXISTS admin_account_controls (
  user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
  status VARCHAR(16) NOT NULL DEFAULT 'active' CHECK (status IN ('active','suspended')),
  reason VARCHAR(500),
  updated_at {ts} DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS admin_account_controls_status ON admin_account_controls(status, updated_at);
