def shipping(total, area):
    """送料を返す。"""
    if total >= 5000:
        return 0
    return 600
