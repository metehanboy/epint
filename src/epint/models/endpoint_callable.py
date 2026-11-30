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

import logging
from typing import Dict, Any

import epint
from ..modules.authentication.auth_manager import Authentication
from ..modules.http_client import get_shared_client
from ..modules.error_handler import ErrorHandler
from ..modules import date_range
from ..modules.search.find_closest import dict_key_search
from ..modules.repr_formatter.endpoint_repr import format_endpoint_repr
from .request_model import RequestModel
from .response_model import ResponseModel


logger = logging.getLogger(__name__)


class Endpoint:
    """Endpoint model'ini wrap eden callable sınıf"""

    def __init__(self, category: str, name: str, data: Dict[str, Any]):
        self._category = category
        self._name = name
        self._data = data
        # Paylaşılan/kalıcı client: her Endpoint çağrısında yeni Session açıp
        # kapatmak yerine process ömrü boyunca bağlantı yeniden kullanılır.
        self.client = get_shared_client()

    def __repr__(self) -> str:
        """Endpoint bilgilerini detaylı olarak göster"""
        return format_endpoint_repr(self._category, self._name, self._data)

    def __call__(self, **kwargs: Any) -> Dict[str, Any]:
        """Endpoint çağrıldığında çalışır.

        Dahili bayraklar (API'ye gönderilmez):
          * ``allData`` (varsayılan True): cevap sayfalıysa ``page.total``'a kadar tüm sayfalar
            çekilir. ``page`` verilirse ya da ``allData=False`` ise yalnız istenen sayfa döner.
          * ``splitRange`` (varsayılan True): startDate-endDate servisin sınırını aşarsa
            (SEF1117) aralık servisin kabul ettiği pencerelere bölünüp sonuçlar birleştirilir.
          * ``debug``: istek gönderilmez, hazırlanan RequestModel döner.
        """

        # fuzzy=False: bunlar dahili kontrol bayrakları, gerçek API parametreleriyle
        # (ör. "data") fuzzy eşleşip sessizce kwargs'tan silinmemeli.
        all_data = dict_key_search(['allData', 'all_data', 'alldata', 'all-data', 'AllData', 'ALL_DATA'], kwargs, fuzzy=False)
        split_range = dict_key_search(['splitRange', 'split_range', 'splitrange', 'split-range'], kwargs, fuzzy=False)

        debug = dict_key_search(['debug', 'Debug', 'DEBUG'], kwargs, fuzzy=False)
        if debug:
            return self._request(kwargs, debug=True)

        page_given = any(k.lower() == "page" for k in kwargs)
        follow_pages = all_data is not False and not page_given

        def run(args: Dict[str, Any]) -> Any:
            if follow_pages:
                return date_range.all_pages(self._request, args)
            return self._request(args)

        keys = date_range.range_keys(kwargs) if split_range is not False else None
        if keys is None:
            return run(kwargs)

        def chunked(limit):
            start_key, end_key = keys
            parts = []
            for s, e in date_range.windows(kwargs[start_key], kwargs[end_key], limit):
                parts.append((s, e, run({**kwargs, start_key: s, end_key: e})))
            return date_range.merge(parts)

        known = date_range.known_limit(self._category, self._name)
        try:
            return chunked(known) if known else run(kwargs)
        except Exception as e:
            found = date_range.refused_limit(e)
            if found is None or found == known:
                raise
            logger.info("%s.%s tarih aralığı sınırı %s %s: aralık bölünüyor", self._category, self._name, *found)
            date_range.remember_limit(self._category, self._name, found)
            return chunked(found)

    def _request(self, kwargs: Dict[str, Any], debug: bool = False) -> Any:
        """Tek bir HTTP isteği."""
        kwargs = dict(kwargs)

        target_service = "transparency" if "seffaflik" in self._category else "epys"
        runtime_mode = epint._mode
        auth = Authentication(epint._username, epint._password, target_service, runtime_mode)

        # RequestModel oluştur
        request_model = RequestModel(self._data, kwargs)

        if "gop" != self._category:
            request_model.headers["TGT"] = auth.get_tgt()[0]
        if not ("gop" in self._category or "seffaflik" in self._category):
            request_model.headers["ST"] = auth.get_st(request_model.st_service_url)[0]
        if "gop" in self._category:
            request_model.headers["gop-service-ticket"] = auth.get_st(request_model.st_service_url)[0]


        url = self.client.buildurl(self._data.get("host"), self._data.get("basePath"), self._data.get("path"))
        method = self._data.get("method")

        # Prepare parameters for the HTTP request, including body if exists
        request_args = {
            "headers": request_model.headers
        }
        if request_model.params:
            request_args["params"] = request_model.params
        if request_model.json is not None:
            request_args["json"] = request_model.json
        if request_model.data is not None:
            request_args["data"] = request_model.data

        if debug:
            return request_model

        # ErrorHandler oluştur
        error_handler = ErrorHandler(auth)
        try:
            response = self.client.__getattribute__(method.lower())(
                url,
                auth=auth,
                **request_args
            )
            # ResponseModel oluştur
            response_model = ResponseModel(self._data, response)
            result_data = response_model.data

            return result_data
        except Exception as e:
            # Hataları ErrorHandler ile yönet
            error_handler.handle_exception(e)

            raise


__all__ = ['Endpoint']

