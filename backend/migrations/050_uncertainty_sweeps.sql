CREATE TABLE reference_snapshots (
    session_id bigint NOT NULL,
    revision smallint NOT NULL,
    travel_family text NOT NULL CHECK (travel_family IN ('short','wide')),
    grid_width_deg double precision NOT NULL CHECK (grid_width_deg BETWEEN 0.01 AND 5.0),
    taken_at timestamptz NOT NULL DEFAULT now(),
    curves jsonb NOT NULL,
    PRIMARY KEY (session_id, revision),
    FOREIGN KEY (session_id, revision) REFERENCES revision_assessments(session_id, revision)
);
CREATE TABLE uncertainty_sweeps (
    session_id bigint NOT NULL,
    revision smallint NOT NULL,
    direction text NOT NULL CHECK (direction IN ('cw','ccw')),
    generation smallint NOT NULL DEFAULT 1 CHECK (generation BETWEEN 1 AND 9),
    state text NOT NULL CHECK (state IN ('pending','passed','failed','superseded')),
    grid_width_deg double precision NOT NULL CHECK (grid_width_deg BETWEEN 0.01 AND 5.0),
    total_combos integer NOT NULL CHECK (total_combos = 2187),
    processed_combos integer NOT NULL DEFAULT 0 CHECK (processed_combos BETWEEN 0 AND 2187),
    counterexample_count integer NOT NULL DEFAULT 0 CHECK (counterexample_count >= 0),
    finalized_at timestamptz,
    PRIMARY KEY (session_id, revision, direction, generation),
    FOREIGN KEY (session_id, revision) REFERENCES revision_assessments(session_id, revision),
    CHECK (state IN ('pending','superseded') OR processed_combos = total_combos),
    CHECK (state = 'pending' OR finalized_at IS NOT NULL),
    CHECK (state <> 'passed' OR counterexample_count = 0),
    CHECK (state <> 'failed' OR counterexample_count > 0)
);
CREATE TABLE sweep_chunks (
    session_id bigint NOT NULL,
    revision smallint NOT NULL,
    direction text NOT NULL CHECK (direction IN ('cw','ccw')),
    generation smallint NOT NULL CHECK (generation BETWEEN 1 AND 9),
    chunk_index smallint NOT NULL CHECK (chunk_index BETWEEN 0 AND 8),
    job_id bigint NOT NULL UNIQUE REFERENCES jobs(id),
    start_combo integer NOT NULL CHECK (start_combo BETWEEN 0 AND 2186),
    span integer NOT NULL CHECK (span BETWEEN 1 AND 243),
    state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','succeeded','skipped')),
    PRIMARY KEY (session_id, revision, direction, generation, chunk_index),
    FOREIGN KEY (session_id, revision, direction, generation)
        REFERENCES uncertainty_sweeps(session_id, revision, direction, generation)
);
CREATE TABLE sweep_counterexamples (
    session_id bigint NOT NULL,
    revision smallint NOT NULL,
    direction text NOT NULL CHECK (direction IN ('cw','ccw')),
    generation smallint NOT NULL CHECK (generation BETWEEN 1 AND 9),
    reason text NOT NULL CHECK (reason IN ('abnormal_class','outside_band')),
    combo_index integer NOT NULL CHECK (combo_index BETWEEN 0 AND 2186),
    angle_deg double precision[] NOT NULL CHECK (cardinality(angle_deg)=7 AND array_position(angle_deg,NULL) IS NULL),
    predicted_class text NOT NULL CHECK (predicted_class IN ('normal','drag','bounce')),
    confidence double precision NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    resting_error_deg double precision NOT NULL CHECK (resting_error_deg >= 0),
    reversal_deg double precision NOT NULL CHECK (reversal_deg >= 0),
    opening_speed double precision NOT NULL,
    settled_at_ms integer NOT NULL,
    within_band boolean NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (session_id, revision, direction, generation, reason),
    FOREIGN KEY (session_id, revision, direction, generation)
        REFERENCES uncertainty_sweeps(session_id, revision, direction, generation)
);
CREATE TABLE trace_corrections (
    session_id bigint NOT NULL,
    revision smallint NOT NULL,
    direction text NOT NULL CHECK (direction IN ('cw','ccw')),
    generation smallint NOT NULL CHECK (generation BETWEEN 2 AND 9),
    elapsed_ms integer[] NOT NULL CHECK (cardinality(elapsed_ms)=7 AND array_position(elapsed_ms,NULL) IS NULL),
    angle_deg double precision[] NOT NULL CHECK (cardinality(angle_deg)=7 AND array_position(angle_deg,NULL) IS NULL),
    grid_width_deg double precision NOT NULL CHECK (grid_width_deg BETWEEN 0.01 AND 5.0),
    reason text NOT NULL CHECK (length(reason) BETWEEN 5 AND 200),
    recorded_by bigint NOT NULL REFERENCES users(id),
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (session_id, revision, direction, generation),
    FOREIGN KEY (session_id, revision, direction) REFERENCES return_traces(session_id, revision, direction)
);
CREATE TABLE reading_seals (
    session_id bigint NOT NULL,
    revision smallint NOT NULL,
    direction text NOT NULL CHECK (direction IN ('cw','ccw')),
    generation smallint NOT NULL CHECK (generation BETWEEN 1 AND 9),
    elapsed_ms integer[] NOT NULL CHECK (cardinality(elapsed_ms)=7 AND array_position(elapsed_ms,NULL) IS NULL),
    angle_deg double precision[] NOT NULL CHECK (cardinality(angle_deg)=7 AND array_position(angle_deg,NULL) IS NULL),
    sealed_by bigint NOT NULL REFERENCES users(id),
    sealed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (session_id, revision, direction),
    FOREIGN KEY (session_id, revision, direction) REFERENCES return_traces(session_id, revision, direction)
);
