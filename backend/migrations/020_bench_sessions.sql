CREATE TABLE bench_sessions (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    door_code text NOT NULL REFERENCES exhibit_doors(code),
    submitted_by bigint NOT NULL REFERENCES users(id),
    revision smallint NOT NULL DEFAULT 0 CHECK (revision BETWEEN 0 AND 3),
    state text NOT NULL DEFAULT 'recording' CHECK (state IN ('recording','queued','adjustment_required','ready','witnessed')),
    signed_by bigint REFERENCES users(id),
    signed_at timestamptz,
    CHECK ((state = 'witnessed') = (signed_by IS NOT NULL AND signed_at IS NOT NULL)),
    CHECK (signed_by IS NULL OR signed_by<>submitted_by)
);
CREATE UNIQUE INDEX one_active_door_session ON bench_sessions(door_code) WHERE state<>'witnessed';
CREATE TABLE bench_marks (
    session_id bigint NOT NULL REFERENCES bench_sessions(id),
    revision smallint NOT NULL CHECK (revision BETWEEN 1 AND 3),
    tag text NOT NULL UNIQUE,
    note text NOT NULL CHECK (length(note) BETWEEN 5 AND 200),
    recorded_by bigint NOT NULL REFERENCES users(id),
    PRIMARY KEY (session_id,revision)
);
