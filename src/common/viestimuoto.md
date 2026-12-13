# Viestimuoto: edge-laite → IoT Hub

Laite lähettää yhden JSON-viestin jokaista mittauskierrosta kohden.

```json
{
  "deviceId": "talo1",
  "seq": 1523,
  "ts": "2026-11-29T08:30:00Z",
  "sensors": {
    "outdoor_temp": -6.1,
    "spot_price": 12.35,
    "olohuone_temp": 21.4,
    "olohuone_hum": 38.2,
    "makuuhuone_temp": 19.8,
    "makuuhuone_hum": 41.0,
    "kylpyhuone_temp": 22.1,
    "kylpyhuone_hum": 47.5,
    "heating_on": 1
  }
}
```

| Kenttä | Tyyppi | Kuvaus |
| --- | --- | --- |
| `deviceId` | merkkijono | Laitteen tunnus IoT Hubissa |
| `seq` | kokonaisluku | Laitekohtainen juokseva numero, jolla aukottomuuden voi tarkistaa |
| `ts` | ISO 8601, UTC | Mittausaika (ei lähetysaika) |
| `sensors.outdoor_temp` | °C | Ulkolämpötila |
| `sensors.spot_price` | snt/kWh tai `null` | Pörssisähkön hinta, `null` jos hintaa ei saatu |
| `sensors.<huone>_temp` | °C | Huoneen lämpötila |
| `sensors.<huone>_hum` | % | Huoneen suhteellinen kosteus |
| `sensors.heating_on` | 0 / 1 | Onko lämmitys päällä jossain huoneessa |

## Viestin ominaisuudet

| Ominaisuus | Arvo | Kuvaus |
| --- | --- | --- |
| `contentType` | `application/json` | Tarvitaan, jotta IoT Hubin reititys käsittelee rungon JSONina |
| `contentEncoding` | `utf-8` | Sama syy |
| `message_id` | esim. `talo1-1523` | Yksilöivä tunniste tuplaviestien tunnistamiseen |
| `buffered` | `true` / `false` | `true`, jos mittaus on yli 2 minuuttia vanha eli lähetetty puskurista |
