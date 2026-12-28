CREATE TABLE customers (id text PRIMARY KEY, name text NOT NULL, do_not_call boolean DEFAULT false);
CREATE TABLE technicians (id text PRIMARY KEY, name text NOT NULL);
CREATE TABLE visits (id text PRIMARY KEY, customer_id text REFERENCES customers, visit_date date, slot text, status text);
CREATE TABLE waiting_list (customer_id text PRIMARY KEY REFERENCES customers, preferred_slot text);
CREATE TABLE call_responses (id serial PRIMARY KEY, visit_id text REFERENCES visits, customer_id text REFERENCES customers, response text, at timestamptz DEFAULT now());
CREATE TABLE schedule (
  technician_id text REFERENCES technicians, visit_date date, slot text,
  customer_id text REFERENCES customers, reason text NOT NULL,
  UNIQUE (technician_id, visit_date, slot),   -- no double booking
  UNIQUE (customer_id, visit_date)
);
