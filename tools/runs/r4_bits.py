"""Option -> (descriptor mode string, fraction of columns at the high tier, fraction non-skipped)."""
def fracs(o):
    if o == "I4": return "INT4 dense", 1.0, 1.0
    if o == "I8": return "INT8 dense", 1.0, 1.0
    B = float(o[1:])
    if o[0] == "S": return "{4,skip}", B / 4, B / 4
    r = {3.0: .05, 3.5: .1, 4.0: .15, 5.0: .3, 6.0: .5}[B]; f = B / (4 + 4 * r)
    return "{8,4,skip}", r * f, f
