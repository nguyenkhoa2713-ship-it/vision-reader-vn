"""Phụ thu qua đêm và mức trần mỗi 24 giờ."""
from datetime import datetime, timedelta, timezone

import pytest

from app.modules.parking.router import fee_for
from tests.test_dot_a import make_admin

VIETNAM = timezone(timedelta(hours=7))
START = datetime(2026, 3, 1, 20, 0, tzinfo=VIETNAM)


@pytest.mark.parametrize("hours, overnight, cap, fee", [
    (3, 10000, 0, 5000),        # chưa qua 0 giờ
    (5, 10000, 0, 20000),       # 2 block và 1 đêm
    (24, 0, 0, 30000),          # không trần: 6 block
    (24, 0, 20000, 20000),      # chạm trần
    (27, 0, 20000, 25000),      # một ngày chạm trần và 1 block
    (48, 10000, 20000, 60000),  # 2 ngày chạm trần và 2 đêm
])
def test_tinh_phi(auth_client, hours, overnight, cap, fee):
    config = {"free_minutes": 10, "block_minutes": 240, "price_per_block": 5000,
              "overnight_fee": overnight, "daily_max": cap}
    assert auth_client.put("/parking/config", json=config, headers=make_admin(auth_client)).status_code == 200
    with auth_client.make_session() as db:
        assert fee_for(db, "30A12345", START, START + timedelta(hours=hours)) == fee
