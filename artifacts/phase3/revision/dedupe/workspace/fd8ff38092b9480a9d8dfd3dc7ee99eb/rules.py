def dedupe(labels):
    return sorted({label.strip().lower() for label in labels if label.strip()})
