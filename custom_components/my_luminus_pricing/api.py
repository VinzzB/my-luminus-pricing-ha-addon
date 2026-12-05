"""API & mock data"""

import logging
import requests
from copy import deepcopy
from typing import Any
from .const import HTTP_TIMEOUT, RELEVANT_COOKIES

_LOGGER = logging.getLogger(__name__)

API_BASE = "https://www.luminus.be/myluminus/api"

CONF_COOKIE_STRING = "cookie_string"


MOCK_EAN_ELECTRICITY = "000000000123456789"
MOCK_EAN_GAS = "123456789000000000"
MOCK_EAN_SEASONAL_ELECTRICITY = "000000000987654321"

MOCK_DATA_METERS = {
    'meters': [{
            'ean': MOCK_EAN_ELECTRICITY,
            'energyType': 'Electricity',
            'sources': [{'sourceProvider': 'SAP'}, {'sourceProvider': 'BasicMonitoring', 'status': 'Eligible'}]
        },{
            'ean': MOCK_EAN_SEASONAL_ELECTRICITY,
            'energyType': 'Electricity (Seasonal)',
            'sources': [{'sourceProvider': 'SAP'}, {'sourceProvider': 'BasicMonitoring', 'status': 'NonEligible'}]
        }, {
            'ean': MOCK_EAN_GAS,
            'energyType': 'Gas',
            'sources': [{'sourceProvider': 'SAP'}, {'sourceProvider': 'BasicMonitoring', 'status': 'Eligible'}]
        }
    ]
}

MOCK_DATA = {
    MOCK_EAN_ELECTRICITY: {
        "productName":"Luminus Elektriciteit",
        "disclaimer":"De vermelde prijzen en eventuele promoties zijn incl. 6% BTW.",
        "activeMeterType":"dual",
        "prices":{
            "single":{"fixed":{"rate":25},"single":{"rate":9.31},"injectionSingle":{"rate":2.62}},
            "dual":{"fixed":{"rate":25},"dualDay":{"rate":10.93},"dualNight":{"rate":7.99},"injectionDualDay":{"rate":3.6},"injectionDualNight":{"rate":1.12}},
        },"promotionsContent":[]
    },
    MOCK_EAN_SEASONAL_ELECTRICITY: {
        "productName": "Luminus SmartFlex",
        "disclaimer": "...",
        "activeMeterType": "dual",
        "seasonalPrices": {"fixed":{"rate":65},"peak":{"rate":13.66},"offPeak":{"rate":11.73},"superOffPeak":{"rate":6.12}},
        "promotionsContent": [],
    },
    MOCK_EAN_GAS: {
        "productName":"Luminus Gas",
        "disclaimer":"De vermelde prijzen en eventuele promoties zijn incl. 6% BTW.",
        "activeMeterType":"single",
        "prices":{"single":{"fixed":{"rate":20},"single":{"rate":4.4}}},"promotionsContent":[]
    }
}

defHeaders = {
    'Accept': 'application/json',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:140.0) Gecko/20100101 Firefox/140.0',
}


def parse_cookie_string(cookie_string: str) -> dict:
    """Parse a browser cookie string into a dict, keeping only relevant cookies."""
    cookies = {}
    for part in cookie_string.split(';'):
        part = part.strip()
        if '=' in part:
            name, _, value = part.partition('=')
            name = name.strip()
            if name in RELEVANT_COOKIES:
                cookies[name] = value.strip()
    return cookies


class API:

    def __init__(self, cookie_string: str = None, mock: bool = False) -> None:
        self.cookie_string = cookie_string or ""
        self.mock = mock
        self.mock_data = deepcopy(MOCK_DATA)
        self.mock_data_meters = deepcopy(MOCK_DATA_METERS)
        self._session = requests.Session()
        self._session.headers.update(defHeaders)
        for name, value in parse_cookie_string(self.cookie_string).items():
            self._session.cookies.set(name, value, domain='www.luminus.be', path='/')

    def validate(self) -> bool:
        """Check if the session cookies are valid."""
        if self.mock:
            return True
        r = self._session.get(
            API_BASE + '/meter-readings/available-sources',
            timeout=HTTP_TIMEOUT,
            allow_redirects=False
        )
        return r.status_code == 200

    def get_meters(self) -> list[dict[str, Any]]:
        if self.mock:
            return self.mock_data_meters
        return self.get_data(API_BASE + '/meter-readings/available-sources')

    def get_meter(self, ean: str) -> list[dict[str, Any]]:
        if self.mock:
            return self.mock_data[ean]
        return self.get_data(API_BASE + f"/price-information/{ean}")

    def get_data(self, url: str) -> list[dict[str, Any]]:
        try:
            r = self._session.get(url, timeout=HTTP_TIMEOUT, allow_redirects=False)
            if r.status_code in (requests.codes.unauthorized, requests.codes.forbidden, requests.codes.found):
                raise APIAuthError("Session expired. Please reconfigure the integration.")
            if r.status_code != requests.codes.ok:
                _LOGGER.warning("Luminus response error %s %s", r.status_code, url)
                raise APIConnectionError("Error connecting to api: " + str(r.status_code))
            return r.json()
        except (APIAuthError, APIConnectionError):
            raise
        except requests.exceptions.ConnectTimeout as err:
            raise APIConnectionError("Timeout connecting to api") from err
        except Exception as err:
            raise APIConnectionError(str(err)) from err

    # Legacy - kept for coordinator compatibility
    def login(self):
        if self.mock:
            return
        if not self.validate():
            raise APIAuthError("Session expired. Please reconfigure the integration.")


class APIAuthError(Exception):
    """Exception class for auth error."""


class APIConnectionError(Exception):
    """Exception class for connection error."""
