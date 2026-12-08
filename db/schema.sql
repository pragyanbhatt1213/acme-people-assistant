CREATE TABLE employees (
  id            SERIAL PRIMARY KEY,
  employee_code VARCHAR(10)  NOT NULL UNIQUE,            -- '1001'
  name          VARCHAR(100) NOT NULL,
  email         VARCHAR(150) NOT NULL UNIQUE,
  department    VARCHAR(60)  NOT NULL,
  designation   VARCHAR(80)  NOT NULL,
  manager_id    INTEGER REFERENCES employees(id) ON DELETE SET NULL,
  join_date     DATE         NOT NULL,
  location      VARCHAR(80)  NOT NULL,
  is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
  CONSTRAINT employees_not_own_manager CHECK (manager_id IS NULL OR manager_id <> id)
);
CREATE INDEX idx_employees_manager ON employees (manager_id);

CREATE TABLE leave_types (
  id           SERIAL PRIMARY KEY,
  name         VARCHAR(40) NOT NULL UNIQUE,              -- 'Annual', 'Sick', 'Casual'
  annual_quota INTEGER     NOT NULL CHECK (annual_quota >= 0),
  aliases      TEXT[]      NOT NULL DEFAULT '{}',        -- lowercase, e.g. {'al','earned'}
  description  TEXT,
  is_active    BOOLEAN     NOT NULL DEFAULT TRUE
);

CREATE TABLE leave_balances (
  id            SERIAL PRIMARY KEY,
  employee_id   INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
  leave_type_id INTEGER NOT NULL REFERENCES leave_types(id),
  year          INTEGER NOT NULL CHECK (year BETWEEN 2000 AND 2100),
  allocated     INTEGER NOT NULL CHECK (allocated >= 0),
  used          INTEGER NOT NULL DEFAULT 0 CHECK (used >= 0),
  remaining     INTEGER GENERATED ALWAYS AS (allocated - used) STORED,
  CONSTRAINT leave_balances_used_le_allocated CHECK (used <= allocated),
  CONSTRAINT leave_balances_unique UNIQUE (employee_id, leave_type_id, year)
);
CREATE INDEX idx_leave_balances_emp_year ON leave_balances (employee_id, year);

CREATE TABLE leave_requests (
  id            SERIAL PRIMARY KEY,
  employee_id   INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
  leave_type_id INTEGER NOT NULL REFERENCES leave_types(id),
  start_date    DATE    NOT NULL,
  end_date      DATE    NOT NULL,
  status        VARCHAR(10) NOT NULL CHECK (status IN ('approved','pending','rejected')),
  days          INTEGER NOT NULL CHECK (days >= 1),
  created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT leave_requests_dates CHECK (end_date >= start_date),
  CONSTRAINT leave_requests_days_le_span CHECK (days <= (end_date - start_date) + 1)
);
CREATE INDEX idx_leave_requests_emp_start ON leave_requests (employee_id, start_date DESC);

CREATE TABLE policy_sections (
  id              SERIAL PRIMARY KEY,
  section_id      VARCHAR(40)  NOT NULL,                 -- stable key, e.g. 'CASUAL_QUOTA'; 'NONE' is reserved
  title           VARCHAR(120) NOT NULL,
  content         TEXT         NOT NULL,                 -- verbatim text shown to users
  version         VARCHAR(20)  NOT NULL,
  effective_from  DATE         NOT NULL,
  effective_until DATE,
  status          VARCHAR(10)  NOT NULL CHECK (status IN ('approved','draft','retired')),
  CONSTRAINT policy_sections_unique UNIQUE (section_id, version),
  CONSTRAINT policy_sections_not_reserved CHECK (section_id <> 'NONE')
);

CREATE TABLE sessions (
  id          SERIAL PRIMARY KEY,
  employee_id INTEGER NOT NULL REFERENCES employees(id) ON DELETE CASCADE,
  token_hash  CHAR(64) NOT NULL UNIQUE,                  -- SHA-256 hex of the opaque token; raw token never stored
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at  TIMESTAMPTZ NOT NULL,
  revoked_at  TIMESTAMPTZ
);
CREATE INDEX idx_sessions_employee ON sessions (employee_id);
