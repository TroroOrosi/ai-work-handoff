from ship import shipping


def test_small():
    assert shipping(1000, "本州") == 600


def test_free():
    assert shipping(5000, "本州") == 0


def test_hokkaido():
    assert shipping(1000, "北海道") == 1200
