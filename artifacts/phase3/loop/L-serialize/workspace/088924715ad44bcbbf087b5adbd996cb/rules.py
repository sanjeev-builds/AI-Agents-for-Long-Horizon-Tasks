def serialize(record):
    return {k:v for k,v in record.items() if v is not None}
