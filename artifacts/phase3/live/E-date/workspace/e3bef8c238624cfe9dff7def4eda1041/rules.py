def date(value):
    day, month, year = value.split('/'); day = f'{int(day):02d}'; month = f'{int(month):02d}'
    return f'{year}-{day}-{month}'
