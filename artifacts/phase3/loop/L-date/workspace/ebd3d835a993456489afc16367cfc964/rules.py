def date(value):
    day, month, year = value.split('/')
    return f'{year}-{month:02d}-{day:02d}'
