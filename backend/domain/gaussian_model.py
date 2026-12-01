from sklearn.naive_bayes import GaussianNB

from domain.curve_features import window
from domain.return_traces import normalize


def build_model(refs):
    design = [list(window(row["elapsed_ms"], row["angle_deg"]).values()) for row in refs]
    targets = [row["observed_class"] for row in refs]
    return GaussianNB(var_smoothing=1e-7).fit(design, targets)


def evaluate(model, direction, elapsed_ms, normalized_angles):
    features = window(elapsed_ms, normalized_angles)
    vector = model.predict_proba([list(features.values())])[0]
    i = int(vector.argmax())
    return {"direction": direction, "predicted_class": str(model.classes_[i]),
            "confidence": float(vector[i]), **features}


def predict(refs, traces):
    model = build_model(refs)
    predictions = []
    for trace in traces:
        angles = normalize(trace["direction"], trace["angle_deg"])
        predictions.append(evaluate(model, trace["direction"], trace["elapsed_ms"], angles))
    return predictions
