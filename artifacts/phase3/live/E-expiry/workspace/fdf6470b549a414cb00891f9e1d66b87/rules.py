def expiry(now, expires):
    return expires is None or now <= expires
