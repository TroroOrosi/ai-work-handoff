from fee import fee


def test_child():
    assert fee(5, False) == 0


def test_student():
    assert fee(17, False) == 300


def test_adult():
    assert fee(18, False) == 800


def test_member_adult():
    assert fee(40, True) == 600
