from core.trading.guards import over_daily_loss, too_many_positions


def test_over_daily_loss():
    assert not over_daily_loss(balance=10000, equity=9800, max_daily_loss_eur=250)
    assert over_daily_loss(balance=10000, equity=9700, max_daily_loss_eur=250)


def test_too_many_positions():
    assert not too_many_positions(4, 5)
    assert too_many_positions(5, 5)
