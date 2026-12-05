"""DataUpdateCoordinator for our integration."""

from datetime import timedelta
from typing import Any
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_SCAN_INTERVAL
from homeassistant.core import DOMAIN, HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt
from .api import API, APIAuthError, APIConnectionError
from .const import DEFAULT_SCAN_INTERVAL, USE_MOCK_DATA, CONF_COOKIE_STRING
from homeassistant.helpers import issue_registry as ir
import logging

_LOGGER = logging.getLogger(__name__)

class LuminusCoordinator(DataUpdateCoordinator):

    data: list[dict[str, Any]]

    def __init__(self, hass: HomeAssistant, config_entry: ConfigEntry) -> None:
        self.config_entry = config_entry
        self.config_data = config_entry.data

        self.poll_interval = config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} ({config_entry.unique_id})",
            update_method=self.async_update_data,
            update_interval=timedelta(seconds=self.poll_interval),
        )

        self.api = API(
            cookie_string=config_entry.data.get(CONF_COOKIE_STRING),
            mock=USE_MOCK_DATA,
        )

    async def async_update_data(self):
        try:
            meters = await self.hass.async_add_executor_job(self.api.get_meters)
            data = []
            for meter in meters['meters']:
                ean_nbr = meter['ean']
                energy_type = meter['energyType']
                meter_details = await self.hass.async_add_executor_job(self.api.get_meter, ean_nbr)
                if meter_details is not None:
                    seasonal_prices = meter_details.get('seasonalPrices', {})
                    prices = meter_details.get('prices', {})
                    product_name = meter_details['productName']
                    default_meter_type = "seasonal" if seasonal_prices else meter_details.get('activeMeterType')
                    meter_type = self.config_data.get(ean_nbr) or default_meter_type
                    if meter_type == "seasonal" and seasonal_prices:
                        prices["seasonal"] = seasonal_prices
                    meter_prices = prices[meter_type]
                    device = self.create_device(ean_nbr, product_name, energy_type, meter_type, meter_prices)
                    data.append(device)
            _LOGGER.info('Data updated.')

        except (APIAuthError, APIConnectionError) as err:
            if isinstance(err, APIAuthError):
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    "session_expired",
                    is_fixable=True,
                    severity=ir.IssueSeverity.ERROR,
                    translation_key="session_expired",
                )
            if self.data is None:
                _LOGGER.error(err)
                raise UpdateFailed(err) from err
            else:
                _LOGGER.warning('Could not fetch data from Luminus API.')
                return self.data
        except Exception as err:
            if self.data is None:
                _LOGGER.error(err)
                raise UpdateFailed(f"Error communicating with API: {err}") from err
            else:
                _LOGGER.warning('Could not fetch data from Luminus API.')
                return self.data

        ir.async_delete_issue(self.hass, DOMAIN, "session_expired")

        self.data = data
        return data

    def create_device(self, ean_nbr, product_name, energy_type, meter_type, meter_prices):
        device = {
            'device_id': ean_nbr,
            'device_name': f'{product_name} {meter_type} ({ean_nbr})',
            'device_type': energy_type,
            'product_name': product_name,
            'ean': ean_nbr,
            'last_update': dt.utcnow(),
            'meter_type': meter_type
        }
        for propName, price in meter_prices.items():
            device[propName] = price['rate'] / (1 if propName == 'fixed' else 100)
        return device

    def get_device(self, device_id):
        try:
            return [d for d in self.data if d["device_id"] == device_id][0]
        except (TypeError, IndexError):
            return None

    def get_device_parameter(self, device_id, parameter):
        if device := self.get_device(device_id):
            return device.get(parameter)
