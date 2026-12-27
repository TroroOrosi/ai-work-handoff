def order(stock, item, n):
    if stock[item] <= 0:
        return "在庫切れ"
    stock[item] -= n
    return "受付"
