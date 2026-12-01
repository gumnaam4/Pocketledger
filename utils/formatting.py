def paise_to_rupees(paise: int) -> float:
    return paise / 100


def rupees_to_paise(rupees: float) -> int:
    return int(round(float(rupees) * 100))


def format_inr(paise: int) -> str:
    whole, fraction = divmod(abs(int(paise)), 100)
    s = str(whole)
    if len(s) > 3:
        last3 = s[-3:]
        rest = s[:-3]
        rest = ",".join([rest[max(i - 2, 0): i] for i in range(len(rest), 0, -2)][::-1])
        s = rest + "," + last3
    sign = "-" if paise < 0 else ""
    return f"{sign}₹{s}.{fraction:02d}"
