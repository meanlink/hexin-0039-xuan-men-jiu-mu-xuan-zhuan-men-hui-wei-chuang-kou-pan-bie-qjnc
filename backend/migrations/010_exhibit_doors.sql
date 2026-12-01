CREATE TABLE exhibit_doors (
    code text PRIMARY KEY,
    label text NOT NULL,
    travel_family text NOT NULL CHECK (travel_family IN ('short','wide')),
    resting_band_deg double precision NOT NULL CHECK (resting_band_deg BETWEEN 0.3 AND 3.0)
);
CREATE TABLE return_exemplars (
    code text PRIMARY KEY,
    travel_family text NOT NULL CHECK (travel_family IN ('short','wide')),
    observed_class text NOT NULL CHECK (observed_class IN ('normal','drag','bounce')),
    elapsed_ms integer[] NOT NULL CHECK (cardinality(elapsed_ms)=7 AND array_position(elapsed_ms,NULL) IS NULL),
    angle_deg double precision[] NOT NULL CHECK (cardinality(angle_deg)=7 AND array_position(angle_deg,NULL) IS NULL)
);
