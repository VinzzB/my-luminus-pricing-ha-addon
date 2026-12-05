# My Luminus - Pricing (Unofficial add-on)
- Get gas and electricity pricing from your active contracts in My Luminus (only for variable or fixed rates).
- Adds a HA device for each EAN meter.
- Daily data refresh.
- Calculate energy consumption costs in your HA energy dashboards.

## Disclaimer
This library is provided without any warranty or support by Luminus. I do not take responsibility for any problems it may cause in all cases. Use it at your own risk.

## Authentication
This integration uses **session cookies** instead of username/password to avoid captcha issues on the Luminus login page.

### How to get your session cookies
1. Open https://www.luminus.be/myluminus/nl in your browser and log in.
2. Open the browser developer tools (F12) → Application → Cookies → https://www.luminus.be
3. Right-click → **Copy all as header string**, or manually copy the cookie string and paste it during setup.

The integration extracts the relevant cookies (`Luminus-Session`, `__session__0`, `__session__1`) from the pasted string.

### Session expiry
When your session expires, a repair issue will appear in Home Assistant. Click **Reconfigure** on the integration to paste fresh cookies.

## Installation
Using HACS "Custom Repositories":
1. Add this repository as a custom repository in HACS (https://hacs.xyz/docs/faq/custom_repositories/)
2. Install My Luminus Pricing
3. Restart HA
4. Add "My Luminus - Pricing" integration in UI.
5. Paste your browser cookie string.
6. Assign EAN devices to areas.

Manual:
1. Unpack files to HA /homeassistant/ folder
2. Restart HA
3. Add "My Luminus - Pricing" integration in UI.
4. Paste your browser cookie string.
5. Assign EAN devices to areas.

## Configure energy cost in Energy dashboard settings
Configure your grid consumption and bind the costs of consumed energy with one of the exposed Luminus pricing entities.
