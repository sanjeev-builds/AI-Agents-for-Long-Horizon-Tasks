def dedupe(labels):
    return sorted(set(map(str.lower, labels)))
