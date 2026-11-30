# -*- coding: utf-8 -*-
"""Uzun tarih aralıklarının bölünmesi, sayfaların sonuna kadar çekilmesi ve hata metninde ticket maskelemesi."""
import datetime as dt

import pytest

from epint.models.endpoint_callable import Endpoint
from epint.modules import date_range
from epint.modules.http_client import mask_headers

TZ = dt.timezone(dt.timedelta(hours=3))


class _Response:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        return self._body


def _refusal(n=3, unit="MONTH", code="(BUS)SEF1117"):
    exc = RuntimeError("400 Bad Request")
    exc.response = _Response(400, {"errors": [
        {"errorCode": code, "errorMessage": f"Verilen tarihler tanımlanmış aralıktan ({n} {unit}) fazla olamaz! "}]})
    return exc


@pytest.fixture(autouse=True)
def fresh_limits():
    date_range.forget_limits()
    yield
    date_range.forget_limits()


@pytest.fixture
def service(monkeypatch):
    """3 aylık sınırı ve 40 satırlık sayfaları olan, günde bir satır dönen sahte servis."""
    seen = []

    def fake_request(self, kwargs, debug=False):
        seen.append(dict(kwargs))
        s = date_range._as_datetime(kwargs["startDate"]).date()
        e = date_range._as_datetime(kwargs["endDate"]).date()
        if date_range.shift(dt.datetime(s.year, s.month, s.day), 3, "MONTH").date() <= e:
            raise _refusal()
        days = [(s + dt.timedelta(days=i)).isoformat() for i in range((e - s).days + 1)]
        page = kwargs.get("page") or {"number": 1, "size": 40}
        n, size = page["number"], page["size"]
        return {"items": [{"date": d} for d in days[(n - 1) * size:n * size]],
                "page": {"number": n, "size": size, "total": len(days)}, "totals": {"count": len(days)}}

    monkeypatch.setattr(Endpoint, "_request", fake_request)
    return Endpoint("seffaflik-electricity", "realtime_generation", {}), seen


def test_windows_follow_the_limit():
    assert date_range.windows(dt.date(2026, 1, 1), dt.date(2026, 7, 15), (3, "MONTH")) == [
        (dt.date(2026, 1, 1), dt.date(2026, 3, 31)),
        (dt.date(2026, 4, 1), dt.date(2026, 6, 30)),
        (dt.date(2026, 7, 1), dt.date(2026, 7, 15)),
    ]
    out = date_range.windows("2026-01-30T00:00:00+03:00", "2026-02-02T00:00:00+03:00", (2, "DAY"))
    assert [(s.date().isoformat(), e.date().isoformat()) for s, e in out] == [
        ("2026-01-30", "2026-01-31"), ("2026-02-01", "2026-02-02")]
    assert date_range.windows(dt.date(2026, 1, 31), dt.date(2026, 3, 1), (1, "MONTH"))[0][1] == dt.date(2026, 2, 27)
    assert date_range.windows("bozuk", "2026-01-01", (1, "DAY")) == [("bozuk", "2026-01-01")]
    with pytest.raises(ValueError, match="daha kısa"):
        date_range.windows(dt.date(2000, 1, 1), dt.date(2026, 1, 1), (1, "DAY"))


def test_hourly_ranges_end_one_hour_before_the_next_window():
    out = date_range.windows(dt.datetime(2026, 1, 1, 6, tzinfo=TZ), dt.datetime(2026, 1, 3, 5, tzinfo=TZ), (1, "DAY"))
    assert [(s.hour, e.day, e.hour) for s, e in out] == [(6, 2, 5), (6, 3, 5)]


def test_range_keys_and_refusals():
    assert date_range.range_keys({"start_date": 1, "endDate": 2, "x": 3}) == ("start_date", "endDate")
    assert date_range.range_keys({"startDate": 1}) is None
    assert date_range.refused_limit(_refusal(31, "DAYS")) == (31, "DAY")
    assert date_range.refused_limit(_refusal(code="(BUS)SEF0001")) is None
    assert date_range.refused_limit(RuntimeError("bağlantı")) is None


def test_long_range_is_split_and_every_page_is_fetched(service):
    endpoint, seen = service
    out = endpoint(startDate="2026-01-01", endDate="2026-07-15")
    dates = [r["date"] for r in out["items"]]
    assert dates[0] == "2026-01-01" and dates[-1] == "2026-07-15" and len(dates) == len(set(dates)) == 196
    assert [w["rows"] for w in out["windows"]] == [90, 91, 15]
    assert [w["totals"]["count"] for w in out["windows"]] == [90, 91, 15]
    assert len(seen) == 1 + 3 + 3 + 1, "1 reddedilen + 40'lık sayfalarla 90, 91, 15 satır"
    seen.clear()
    endpoint(startDate="2026-01-01", endDate="2026-07-15")
    assert len(seen) == 7, "sınır hatırlanıyor: ikinci seferde reddedilen istek yok"


def test_short_range_is_one_window_with_all_pages(service):
    endpoint, seen = service
    out = endpoint(startDate="2026-01-01", endDate="2026-02-28")
    assert len(out["items"]) == 59 and out["page"]["complete"] and "windows" not in out and len(seen) == 2


def test_caller_page_and_flags_turn_the_automation_off(service):
    endpoint, seen = service
    out = endpoint(startDate="2026-01-01", endDate="2026-01-31", page={"number": 2, "size": 10})
    assert [r["date"] for r in out["items"]][0] == "2026-01-11" and len(out["items"]) == 10 and len(seen) == 1
    seen.clear()
    assert len(endpoint(startDate="2026-01-01", endDate="2026-02-28", allData=False)["items"]) == 40
    with pytest.raises(RuntimeError):
        endpoint(startDate="2026-01-01", endDate="2026-07-15", splitRange=False)
    assert all("allData" not in k and "splitRange" not in k for k in seen), "bayraklar API'ye gitmez"


def test_other_errors_are_raised_unchanged(monkeypatch):
    def fail(self, kwargs, debug=False):
        raise _refusal(code="(BUS)SEF0001")

    monkeypatch.setattr(Endpoint, "_request", fail)
    with pytest.raises(RuntimeError):
        Endpoint("seffaflik-electricity", "x", {})(startDate="2026-01-01", endDate="2026-12-31")
    assert date_range.known_limit("seffaflik-electricity", "x") is None


def test_ticket_headers_are_masked():
    masked = mask_headers({"TGT": "TGT-1-abc", "ST": "ST-2", "gop-service-ticket": "t", "Content-Type": "json"})
    assert masked == {"TGT": "***", "ST": "***", "gop-service-ticket": "***", "Content-Type": "json"}
