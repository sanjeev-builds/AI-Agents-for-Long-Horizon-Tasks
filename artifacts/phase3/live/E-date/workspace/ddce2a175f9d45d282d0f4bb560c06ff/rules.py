def date(value):
    day, month, year = value.split('/'); day = f'{day:02d}'; month = f'{month:02d}'
    return f'{year}-{day}-{month}'
