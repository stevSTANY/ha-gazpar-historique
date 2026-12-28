# Gazpar historique (gas history) for Home Assistant

**[Version française](README.md)**

<img src="custom_components/gazpar_historique/brand/icon.png" width="96" alt="">

Complements the [Gazpar](https://github.com/ssenart/home-assistant-gazpar) integration for French gas meters: keeps the full history of the meter, stores it in the statistics and calculates the cost.

**Personal, unofficial project. It is not made, supported or approved by GRDF, by the CRE or by the author of the Gazpar integration.**

## What you get

- consumption for the last day, 7 and 30 days, the month, the year and 12 months, in kWh and m³;
- comparison with last year, forecast for the year, record day;
- meter index, conversion coefficient and type of reading;
- cost in euros, with an automatic price or one you enter yourself;
- the history in the statistics, ready for the Energy dashboard.

GRDF publishes readings one or more days late: this is not live data.

## Installation

1. First install the [Gazpar](https://github.com/ssenart/home-assistant-gazpar) integration and add it. Your GRDF account and PCE number go on **its** setup page.
2. In the Marketplace (formerly HACS), menu ⋮ → **Custom repositories**, paste `https://github.com/stevSTANY/ha-gazpar-historique`, type **Integration**, download **Gazpar historique**, then restart. Or copy the `custom_components/gazpar_historique` folder by hand into the `custom_components` folder of your configuration.
3. Go to **Settings → Devices & services → Add integration** and search for **Gazpar historique**.

Home Assistant 2026.3 or later is required.

## Setup page

| Setting | What it is for |
| --- | --- |
| Follow the official gas price | Reads the reference price of the CRE, the French energy regulator, once a day |
| Your use of gas | "Cooking or hot water" or "Heating": the official price is not the same |
| Discount per kWh, excluding VAT | The discount of your contract compared with the reference price, otherwise 0 |

The **Configure** button lets you change everything later. For a fixed-price contract, turn off the automatic price and enter your own price per kWh and monthly subscription, both including tax.

## Privacy

- This integration does not ask for or store any login. It never connects to GRDF: it reads what Gazpar has already downloaded.
- It only downloads the public price file from cre.fr, and sends nothing about you.
- The history of readings stays in your Home Assistant.

## Legal notice

- "Gazpar" and "GRDF" are mentioned only to say what the integration works with. These names belong to their owners. No logo is reused: the icon was drawn for this project.
- Prices: public file "prix repère de vente de gaz" from the [Commission de régulation de l'énergie](https://www.cre.fr). It is not copied into this repository.
- The cost is an estimate. Only the bills from your supplier are authoritative.
- No code from the Gazpar integration (MIT licence, Stéphane Senart) is reused here.
- The code is under the MIT licence, without warranty (see [LICENSE](LICENSE)).

## Tests

```
python tests/run_calc.py
python tests/run_cre.py OPEN_DATA_GRDF.xlsx
pip install pytest-homeassistant-custom-component && pytest
```
