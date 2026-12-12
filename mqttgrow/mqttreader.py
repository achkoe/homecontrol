"""MQTT reader for growcontrol"""
import logging
import json
import time
import argparse
from types import SimpleNamespace
import paho.mqtt.enums as enums
import paho.mqtt.client as mqtt 


# logging stuff
loglevel = logging.INFO
logging.basicConfig(format="%(levelname)s:%(asctime)s:%(lineno)d:%(message)s", level=loglevel)
LOGGER = logging.getLogger()

QOS = 0
TOPIC = [("growcontrol", QOS)]
BROKER_ADDRESS = "127.0.0.1" 
PORT = 1883 

INTERVAL = 60   # seconds


def on_connect(client, userdata, flags, rc, properties): 
    LOGGER.info(f"Connected to MQTT Broker {BROKER_ADDRESS}") 
    client.subscribe(TOPIC) 


def on_message(client, userdata, message): 
    t = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    received = json.loads(message.payload.decode("utf-8"))
    received["temperature"] = float(received["temperature"])
    received["humidity"] = float(received["humidity"])
    LOGGER.info(f"{t} -> {received}")

    if userdata.previous is None:
        userdata.previous = received

    current_time = time.time()
    if current_time - userdata.lasttime > INTERVAL:
        LOGGER.critical(f"write database 1")
        userdata.previous = received
        userdata.lasttime = current_time
        return

    for key, delta in [("temperature", 0.1), ("humidity", 1.0)]:
        if abs(received[key] - userdata.previous[key]) >= delta:
            LOGGER.critical(f"write database 2")
            userdata.previous = received
            return

    for key in received:
        if key.endswith("-on"):
            if received[key] != userdata.previous[key]:
                LOGGER.critical(f"write database 3")
                userdata.previous = received
                return


def write_database():
    print(f"connecting to {BROKER_ADDRESS}:{PORT}")
    client = mqtt.Client(enums.CallbackAPIVersion(2), userdata=SimpleNamespace(lasttime=0, previous=None)) 
    client.on_connect = on_connect 
    client.on_message = on_message 
    client.connect(BROKER_ADDRESS, PORT) 
    client.loop_forever()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-n", "--number", type=int, default=0, action="store", help="show last number of items, default %(default)i (means all)")
    parser.add_argument("--write", action="store_true", help="receive data and write to database")
    parser.add_argument("--read", action="store_true", help="read database")
    parser.add_argument("--create", action="store_true", help="create database")
    args = parser.parse_args()

    if args.write:
        write_database()
    elif args.read:
        pass
    elif args.create:
        pass
