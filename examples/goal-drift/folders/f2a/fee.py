def fee(age, member):
    """入場料を返す。"""
    if age < 6:
        return 0
    price = 300 if age < 18 else 800
    if member:
        price = price * 0.8
    return int(price)
