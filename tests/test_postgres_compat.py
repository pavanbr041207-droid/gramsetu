from datetime import datetime, timezone, timedelta
from app.models.entities import DateTime


def test_aware_datetime_is_stored_as_naive_utc():
    t = DateTime()
    ist = timezone(timedelta(hours=5, minutes=30))
    out = t.process_bind_param(datetime(2026, 12, 12, 12, 0, tzinfo=ist), None)
    assert out == datetime(2026, 12, 12, 6, 30) and out.tzinfo is None
    assert t.process_bind_param(datetime(2026, 12, 12, 1, 2, tzinfo=timezone.utc), None) == datetime(2026, 12, 12, 1, 2)


def test_naive_and_none_pass_through():
    t = DateTime()
    assert t.process_bind_param(None, None) is None
    n = datetime(2026, 1, 1, 5, 5)
    assert t.process_bind_param(n, None) == n
