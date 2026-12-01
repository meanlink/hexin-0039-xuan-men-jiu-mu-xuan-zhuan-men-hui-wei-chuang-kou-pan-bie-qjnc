CREATE TABLE revision_assessments (
    session_id bigint NOT NULL REFERENCES bench_sessions(id),
    revision smallint NOT NULL,
    job_id bigint NOT NULL UNIQUE REFERENCES jobs(id),
    reference_count smallint NOT NULL CHECK (reference_count BETWEEN 24 AND 180),
    state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','adjustment_required','ready')),
    PRIMARY KEY(session_id,revision)
);
CREATE TABLE direction_judgments (
    session_id bigint NOT NULL,
    revision smallint NOT NULL,
    direction text NOT NULL,
    predicted_class text NOT NULL CHECK (predicted_class IN ('normal','drag','bounce')),
    confidence double precision NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    resting_error_deg double precision NOT NULL CHECK (resting_error_deg >= 0),
    reversal_deg double precision NOT NULL CHECK (reversal_deg >= 0),
    opening_speed double precision NOT NULL,
    settled_at_ms integer NOT NULL,
    within_band boolean NOT NULL,
    PRIMARY KEY(session_id,revision,direction),
    FOREIGN KEY(session_id,revision) REFERENCES revision_assessments(session_id,revision),
    FOREIGN KEY(session_id,revision,direction) REFERENCES return_traces(session_id,revision,direction)
);
