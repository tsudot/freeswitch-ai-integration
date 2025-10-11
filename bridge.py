"""
Basic FreeSWITCH ESL bridge - catch inbound calls and log them
"""
from ESL import ESLconnection
import time

def main():
    conn = ESLconnection("127.0.0.1", "8021", "ClueCon")
    conn.events("plain", "ALL")
    print("listening for calls...")

    while True:
        event = conn.recvEvent()
        if not event:
            time.sleep(0.05)
            continue
        name = event.getHeader("Event-Name")
        uuid = event.getHeader("Unique-ID")
        if name == "CHANNEL_ANSWER":
            print(f"inbound call: {uuid}")

if __name__ == "__main__":
    main()
