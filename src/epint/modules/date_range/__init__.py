# -*- coding: utf-8 -*-
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Uzun tarih aralıkları ve sayfalı cevaplar.

EPİAŞ servislerinin çoğu startDate/endDate alır (iki gün de dahil) ama servise
özgü bir sınırı aşan aralığı ``(BUS)SEF1117 Verilen tarihler tanımlanmış
aralıktan (3 MONTH) fazla olamaz!`` hatasıyla reddeder. Sınır swagger'da yazmaz;
bu hatadan öğrenilir, süreç boyunca hatırlanır ve aralık servisin kabul ettiği
pencerelere bölünür.

Liste cevapları sayfa sayfa gelir (``page.total``); ``all_pages`` hepsini çeker.
"""

import calendar
import datetime as _dt
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..datetime import DateTimeUtils

Limit = Tuple[int, str]  # (3, "MONTH")

RANGE_LIMIT_CODE = "SEF1117"
_RANGE_LIMIT = re.compile(r"\((\d+)\s*(DAY|WEEK|MONTH|YEAR)S?\)", re.I)

MAX_WINDOWS = 40
MAX_PAGES = 200

# (kategori, servis) -> öğrenilen sınır
_limits: Dict[Tuple[str, str], Limit] = {}


def known_limit(category: str, service: str) -> Optional[Limit]:
    return _limits.get((category, service))


def remember_limit(category: str, service: str, limit: Limit) -> None:
    _limits[(category, service)] = limit


def forget_limits() -> None:
    _limits.clear()


def _norm(key: str) -> str:
    return re.sub(r"[^a-z]", "", key.lower())


def range_keys(kwargs: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """kwargs içindeki başlangıç/bitiş anahtarları (startDate, start_date, ...)."""
    found = {}
    for key in kwargs:
        name = _norm(key)
        if name in ("startdate", "enddate") and name not in found:
            found[name] = key
    if len(found) == 2:
        return found["startdate"], found["enddate"]
    return None


def refused_limit(exc: BaseException) -> Optional[Limit]:
    """İstisna bir aralık sınırı reddiyse (SEF1117) o sınır, değilse None."""
    response = getattr(exc, "response", None)
    if response is None:
        return None
    try:
        errors = (response.json() or {}).get("errors") or []
    except Exception:
        return None
    for error in errors:
        if not isinstance(error, dict) or RANGE_LIMIT_CODE not in str(error.get("errorCode") or ""):
            continue
        match = _RANGE_LIMIT.search(str(error.get("errorMessage") or ""))
        if match:
            return int(match.group(1)), match.group(2).upper()
    return None


def _as_datetime(value: Any) -> Optional[_dt.datetime]:
    if isinstance(value, _dt.datetime):
        return value
    if isinstance(value, _dt.date):
        return _dt.datetime.combine(value, _dt.time.min)
    if isinstance(value, str) and value.strip():
        try:
            return DateTimeUtils.from_string(value.strip())
        except (ValueError, TypeError):
            return None
    return None


def shift(moment: _dt.datetime, n: int, unit: str) -> _dt.datetime:
    unit = unit.upper()
    if unit == "DAY":
        return moment + _dt.timedelta(days=n)
    if unit == "WEEK":
        return moment + _dt.timedelta(weeks=n)
    months = n * (12 if unit == "YEAR" else 1)
    month0 = moment.month - 1 + months
    year, month = moment.year + month0 // 12, month0 % 12 + 1
    return moment.replace(year=year, month=month, day=min(moment.day, calendar.monthrange(year, month)[1]))


def windows(start: Any, end: Any, limit: Limit) -> List[Tuple[Any, Any]]:
    """[start, end] (iki uç dahil) aralığını en fazla ``limit`` uzunlukta ardışık pencerelere böler.

    Girdi ``date`` ise pencereler ``date``, değilse ``datetime`` döner (RequestModel
    bunları servisin istediği biçime çevirir). Çözülemeyen değerlerde aralık olduğu gibi döner.
    """
    s, e = _as_datetime(start), _as_datetime(end)
    if s is None or e is None or e < s:
        return [(start, end)]
    only_date = all(isinstance(v, _dt.date) and not isinstance(v, _dt.datetime) for v in (start, end))
    midnight = all(m.time() == _dt.time.min for m in (s, e))
    step = _dt.timedelta(days=1) if midnight else _dt.timedelta(hours=1)
    out = []
    while s <= e:
        nxt = shift(s, *limit)
        last = min(nxt - step, e)
        out.append((s.date(), last.date()) if only_date else (s, last))
        s = nxt
        if len(out) > MAX_WINDOWS:
            raise ValueError(
                f"Aralık bu servisin sınırıyla ({limit[0]} {limit[1]}) {MAX_WINDOWS}'tan fazla istek gerektiriyor; "
                "daha kısa bir aralık isteyin."
            )
    return out


def all_pages(fetch: Callable[[Dict[str, Any]], Any], kwargs: Dict[str, Any], page_key: str = "page") -> Any:
    """İlk cevabı alır; ``page.total`` daha fazla satır gösteriyorsa kalan sayfaları da çekip ``items``'a ekler."""
    first = fetch(kwargs)
    if not isinstance(first, dict):
        return first
    page, items = first.get("page"), first.get("items")
    if not isinstance(page, dict) or not isinstance(items, list):
        return first
    total = page.get("total") or 0
    size = page.get("size") or len(items)
    number = page.get("number") or 1
    rows, requests = list(items), 1
    while len(rows) < total and size and requests < MAX_PAGES:
        number += 1
        more = fetch({**kwargs, page_key: {"number": number, "size": size}})
        requests += 1
        chunk = more.get("items") if isinstance(more, dict) else None
        if not chunk:
            break
        rows.extend(chunk)
    merged = dict(first)
    merged["items"] = rows
    merged["page"] = {**page, "fetched": len(rows), "complete": len(rows) >= total}
    return merged


def merge(parts: List[Tuple[Any, Any, Any]]) -> Any:
    """Pencere cevaplarını birleştirir. ``items`` uç uca eklenir; ``totals`` toplanamayabileceği
    için (ortalama, min/max) her pencerenin kendi değeri ``windows`` altında kalır."""
    if len(parts) == 1:
        return parts[0][2]
    if all(isinstance(r, dict) and isinstance(r.get("items"), list) for _, _, r in parts):
        return {
            "items": [row for _, _, r in parts for row in r["items"]],
            "windows": [
                {"startDate": s, "endDate": e, "rows": len(r["items"]),
                 **({"totals": r["totals"]} if r.get("totals") is not None else {})}
                for s, e, r in parts
            ],
        }
    return {"windows": [{"startDate": s, "endDate": e, "result": r} for s, e, r in parts]}


__all__ = [
    "known_limit", "remember_limit", "forget_limits", "range_keys", "refused_limit",
    "shift", "windows", "all_pages", "merge", "MAX_WINDOWS", "MAX_PAGES",
]
