def date(value):
    day, month, year = value.split('/')
    return f'{year}-{day}-{month}'
