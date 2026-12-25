def valid(rows):
    return all(len(x)==3 and x[0] in ('sale','refund') and x[1]>=0 and x[2]>0 for x in rows)
