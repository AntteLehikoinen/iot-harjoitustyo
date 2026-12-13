# IoT-harjoitustyö: omakotitalon lämmitysdata Azureen

**Ryhmä:** Ryhmä 8
**Tekijä:** Antte

IoT-ratkaisu, jossa edge-laite kerää omakotitalon lämmitykseen liittyvät anturitiedot (huonelämmöt, kosteudet, ulkolämpö, pörssisähkön hinta ja lämmityksen tila) ja lähettää ne Azure IoT Hubiin. Laite puskuroi mittaukset paikalliseen SQLite-tietokantaan, joten tietoliikennekatkon aikana dataa ei katoa: kertyneet mittaukset lähetetään perässä, kun yhteys palaa.

Edge-laitteena toimii Raspberry Pi:tä vastaava Ubuntu Server 24.04 -virtuaalikone, jossa ajetaan kaksi laiteinstanssia (`talo1` ja `talo2`). Sähkön hinta haetaan porssisahko.net-rajapinnasta, muut anturiarvot ovat simuloituja.

## Toteutuksen tila

- [x] Anturitiedon lukeminen (useita antureita, osin simuloitu)
- [x] Paikallinen tallennus tietoliikennekatkojen varalle (SQLite-puskuri)
- [x] Tiedon välittäminen pilveen (Azure IoT Hub, laitekohtainen tunnistautuminen)
- [ ] Pilvipalvelun tallennus, arkisto, rajapinta ja käyttöliittymä (suunniteltu, ks. `Docs/kokonaisarkkitehtuuri.pdf`)

## Hakemistorakenne

```
Docs/
  kokonaisarkkitehtuuri.pdf    Koko järjestelmän arkkitehtuurikuvaus
  raspberry_arkkitehtuuri.pdf  IoT-laitteen arkkitehtuurikuvaus
src/
  device/                      Edge-laitteen sovellus
    main.py                    Käynnistää keruu- ja lähetyssäikeen
    sensors.py                 Anturit: sähkön hinta ja talon simulaatio
    buffer.py                  SQLite-puskuri
    sender.py                  Lähetys IoT Hubiin
    config-talo1.yaml          Laitteen talo1 asetukset
    config-talo2.yaml          Laitteen talo2 asetukset
    edge@.service              systemd-palvelu
    requirements.txt           Python-kirjastot
  service/                     Pilvipalvelun koodi (arvosanat 3–5)
  common/                      Yhteiset määrittelyt, esim. viestimuoto
```

## Edge-laitteen asennus ja ajo

Vaatimukset: Ubuntu 24.04 (tai Raspberry Pi OS), Python 3 ja laite rekisteröitynä Azure IoT Hubiin.

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r src/device/requirements.txt
```

Luo tiedosto `src/device/.env` ja lisää siihen laitteiden yhteysmerkkijonot IoT Hubista:

```
TALO1_CONNECTION_STRING="HostName=<hub>.azure-devices.net;DeviceId=talo1;SharedAccessKey=..."
TALO2_CONNECTION_STRING="HostName=<hub>.azure-devices.net;DeviceId=talo2;SharedAccessKey=..."
```

`.env` ei ole versionhallinnassa, koska se sisältää laitteiden salaiset avaimet.

Ajo käsin:

```bash
cd src/device
../../venv/bin/python main.py config-talo1.yaml
```

Ajo taustapalveluna (polut tiedostossa `edge@.service` olettavat, että repo on kansiossa `/home/antte/edge`):

```bash
sudo cp src/device/edge@.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now edge@talo1 edge@talo2
journalctl -u edge@talo1 -f
```
