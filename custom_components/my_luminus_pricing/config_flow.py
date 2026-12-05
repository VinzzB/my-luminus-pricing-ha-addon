"""Config flows for our integration."""

from __future__ import annotations
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import selector

from .utils import camel_to_snake_case
from .api import API, APIAuthError, APIConnectionError
from .const import DOMAIN, USE_MOCK_DATA, CONF_COOKIE_STRING
import logging
import voluptuous as vol

_LOGGER = logging.getLogger(__name__)

STEP_COOKIES_SCHEMA = vol.Schema({
    vol.Required(CONF_COOKIE_STRING): str,
})


class LuminusConfigFlow(ConfigFlow, domain=DOMAIN):

    VERSION = 1
    MINOR_VERSION = 2

    def __init__(self):
        self._api: API = None
        self._title: str = "Luminus"
        self._input_data: dict = {}
        self._reconfigure_flow: bool = False

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self.async_step_cookies(user_input)

    async def async_step_cookies(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                api = API(
                    cookie_string=user_input.get(CONF_COOKIE_STRING, "").strip(),
                    mock=USE_MOCK_DATA,
                )
                valid = await self.hass.async_add_executor_job(api.validate)
                if not valid:
                    errors["base"] = "invalid_auth"
                else:
                    self._api = api
                    self._input_data = {
                        CONF_COOKIE_STRING: user_input.get(CONF_COOKIE_STRING, "").strip(),
                    }
                    return await self.async_step_settings()
            except APIAuthError:
                errors["base"] = "invalid_auth"
            except APIConnectionError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error")
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="cookies",
            data_schema=STEP_COOKIES_SCHEMA,
            description_placeholders={},
            errors=errors,
        )

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            for meter in self.meters:
                ean_nbr = meter['ean']
                option = user_input[ean_nbr]
                user_input[ean_nbr] = meter['meter_types'][option]

            if self._reconfigure_flow:
                config_entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
                self._reconfigure_flow = False
                return self.async_update_reload_and_abort(
                    config_entry,
                    unique_id=config_entry.unique_id,
                    data={**config_entry.data, **self._input_data, **user_input},
                    reason="reconfigure_successful",
                )
            else:
                self._input_data.update(user_input)
                await self.async_set_unique_id(self._title)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(title=self._title, data=self._input_data)

        dynamic_fields = {}
        meters = await self.hass.async_add_executor_job(self._api.get_meters)
        self.meters = meters['meters']
        for meter in meters['meters']:
            ean_nbr = meter['ean']
            meter_details = await self.hass.async_add_executor_job(self._api.get_meter, ean_nbr)
            seasonal_prices = meter_details.get('seasonalPrices', {})
            prices = meter_details.get('prices', {})
            if seasonal_prices:
                prices["seasonal"] = seasonal_prices
            default_type = self._input_data.get(ean_nbr) or ('seasonal' if seasonal_prices else meter_details.get('activeMeterType'))
            meter_types = {camel_to_snake_case(mt): mt for mt in prices.keys()}
            meter['meter_types'] = meter_types
            dynamic_fields[vol.Required(ean_nbr, default=camel_to_snake_case(default_type))] = selector({
                "select": {
                    "options": list(meter_types.keys()),
                    "mode": "dropdown",
                    "sort": True,
                    "translation_key": "meter_type_selector"
                }
            })

        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(dynamic_fields),
            errors=errors,
            last_step=True,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        self._reconfigure_flow = True
        config_entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        self._input_data = dict(config_entry.data)
        return await self.async_step_cookies()


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(HomeAssistantError):
    """Error to indicate there is invalid auth."""
