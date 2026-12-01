from random import Random


def seed(conn):
    conn.execute(
        "INSERT INTO exhibit_doors(code,label,travel_family,resting_band_deg) "
        "VALUES ('G-DELTA','旧木旋门半幅道具','short',0.6) ON CONFLICT DO NOTHING"
    )
    base = {
        "normal": [28, 18, 9, 2.8, 0.6, 0.23, 0.08],
        "drag": [28, 25, 22, 18, 14, 8, 4],
        "bounce": [28, 13, 2, -6, 3.2, -1.5, 0.8],
    }
    rnd = Random(39)
    for label, curve in base.items():
        for sample in range(14):
            elapsed = [0, 330+sample*3, 680+sample*7, 1030+sample*10, 1450+sample*5, 1860+sample*7, 2250+sample*8]
            positions = [round(value+rnd.uniform(-0.15, 0.15), 4) for value in curve]
            conn.execute(
                "INSERT INTO return_exemplars(code,travel_family,observed_class,elapsed_ms,angle_deg) "
                "VALUES (%s,'short',%s,%s,%s) ON CONFLICT DO NOTHING",
                (f"REF-{label.upper()}-{sample:02d}", label, elapsed, positions),
            )
