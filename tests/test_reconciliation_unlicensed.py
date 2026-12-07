# -*- coding: utf-8 -*-
"""EPYS Lisanssız Uzlaştırma (reconciliation-unlicensed) kategorisi.

swagger.json, EPİAŞ'ın yayımladığı teknik tanımdır:
https://epys.epias.com.tr/reconciliation-unlicensed/technical/swagger.json
"""
import epint
from epint.models.request_model import RequestModel


def _endpoints():
    epint.load_category("reconciliation-unlicensed")
    return epint.get_endpoints("reconciliation-unlicensed")


def test_category_is_listed_and_aliased():
    assert "reconciliation-unlicensed" in epint.list_categories()
    assert epint.CATEGORY_ALIASES["unlicensed"] == "reconciliation-unlicensed"
    assert epint.CATEGORY_ALIASES["lisanssiz"] == "reconciliation-unlicensed"


def test_endpoints_load_with_epys_base_path():
    eps = _endpoints()
    assert len(eps) >= 200
    paths = {e["path"] for e in eps.values()}
    assert "/v1/luytop-report/list" in paths
    assert "/v1/facility-group/list-facility-production-details" in paths
    assert all(e["basePath"] == "/reconciliation-unlicensed/" for e in eps.values())


def test_request_goes_to_epys_host():
    ep = next(e for e in _endpoints().values() if e["path"] == "/v1/luytop-report/list")
    rm = RequestModel(ep, {"period": "2026-10-01T00:00:00+03:00"})
    assert ep["host"] == "https://epys.epias.com.tr"
    assert rm.st_service_url == "https://epys.epias.com.tr"
