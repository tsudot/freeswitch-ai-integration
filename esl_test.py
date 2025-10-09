"""
Quick ESL connection test.
Make sure FreeSWITCH ESL is enabled in event_socket.conf.xml first.
"""
from ESL import ESLconnection

conn = ESLconnection("127.0.0.1", "8021", "ClueCon")
if conn.connected():
    print("ESL connected!")
    result = conn.api("show channels")
    print(result.getBody())
else:
    print("failed to connect - check freeswitch is running and ESL port is open")
