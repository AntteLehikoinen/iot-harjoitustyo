"""Edge-sovellus: keruusilmukka kirjoittaa SQLiteen, lähetyssilmukka lähettää sieltä pilveen."""
import logging
import os
import signal
import sys
import threading
import time
from datetime import datetime, timezone

import yaml
from dotenv import load_dotenv

from buffer import Buffer
from sender import Sender
from sensors import HouseSimulator, PriceSensor

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)-7s %(name)-8s %(message)s")
logging.getLogger("azure").setLevel(logging.WARNING)  # SDK:n omat lokit hiljaisemmiksi
log = logging.getLogger("main")


def collector_loop(cfg, buf, stop):
    """Mittaa ja tallentaa paikallisesti. Ei koskaan odota verkkoa."""
    interval = cfg["interval_seconds"]
    price_sensor = PriceSensor(cfg["price_url"])
    house = HouseSimulator(cfg["rooms"], cfg["target_temp"], cfg["price_limit_cents"])
    while not stop.is_set():
        started = time.time()
        try:
            price = price_sensor.read()
            data = house.read(price, interval)
            ts = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
            seq = buf.add(ts, data)
            log.info("Mittaus #%d tallennettu: %s", seq, data)
        except Exception:
            log.exception("Mittaus epäonnistui")
        stop.wait(max(1, interval - (time.time() - started)))


def sender_loop(buf, sender, stop):
    """Lähettää puskurin vanhimmasta alkaen. Virheen jälkeen odottaa yhä pidempään."""
    backoff = 5
    last_cleanup = 0
    while not stop.is_set():
        rows = buf.unsent(50)
        if not rows:
            stop.wait(5)
            continue
        for seq, ts, data in rows:
            if stop.is_set():
                break
            if sender.send(seq, ts, data):
                buf.mark_sent(seq)
                backoff = 5
                time.sleep(0.1)
            else:
                log.warning("Ei yhteyttä. Puskurissa %d lähettämätöntä. Uusi yritys %d s päästä.",
                            buf.count_unsent(), backoff)
                stop.wait(backoff)
                backoff = min(backoff * 2, 60)
                break
        if time.time() - last_cleanup > 24 * 3600:
            buf.cleanup()
            last_cleanup = time.time()


def main():
    config_path = sys.argv[1] if len(sys.argv) > 1 else "config.yaml"
    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    load_dotenv()
    connection_string = os.environ.get(cfg["connection_string_env"])
    if not connection_string:
        sys.exit(f"Ympäristömuuttuja {cfg['connection_string_env']} puuttuu .env-tiedostosta")

    buf = Buffer(cfg["db_path"])
    sender = Sender(connection_string, cfg["device_id"], cfg["send_timeout_seconds"])
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())

    log.info("Käynnistetään laite %s, puskurissa %d lähettämätöntä",
             cfg["device_id"], buf.count_unsent())
    threads = [
        threading.Thread(target=collector_loop, args=(cfg, buf, stop), name="collector"),
        threading.Thread(target=sender_loop, args=(buf, sender, stop), name="sender"),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    log.info("Pysäytetty")
    os._exit(0)  # ei jäädä odottamaan mahdollisesti jumittunutta verkkosäiettä


if __name__ == "__main__":
    main()