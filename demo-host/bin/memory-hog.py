import sys
import time

megabytes = int(sys.argv[1])
duration = int(sys.argv[2])
payload = bytearray(megabytes * 1024 * 1024)

for index in range(0, len(payload), 4096):
    payload[index] = 1

print(f"allocated_mb={megabytes}", flush=True)
time.sleep(duration)
