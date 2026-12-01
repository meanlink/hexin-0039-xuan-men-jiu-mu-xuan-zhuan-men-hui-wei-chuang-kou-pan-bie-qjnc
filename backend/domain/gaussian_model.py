from sklearn.naive_bayes import GaussianNB

from domain.curve_features import window
from domain.return_traces import normalize


def predict(refs, traces):
    design = [list(window(row["elapsed_ms"], row["angle_deg"]).values()) for row in refs]
    targets = [row["observed_class"] for row in refs]
    model = GaussianNB(var_smoothing=1e-7).fit(design, targets)
    measured = [
        window(trace["elapsed_ms"], normalize(trace["direction"], trace["angle_deg"])) for trace in traces
    ]
    probabilities = model.predict_proba([list(features.values()) for features in measured])
    predictions = []
    for trace, vector, features in zip(traces, probabilities, measured, strict=True):
        i = int(vector.argmax())
        predictions.append({"direction": trace["direction"], "predicted_class": str(model.classes_[i]),
                            "confidence": float(vector[i]), **features})
    return predictions
