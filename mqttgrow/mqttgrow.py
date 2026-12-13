"""MQTT reader for growcontrol"""
import logging
import json
import time
import argparse
import sqlite3
import pathlib
import datetime
from types import SimpleNamespace
import paho.mqtt.enums as enums
import paho.mqtt.client as mqtt 


# logging stuff
loglevel = logging.INFO
logging.basicConfig(format="%(levelname)s:%(asctime)s:%(lineno)d:%(message)s", level=loglevel)
LOGGER = logging.getLogger()


DBMAP = {
    'temperature': dict(dbvalue=float, dbtype="REAL"),
    'humidity': dict(dbvalue=float, dbtype="REAL"),
    'waterlevel': dict(dbvalue=None),
    'moisture': dict(dbvalue=None),
    'light-on': dict(dbvalue=bool, dbtype="INTEGER"),
    'light-mode': dict(dbvalue=None),
    'heater-on': dict(dbvalue=bool, dbtype="INTEGER"),
    'heater-mode': dict(dbvalue=None),
    'fan-on': dict(dbvalue=bool, dbtype="INTEGER"),
    'fan-mode': dict(dbvalue=None),
    'humidifier-on': dict(dbvalue=bool, dbtype="INTEGER"),
    'humidifier-mode': dict(dbvalue=None),
    'exhaustairfan-on': dict(dbvalue=bool, dbtype="INTEGER"),
    'exhaustairfan-mode': dict(dbvalue=None),
    'pump1-on': dict(dbvalue=None),
    'pump2-on': dict(dbvalue=None),
    'pump1-mode': dict(dbvalue=None),
    'pump2-mode': dict(dbvalue=None),
}
DBFIELDS = dict(((key.replace("-", "_"), DBMAP[key]["dbtype"]) for key in DBMAP if DBMAP[key]["dbvalue"] is not None))
DBFIELDS["time"] = "REAL"
DBVALUES = ", ".join(f":{key}" for key in DBFIELDS)
DBNAME = "growcontrol.db"
DBPATH = pathlib.Path().joinpath("/", "opt", "growcontrol", DBNAME)
TABLENAME = "growcontrol"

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
    # LOGGER.info(f"{t} -> {received}")

    if userdata.previous is None:
        userdata.previous = received

    current_time = time.time()
    if current_time - userdata.lasttime > INTERVAL:
        write_values(received)
        userdata.previous = received
        userdata.lasttime = current_time
        return

    for key, delta in [("temperature", 0.1), ("humidity", 1.0)]:
        if abs(received[key] - userdata.previous[key]) >= delta:
            write_values(received)
            userdata.previous = received
            return

    for key in received:
        if key.endswith("-on"):
            if received[key] != userdata.previous[key]:
                write_values(received)
                userdata.previous = received
                return


def write_values(values):
    t = time.time()
    wmap = dict(((key.replace("-", "_"), values[key]) for key in DBMAP if DBMAP[key]["dbvalue"] is not None))
    wmap["time"] = t
    connection = sqlite3.connect(DBPATH, detect_types=sqlite3.PARSE_DECLTYPES)
    cursor = connection.cursor()
    cursor.execute(f"INSERT OR IGNORE INTO {TABLENAME} VALUES ({DBVALUES})", wmap)
    connection.commit()
    LOGGER.critical(f"db <- {wmap}")


def write_database():
    print(f"connecting to {BROKER_ADDRESS}:{PORT}")
    client = mqtt.Client(enums.CallbackAPIVersion(2), userdata=SimpleNamespace(lasttime=0, previous=None)) 
    client.on_connect = on_connect 
    client.on_message = on_message 
    client.connect(BROKER_ADDRESS, PORT) 
    client.loop_forever()


def create_database():
    connection = sqlite3.connect(DBPATH, detect_types=sqlite3.PARSE_DECLTYPES)
    cursor = connection.cursor()
    s = ",".join(f"{key} {DBFIELDS[key]}" for key in DBFIELDS)    
    cursor.execute(f"CREATE TABLE IF NOT EXISTS {TABLENAME} ({s})")
    s = ",".join(DBFIELDS)
    # avoid writing duplicate items
    cursor.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS uniquedata ON {TABLENAME} ({s})")
    # create trigger to delete items older than 1 week
    cursor.execute(f"""CREATE TRIGGER IF NOT EXISTS deletelastweek AFTER INSERT ON {TABLENAME}
                   BEGIN
                   DELETE FROM {TABLENAME} WHERE (julianday('now') - julianday(time, 'unixepoch')) > 7;
                   END
                   """)
    connection.commit()


def read_database(args):

    def dict_factory(cursor, row):
        fields = [column[0] for column in cursor.description]
        return {key: value for key, value in zip(fields, row)}

    connection = sqlite3.connect(DBPATH, detect_types=sqlite3.PARSE_DECLTYPES)
    connection.row_factory = dict_factory
    cursor = connection.cursor()
    
    cursor.execute(f"SELECT * FROM {TABLENAME} ORDER BY time DESC")
    while True:
        item = cursor.fetchone()
        if item is None:
            break
        item["time"] = datetime.datetime.fromtimestamp(item["time"])
        print("|".join(f"{key}={item[key]}" for key in DBFIELDS))
        args.number -= 1
        if args.number == 0:
            break
    


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-n", "--number", type=int, default=0, action="store", dest="number", help="show last number of items, default %(default)i (means all)")
    parser.add_argument("--write", action="store_true", help="receive data and write to database")
    parser.add_argument("--read", action="store_true", help="read database")
    parser.add_argument("--create", action="store_true", help="create database")
    args = parser.parse_args()

    if args.write:
        write_database()
    elif args.read:
        read_database(args)
    elif args.create:
        create_database()
