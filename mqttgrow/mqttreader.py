import logging
import time
from types import SimpleNamespace
import paho.mqtt.enums as enums
import paho.mqtt.client as mqtt 


# logging stuff
loglevel = logging.INFO
logging.basicConfig(format="%(levelname)s:%(asctime)s:%(lineno)d:%(message)s", level=loglevel)
LOGGER = logging.getLogger()

TOPICS = [
    "temperature", "humidity", "waterlevel", "moisture", "light-on", "light-mode", "heater-on", "heater-mode", 
    "fan-on", "fan-mode", "humidifier-on", "humidifier-mode", "exhaustairfan-on", "exhaustairfan-mode", "pump1-on", 
    "pump2-on", "pump1-mode", "pump2-mode"]

QOS = 0
TOPIC = [(f"growcontrol/{key}", QOS) for key in TOPICS]
BROKER_ADDRESS = "127.0.0.1" 
#BROKER_ADDRESS = "localhost" 
#BROKER_ADDRESS = "192.168.178.152" 
PORT = 1883 


def on_connect(client, userdata, flags, rc, properties): 
    LOGGER.info(f"Connected to MQTT Broker {BROKER_ADDRESS}") 
    client.subscribe(TOPIC) 


def on_message(client, userdata, message): 
    t = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    msg = str(message.payload.decode("utf-8")) 
    source, key = message.topic.split("/")
    LOGGER.info(f"{t}: {source}|{key} -> {msg}")


def write_database():
    print(f"connecting to {BROKER_ADDRESS}:{PORT}")
    client = mqtt.Client(enums.CallbackAPIVersion(2), userdata=SimpleNamespace()) 
    client.on_connect = on_connect 
    client.on_message = on_message 
    client.connect(BROKER_ADDRESS, PORT) 
    client.loop_forever()


if __name__ == '__main__':
    write_database()
