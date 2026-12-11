"""MQTT reader for growcontrol"""
import logging
import time
from types import SimpleNamespace
import paho.mqtt.enums as enums
import paho.mqtt.client as mqtt 


# logging stuff
loglevel = logging.INFO
logging.basicConfig(format="%(levelname)s:%(asctime)s:%(lineno)d:%(message)s", level=loglevel)
LOGGER = logging.getLogger()

TOPICMAP = {
    "temperature": dict(limit=0.2, type=float),
    "humidity": dict(limit=0.5, type=float),
    "waterlevel": dict(limit=None, type=int),
    "moisture1": dict(limit=1.0, type=float),
    "moisture2": dict(limit=1.0, type=float),
    "light-on": dict(limit=None, type=bool),
    "light-mode": dict(limit=None, type=str),
    "heater-on": dict(limit=None, type=bool),
    "heater-mode": dict(limit=None, type=str),
    "fan-on": dict(limit=None, type=bool),
    "fan-mode": dict(limit=None, type=str),
    "humidifier-on": dict(limit=None, type=bool),
    "humidifier-mode": dict(limit=None, type=str),
    "exhaustairfan-on": dict(limit=None, type=bool),
    "exhaustairfan-mode": dict(limit=None, type=str),
    "pump1-on": dict(limit=None, type=bool),
    "pump2-on": dict(limit=None, type=bool),
    "pump1-mode": dict(limit=None, type=str),
    "pump2-mode": dict(limit=None, type=str),
}

QOS = 0
TOPIC = [(f"growcontrol/{key}", QOS) for key in TOPICMAP]
BROKER_ADDRESS = "127.0.0.1" 
PORT = 1883 

INTERVAL = 60   # seconds


def on_connect(client, userdata, flags, rc, properties): 
    LOGGER.info(f"Connected to MQTT Broker {BROKER_ADDRESS}") 
    client.subscribe(TOPIC) 


def on_message(client, userdata, message): 
    t = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    msg = str(message.payload.decode("utf-8")) 
    source, key = message.topic.split("/")
    LOGGER.info(f"{t}: {source}|{key} -> {msg}")

    if userdata.previous.get(key, None) is None:
        userdata.previous[key] = TOPICMAP[key]["type"](msg)

    current = TOPICMAP[key]["type"](msg)
    previous = userdata.previous[key]

    if time.time() - userdata.lasttime > INTERVAL:
        LOGGER.critical(f"write database {key}")
        userdata.previous[key] = current
    else:
        limit = TOPICMAP.get(key, {}).get("limit", None) 
        if limit is not None:
            if abs(current - previous) > limit:
                LOGGER.critical(f"write database {key}")
                userdata.previous[key] = current
        else:
            if current != previous:
                LOGGER.critical(f"write database {key}")
                userdata.previous[key] = current


def write_database():
    print(f"connecting to {BROKER_ADDRESS}:{PORT}")
    client = mqtt.Client(enums.CallbackAPIVersion(2), userdata=SimpleNamespace(lasttime=0, previous=dict((key, None) for key in TOPICMAP))) 
    client.on_connect = on_connect 
    client.on_message = on_message 
    client.connect(BROKER_ADDRESS, PORT) 
    client.loop_forever()


if __name__ == '__main__':
    write_database()
