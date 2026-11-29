"""Anturit: pörssisähkön hinta (oikea data) ja talon simuloidut mittaukset."""
import logging
import math
import random
import time
from datetime import datetime, timezone

import requests

log = logging.getLogger("sensors")


class PriceSensor:
    """Hakee pörssisähkön hinnan (c/kWh) rajapinnasta ja pitää sen välimuistissa."""

    def __init__(self, url):
        self.url = url
        self.prices = []          # lista: (alkuaika, loppuaika, hinta)
        self.last_fetch = 0       # viimeisin onnistunut haku
        self.last_try = 0         # viimeisin hakuyritys
        self.last_price = None

    def _fetch(self):
        self.last_try = time.time()
        response = requests.get(self.url, timeout=10)
        response.raise_for_status()
        prices = []
        for p in response.json()["prices"]:
            start = datetime.fromisoformat(p["startDate"].replace("Z", "+00:00"))
            end = datetime.fromisoformat(p["endDate"].replace("Z", "+00:00"))
            prices.append((start, end, float(p["price"])))
        self.prices = prices
        self.last_fetch = time.time()
        log.info("Sähkön hinnat haettu (%d hintajaksoa)", len(prices))

    def _find(self, now):
        for start, end, price in self.prices:
            if start <= now < end:
                return price
        return None

    def read(self):
        now = datetime.now(timezone.utc)
        need_fetch = time.time() - self.last_fetch > 3600 or self._find(now) is None
        # Katkon aikana yritetään hakea korkeintaan 5 minuutin välein.
        if need_fetch and time.time() - self.last_try > 300:
            try:
                self._fetch()
            except Exception as e:
                log.warning("Hinnan haku epäonnistui: %s", e)
        price = self._find(now)
        if price is not None:
            self.last_price = price
        # Jos uutta hintaa ei saatu, käytetään viimeisintä tunnettua (tai None).
        return self.last_price if price is None else price


class HouseSimulator:
    """Simuloi omakotitalon huoneiden lämpötilat ja kosteudet sekä ulkolämmön.

    Lämmitys sammuu, kun sähkö on kalliimpaa kuin price_limit, paitsi jos huone
    jäähtyy yli 2 astetta alle tavoitelämmön (mukavuusraja).
    """

    def __init__(self, rooms, target_temp, price_limit):
        self.target = target_temp
        self.price_limit = price_limit
        self.rooms = {
            name: {"temp": target_temp + random.uniform(-1, 1),
                   "hum": random.uniform(30, 45)}
            for name in rooms
        }

    def outdoor_temp(self):
        now = datetime.now()
        hour = now.hour + now.minute / 60
        # Vuorokausikäyrä: kylmintä aamuyöllä, lämpimintä iltapäivällä.
        value = -5 + 4 * math.sin((hour - 9) / 24 * 2 * math.pi)
        return round(value + random.uniform(-0.3, 0.3), 1)

    def read(self, price, interval_seconds):
        minutes = interval_seconds / 60
        outdoor = self.outdoor_temp()
        expensive = price is not None and price > self.price_limit
        values = {"outdoor_temp": outdoor, "spot_price": price}
        heating_any = False

        for name, room in self.rooms.items():
            too_cold = room["temp"] < self.target - 2
            heating = room["temp"] < self.target and (not expensive or too_cold)
            heating_any = heating_any or heating
            # Lämpöä karkaa ulos sitä nopeammin, mitä kylmempää ulkona on.
            loss = 0.002 * (room["temp"] - outdoor) * minutes
            gain = 0.1 * minutes if heating else 0
            room["temp"] += gain - loss + random.uniform(-0.05, 0.05)
            room["hum"] = min(60, max(20, room["hum"] + random.uniform(-0.5, 0.5)))
            values[f"{name}_temp"] = round(room["temp"], 2)
            values[f"{name}_hum"] = round(room["hum"], 1)

        values["heating_on"] = 1 if heating_any else 0
        return values