CREATE TABLE return_traces (
    session_id bigint NOT NULL REFERENCES bench_sessions(id),
    revision smallint NOT NULL CHECK (revision BETWEEN 0 AND 3),
    direction text NOT NULL CHECK (direction IN ('cw','ccw')),
    elapsed_ms integer[] NOT NULL CHECK (cardinality(elapsed_ms)=7 AND array_position(elapsed_ms,NULL) IS NULL),
    angle_deg double precision[] NOT NULL CHECK (cardinality(angle_deg)=7 AND array_position(angle_deg,NULL) IS NULL),
    PRIMARY KEY(session_id,revision,direction)
);
