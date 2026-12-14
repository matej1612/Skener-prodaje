"""
Scan Bridge za "Skener prodaje"
--------------------------------
Pokreni ovaj program na istom Windows racunaru na koji je spojen USB skener
i na kojem radi tvoj kasa-program.

Sta radi:
- Prisluskuje sve tipke na racunaru (globalno, bez obzira koji prozor je aktivan),
  ali NE blokira i NE mijenja nista - tvoj kasa-program i dalje normalno prima
  skeniranje kao i do sada.
- Prepoznaje kada je niz tipki stigao od skenera (brzina unosa), izdvoji barkod
  i posalje ga web aplikaciji "Skener prodaje" preko lokalne WebSocket veze,
  tako da se artikal odmah pojavi i u toj aplikaciji - bez da je ikad fokusiras.

Instalacija (jednom):
    pip install keyboard websockets

Pokretanje:
    python scan_bridge.py

Ostavi ovaj prozor otvoren u pozadini dok radis. Ako zelis da se pokrece
automatski sa racunarom, stavi precicu na ovu komandu u Windows "Startup" folder
(Win+R pa upisi: shell:startup).

Napomena: na nekim racunarima je potrebno pokrenuti ovaj skript kao
Administrator da bi globalno prisluskivanje tipki radilo ispravno
(desni klik na cmd/PowerShell -> "Run as administrator").
"""

import asyncio
import json
import queue
import threading
import time

import keyboard
import websockets

PORT = 8765

# Koliko brzo (u ms prosjecno po znaku) tipke moraju stizati da bismo ih
# smatrali skeniranjem, a ne rucnim kucanjem.
FAST_AVG_MS = 45
# Koliko ms tisine zatvara "paket" znakova (ako skener ne salje Enter).
IDLE_MS = 80
# Minimalna duzina barkoda da bismo ga uopce uzeli u obzir.
MIN_LEN = 4

_lock = threading.Lock()
_buf_chars = []
_buf_times = []
_timer = None
scan_queue = queue.Queue()


def _char_for(event):
    name = event.name
    if name is None:
        return None
    if len(name) == 1:
        return name
    mapping = {"space": " "}
    return mapping.get(name)


def _flush():
    global _buf_chars, _buf_times
    with _lock:
        chars = _buf_chars[:]
        times = _buf_times[:]
        _buf_chars = []
        _buf_times = []

    code = "".join(chars).strip()
    if len(code) < MIN_LEN:
        return

    if len(times) >= 2:
        gaps = [times[i] - times[i - 1] for i in range(1, len(times))]
        avg_gap = sum(gaps) / len(gaps)
        if avg_gap > FAST_AVG_MS:
            return  # presporo - vjerovatno rucno kucanje, ignorisi

    print(f"[scan] {code}")
    scan_queue.put(code)


def _reset_timer():
    global _timer
    if _timer:
        _timer.cancel()
    _timer = threading.Timer(IDLE_MS / 1000.0, _flush)
    _timer.daemon = True
    _timer.start()


def _on_key(event):
    if event.event_type != "down":
        return

    if event.name == "enter":
        if _timer:
            _timer.cancel()
        _flush()
        return

    ch = _char_for(event)
    if ch is None:
        return

    now = time.time() * 1000.0
    with _lock:
        _buf_chars.append(ch)
        _buf_times.append(now)
    _reset_timer()


def start_keyboard_listener():
    # suppress=False (zadano) znaci da se tipke i dalje normalno prosljeđuju
    # dalje - kasa-program nastavlja raditi kao i prije.
    keyboard.hook(_on_key)


clients = set()


async def handler(websocket):
    clients.add(websocket)
    print("Web aplikacija povezana.")
    try:
        async for _ in websocket:
            pass
    finally:
        clients.discard(websocket)
        print("Web aplikacija odspojena.")


async def broadcaster():
    loop = asyncio.get_event_loop()
    while True:
        code = await loop.run_in_executor(None, scan_queue.get)
        if clients:
            msg = json.dumps({"code": code})
            await asyncio.gather(
                *[c.send(msg) for c in list(clients)], return_exceptions=True
            )


async def main():
    start_keyboard_listener()
    async with websockets.serve(handler, "127.0.0.1", PORT):
        print(f"Scan bridge radi na ws://127.0.0.1:{PORT}")
        print("Ne zatvaraj ovaj prozor. Otvori web aplikaciju u browseru.")
        await broadcaster()


if __name__ == "__main__":
    asyncio.run(main())
