from statistics import mean

MIN_RELEASE = {"short": 15, "wide": 35}


def window(elapsed, positions):
    reversal = sum(max(0, second-first) for first, second in zip(positions, positions[1:]))
    settled_at = elapsed[-1] + 1000
    for i, position in enumerate(positions):
        if abs(position) <= 0.8 and all(abs(value) <= 0.8 for value in positions[i:]):
            settled_at = elapsed[i]
            break
    return {
        "resting_error_deg": abs(mean(positions[-2:])),
        "reversal_deg": reversal,
        "opening_speed": (positions[0] - positions[2])*1000/elapsed[2],
        "settled_at_ms": settled_at,
    }


def open_arc(travel_family, positions):
    start = positions[0]
    min_angle = MIN_RELEASE[travel_family]
    return min_angle <= start <= min_angle + 25
