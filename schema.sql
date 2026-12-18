CREATE TABLE IF NOT EXISTS case_history (
    case_id TEXT NOT NULL,
    version INTEGER NOT NULL CHECK (version > 0),
    workflow_status TEXT NOT NULL CHECK (workflow_status IN ('open', 'in_review', 'closed')),
    first_received_utc TEXT NOT NULL,
    PRIMARY KEY (case_id, version)
);

CREATE VIEW IF NOT EXISTS current_cases AS
SELECT h.case_id, h.version, h.workflow_status, h.first_received_utc
FROM case_history h
JOIN (SELECT case_id, max(version) AS version FROM case_history GROUP BY case_id) latest
USING (case_id, version);
