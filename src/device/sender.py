"""Lähetys Azure IoT Hubiin. Palauttaa True vain, kun IoT Hub on kuitannut viestin."""
import concurrent.futures
import json
import logging
import threading
from datetime import datetime, timezone

from azure.iot.device import IoTHubDeviceClient, Message

log = logging.getLogger("sender")


class Sender:
    def __init__(self, connection_string, device_id, timeout_seconds=30):
        self.connection_string = connection_string
        self.device_id = device_id
        self.timeout = timeout_seconds
        self.client = None
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)

    def _get_client(self):
        if self.client is None:
            # Uudelleenyritykset hoidetaan itse, joten SDK:n oma retry pois päältä.
            self.client = IoTHubDeviceClient.create_from_connection_string(
                self.connection_string, connection_retry=False, keep_alive=30)
            self.client.connect()
            log.info("Yhdistetty IoT Hubiin")
        return self.client

    def _reset(self):
        """Heittää rikkinäisen yhteyden pois. Seuraava lähetys luo uuden."""
        old, self.client = self.client, None
        # Jumiin jäänyt säie jätetään taakse ja otetaan uusi käyttöön.
        self.pool.shutdown(wait=False)
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        if old is not None:
            threading.Thread(target=self._safe_shutdown, args=(old,), daemon=True).start()

    @staticmethod
    def _safe_shutdown(client):
        try:
            client.shutdown()
        except Exception:
            pass

    def send(self, seq, ts, data):
        body = {"deviceId": self.device_id, "seq": seq, "ts": ts, "sensors": data}
        msg = Message(json.dumps(body))
        msg.content_type = "application/json"
        msg.content_encoding = "utf-8"
        msg.message_id = f"{self.device_id}-{seq}"
        measured = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        age = (datetime.now(timezone.utc) - measured).total_seconds()
        msg.custom_properties["buffered"] = "true" if age > 120 else "false"

        def do_send():
            self._get_client().send_message(msg)

        future = self.pool.submit(do_send)
        try:
            future.result(timeout=self.timeout)
            log.info("Lähetetty #%d (%s)%s", seq, ts, " [puskurista]" if age > 120 else "")
            return True
        except concurrent.futures.TimeoutError:
            log.warning("Lähetys #%d aikakatkaistiin %d s jälkeen", seq, self.timeout)
        except Exception as e:
            log.warning("Lähetys #%d epäonnistui: %s", seq, type(e).__name__)
        self._reset()
        return False