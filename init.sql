\getenv app_password HELPDESK_PASSWORD
\getenv reader_password READER_PASSWORD
CREATE EXTENSION IF NOT EXISTS vector;

CREATE ROLE helpdesk_app LOGIN PASSWORD :'app_password';
CREATE ROLE employee_reader LOGIN PASSWORD :'reader_password';

CREATE TABLE employees (
    employee_id text PRIMARY KEY,
    department text NOT NULL,
    annual_days integer NOT NULL,
    used_days integer NOT NULL CHECK (used_days BETWEEN 0 AND annual_days)
);
INSERT INTO employees VALUES
    ('E101', 'Design', 20, 5),
    ('E102', 'Engineering', 20, 8),
    ('E103', 'Operations', 20, 20);
GRANT SELECT ON employees TO employee_reader;

CREATE TABLE policies (
    source text PRIMARY KEY,
    content text NOT NULL,
    embedding vector(384) NOT NULL
);
GRANT SELECT, INSERT, DELETE ON policies TO helpdesk_app;

CREATE TABLE tickets (
    id serial PRIMARY KEY,
    topic text NOT NULL,
    created_at timestamptz DEFAULT now()
);
GRANT INSERT, SELECT ON tickets TO helpdesk_app;
GRANT USAGE ON SEQUENCE tickets_id_seq TO helpdesk_app;
