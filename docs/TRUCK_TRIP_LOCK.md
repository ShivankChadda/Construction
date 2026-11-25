# Truck Trip Lock: design and build guide

A truck in your fleet can only be started for a trip the system has released. The system releases a trip only when the client has paid, or the client's credit is still within limits. The truck then counts its own kilometres against what was paid for, and everything it does is reported.

This guide goes from idea to a fleet running it: what to build, how to build each part, how to install it on a truck, and the order to do it in.

Contents

1. [Where I'd change your plan](#1-where-id-change-your-plan)
2. [How a trip works](#2-how-a-trip-works)
3. [Rules the system enforces](#3-rules-the-system-enforces)
4. [The device](#4-the-device)
5. [Firmware](#5-firmware)
6. [The trip token (exact format)](#6-the-trip-token-exact-format)
7. [Server software](#7-server-software)
8. [Installing it on a truck](#8-installing-it-on-a-truck)
9. [Rollout plan, team and budget](#9-rollout-plan-team-and-budget)
10. [Running it](#10-running-it)
11. [Risks](#11-risks)
12. [What I need from you](#12-what-i-need-from-you)

---

## 1. Where I'd change your plan

Your core idea is sound: no payment, no start. Four parts of it would leak or break in practice.

**1.1 Don't build the tracking hardware first.**
I disagree because GPS tracking, a remote immobiliser output, tamper alerts and fuel-sensor inputs already come in off-the-shelf vehicle trackers sold in India for roughly ₹5,000–9,000. Automotive electronics that survive 24 V spikes, 70 °C cabins, salt air and island roads take months and several hardware revisions to get right. Here's what I'd do instead: put 2–3 off-the-shelf trackers on trucks this month, wire their immobiliser output to the starter, and build the software around them. Build your own device only for the part nobody sells, the **offline QR check**, and only if the pilot shows that trucks often start where there's no data. The risk in your approach is spending 4–6 months and several lakh on hardware while the leakage continues, and finding out afterwards that the biggest leak was diesel, not trips.

**1.2 Don't make QR the only way to release a truck.**
I disagree because a QR-only design means every trip needs a slip handed to the driver, and a paid truck sits idle whenever the slip can't reach him. On an island with weak data that will happen. The first time it costs a client, someone will ask you for a "temporary" bypass, and it will become permanent. Here's what I'd do instead: one signed **trip token**, delivered three ways:

- over mobile data straight to the device (driver does nothing; the light turns green within a minute of payment)
- by SMS to the device's own SIM (works on 2G)
- as a QR code on the driver's WhatsApp or a printed slip, scanned at the truck (works with no network at all)

The device checks the token's signature itself, so all three are equally safe. QR stays, as the path that always works.

**1.3 Gating the start is not enough.**
I disagree because the gate only stops *unpaid* trips. A *paid* 30 km trip can still become a 30 km trip plus a cash side job, or the driver can leave the engine running and never need a second start. Here's what I'd do instead: every token carries a **km budget** and a **time window**. The device counts km and detects a running engine from the alternator voltage, even if the ignition wire was bypassed. It warns the driver at 80% and 100%, records every km over budget, and reports it. After each trip the system compares planned and actual km and charges the difference to the driver or the client. The risk in gate-only is that you stop the obvious leak and train drivers into the subtle one.

**1.4 Don't demand advance payment from everyone.**
I disagree because government contractors and the large builders who pay late will rarely prepay; insist on it and they go to a competitor. Here's what I'd do instead: three client categories (advance only, wallet, credit with a limit). The system stops releasing trucks the moment a client crosses their limit or has an invoice overdue, and only you or your father can override it, each override logged with a reason. The real fix for the credit problem is that **the system says no, not you**. That removes the awkward conversation that lets credit pile up. The risk in all-prepaid is losing your best-paying large clients, while the bad payers you actually needed to stop are easy to stop with limits.

**One rule is not negotiable: the device must never be able to stop a running engine.** It only controls the starter. Cutting fuel or ECU power on a loaded tipper on a ghat road or a ferry ramp is how people die. This is enforced by the wiring (section 4.5), not by software that could have a bug.

---

## 2. How a trip works

```mermaid
flowchart LR
  C[Client asks<br/>for a truck] --> D[Dispatcher books it<br/>on WhatsApp]
  D --> Q[Priced from<br/>route table × rate card]
  Q --> K{Client type}
  K -->|advance| P[UPI payment link<br/>to client]
  K -->|wallet| W{Balance<br/>enough?}
  K -->|credit| L{Within limit,<br/>nothing overdue?}
  W -->|yes| T
  L -->|yes| T
  W -->|no| O
  L -->|no| O[Owner asked<br/>haan / no]
  O -->|haan, logged| T
  P -->|gateway confirms| T[Signed trip token<br/>Truck 07 · 30 km · today]
  T --> X1[to device<br/>over data]
  T --> X2[to device<br/>by SMS]
  T --> X3[QR to driver's WhatsApp<br/>+ printed slip]
  X1 & X2 & X3 --> U[Trip Lock turns green<br/>starter enabled]
  U --> R[Counts km, warns at<br/>80% and 100%, logs everything]
  R --> E[Trip ends:<br/>next start locked]
  E --> Z[Reconciled: planned vs actual km,<br/>invoice in Zoho, driver score]
```

A worked example:

1. Ravi Constructions calls for a tipper from the quarry to Kamorta jetty and back.
2. The dispatcher sends the bot: `book 07 ravi quarry-jetty`.
3. The route table says quarry → jetty is 15 km, so 30 km round trip. The rate card gives the price. The bot replies with the quote and the client's status ("Ravi: credit, ₹1,20,000 of ₹2,00,000 used, nothing overdue").
4. Ravi is a credit client within limit, so the trip is released straight away. (An advance client gets a UPI payment link on WhatsApp instead, and the trip is released when the payment gateway confirms, not when someone says it was paid.)
5. The server signs a token: Truck 07, 30 km + 3 km grace, valid today 7 am–7 pm, trip T-1042.
6. The device in Truck 07 picks it up over data and turns green. If it's offline, the driver opens the QR on WhatsApp (or the printed slip) and holds it to the scanner on the dashboard.
7. The driver starts the truck. The device counts km only while the engine runs, so a truck on a ship isn't charged for the voyage.
8. At 24 km the cab buzzer warns; at 30 km the owner gets an alert; past 33 km every km is marked as over budget.
9. Back in the base yard with the ignition off, the trip closes. The next start needs a new token.
10. The system posts the invoice to Zoho Books, compares 30 km planned with what was driven, and adds the trip to the driver's scorecard.

---

## 3. Rules the system enforces

### 3.1 Release rules (server)

A trip token is signed only when one of these is true:

| Client category | Released when | Who can override |
|---|---|---|
| **Advance** (new and walk-in clients) | The payment gateway's webhook confirms payment for this booking | Owner only |
| **Wallet** (regular small clients who keep a deposit) | Wallet balance ≥ trip price; the price is held on release | Owner only |
| **Credit** (proven large clients) | Outstanding + this trip ≤ credit limit **and** no invoice older than their credit days (e.g. 45) | Owner only |

- Nobody else can release a truck. Staff can book trips; they can't approve them.
- Every override needs a reason and appears in the evening report.
- **Cash** is the hole in this. If you must take cash, it's recorded as a payment only when the owner confirms it, and the daily cash total has to match the bank deposit. Push every client to UPI.

### 3.2 On-truck rules (device)

| Rule | Default |
|---|---|
| Starter enabled only with a valid token for *this* truck | always |
| Token valid only inside its time window | max 24 h; usually one working day |
| Each token works once (can't be reused next week) | device remembers recent trip IDs |
| km counted only while the engine is running | so ferry crossings don't count |
| Warning in cab | 80% and 100% of budget |
| Grace | 10% or 3 km, whichever is more |
| Over budget | **Soft** (default): starts still allowed until the window ends, every extra km logged and reported. **Hard**: no new start after budget + grace. Use soft for the first months so no truck is stranded at a client's site. |
| Trip ends (next start locked) | ignition off **and** any of: back in base yard after leaving it, time window over, closed from the office, or (hard policy) over budget |
| Emergency release | owner-only token, short window (e.g. 3 h, 20 km), always reported |

### 3.3 Safety rule (wiring)

The device switches only the **starter request line**. If it fails, loses power or crashes mid-drive, the engine keeps running because nothing in the running circuit passes through it. If it fails while parked, the truck can't start until the sealed bypass link is used (section 4.5), and that use is recorded.

---

## 4. The device

Working name: **Trip Lock**. One sealed box behind the dashboard, a small scanner pod on top of the dashboard, a relay in the starter line.

### 4.1 What it does

- Reads a QR from paper or a phone screen.
- Checks the token's signature, truck, time window and whether it was used before, all offline.
- Energises the starter relay only while a trip is released.
- Counts km from GPS (and later from the truck's CAN bus where available).
- Detects a running engine from battery voltage, so "engine running, no trip" is caught even if someone bypasses the ignition wire.
- Detects tampering: power cut, box opened, bypass used, GPS antenna removed or jammed, truck moved with the engine off.
- Stores weeks of logs and uploads them whenever there's signal.
- Receives tokens and commands over data or SMS.

### 4.2 Block diagram

```
  Truck battery (30) ─ 3A fuse ─► reverse-polarity ─► TVS clamp ─► 80-100V buck ─► 5V ─┬─► 3.8V modem rail (≥2.5A peak, ≥1000µF)
                                                                                      ├─► 3.3V MCU, GNSS, RTC, IMU
                                                                                      └─► 5V QR scanner
                                         LiFePO4 backup cell ◄── charger (temp cut-off)

  ┌────────────────────────────── ESP32-S3 ──────────────────────────────┐
  │  UART ◄── QR scanner (dashboard pod)        UART/USB ◄──► LTE+GNSS   │
  │  I²C  ◄── RTC (time with no network)        I²C ◄── accelerometer    │
  │  ADC  ◄── supply voltage (engine running?)  GPIO ──► RGB LED, buzzer │
  │  IN   ◄── ignition (15), start-sense, box-open switch                │
  │  OUT  ──► high-side switch ──► starter relay coil                    │
  │  TWAI ◄── CAN transceiver, listen-only (optional, J1939 km/speed)    │
  └──────────────────────────────────────────────────────────────────────┘
```

### 4.3 Parts

Prices are rough 2026 planning figures in rupees, before GST. Get quotes.

| Function | Prototype (dev boards) | Production (own PCB) | Why | ₹ (production, per unit) |
|---|---|---|---|---|
| Brain | ESP32 on a LilyGO T-SIM7600G-H board | ESP32-S3-WROOM-1 (16 MB flash) | Secure boot and flash encryption keep keys safe; Bluetooth for the installer app | 400 |
| Mobile data + GPS | SIM7600G-H on the same board | SIM7600G-H module, or a cheaper LTE Cat-1 module for Indian bands (B1/B3/B5/B8/B40/B41) with 2G fallback plus a separate GNSS chip (Quectel L76K or u-blox M10) | 2G fallback and SMS matter on the islands. Check the datasheet's band list against your operator | 2,000–3,000 |
| QR scanner | GM65 or GM805 UART module | same, in a dashboard pod | Reads paper and phone screens | 1,500–2,500 |
| Power in | Ready-made 9–36 V→5 V vehicle DC-DC (3 A) + blade fuse | Fuse, reverse-polarity MOSFET, TVS (SM8S36A class), buck rated 80–100 V input (TI LMR38020 class) | 24 V trucks throw spikes well above 24 V; works on 12 V trucks too | 300–800 |
| Modem rail | the board's own | 3.8 V buck, ≥2.5 A peak, ≥1000 µF low-ESR next to the modem | 2G transmit bursts pull 2 A; without this the modem resets | incl. |
| Backup energy | none, or the board's Li-ion cell **on the bench only** | LiFePO4 cell (600–1500 mAh) with a LiFePO4 charger and temperature cut-off | Lets the box report "power cut" after the wires are pulled. Ordinary Li-ion swells and can catch fire in a 70 °C cabin | 400–800 |
| Clock | GNSS time + ESP32 internal clock | RV-3028-C7 RTC | Checks token expiry with no network and no GPS (e.g. in a shed) | 150 |
| Motion | LIS2DH12 breakout | LIS2DH12 | Towing, moved-without-engine, GPS-jamming cross-check | 100 |
| Starter relay | 24 V 40 A ISO mini relay (Uno Minda, Bosch or Hella) + sealed holder | same | Switches the start line | 300–500 |
| Relay driver | Opto-isolated relay driver module | Protected high-side switch (Infineon PROFET or ST VIPower class) | Survives a shorted relay coil | 150 |
| Inputs | PC817 opto inputs: ignition (15), start-sense, box-open switch; resistor divider for supply voltage | same, each with TVS | | 100 |
| Indicators | RGB LED + 85 dB buzzer; optional voice module with Hindi prompts ("Trip approved, 30 km") | same | Screens are unreadable in sun; not every driver reads English | 200 |
| CAN (optional) | SN65HVD230 board | TJA1051T/3 in **listen-only** mode | Exact km and speed from BS-VI trucks' J1939 bus, without being able to send on it | 150 |
| Antennas | LTE + GNSS stick antennas | Combined adhesive LTE/GNSS antenna | | 600–1,200 |
| Enclosure | IP65 ABS box + cable glands | IP65 polycarbonate box, conformal-coated PCB, sealed connector (Deutsch DT or AMP Superseal) | Salt air, dust, cabin washing | 800–1,500 |
| Harness | 1.0 mm² automotive wire, proper crimps, adhesive heat-shrink, loom | Made-up harness from a local harness shop | | 500–800 |

**Production total: roughly ₹6,000–9,000 per truck** at 20–50 units, plus ₹1,000–1,500 install kit. Prototypes on dev boards cost ₹9,000–15,000 each.

### 4.4 Power and the truck's electrical system

Most Indian tippers and heavy trucks are **24 V** (two 12 V batteries in series); light commercial vehicles are 12 V. Design for 9–36 V so one box fits both.

| Situation | What happens | Design answer |
|---|---|---|
| Engine off | 24.8–25.6 V on a healthy 24 V system | |
| Engine running | 27.5–28.8 V (alternator charging) | Above ~26.5 V for 10 s = engine running. Detects a running engine without trusting the ignition wire |
| Cranking | Voltage dips sharply for a second or two | Device and relay must **stay on through the dip**, or cranking cuts out. Test this (section 8.6, T8) |
| Load dump, jump-starts, welding on the chassis | Spikes far above 24 V | Fuse → reverse-polarity protection → TVS → converter rated 80–100 V |
| Parked for days | Device slowly drains the truck battery | Average draw under ~40 mA at 24 V parked. Below 24.0 V report only every 6 h; below 23.0 V sleep until ignition. (12 V: 12.0 V / 11.5 V) |
| Wires pulled | Box loses power | LiFePO4 backup sends a "power lost" report with position, then sleeps |

### 4.5 The starter interlock and what happens when things fail

The relay sits in the **start request line**: the wire from the ignition switch's START position (DIN terminal **50**) to the starter relay or starter solenoid. Its contacts are **normally open**: no power from the device means no start.

| Failure | Result | Why that's right |
|---|---|---|
| Device dies or is unplugged while driving | Engine keeps running | Nothing in the running circuit goes through the device |
| Device dies or is unplugged while parked | Truck won't crank | A driver can't defeat it by pulling a fuse |
| Device genuinely broken, truck needed | Supervisor uses the sealed **bypass link** | A two-pin sealed connector across the relay contacts. The link is kept by the island supervisor in a numbered tamper-evident bag. A broken seal is evidence; while the device is alive it also sees the bypass through the start-sense wire and reports it |
| Someone jumps the cut wires | Start works, device reports it | The start-sense wire sees 24 V on the starter side while the relay is off |
| Someone hot-wires the starter motor directly | Start works, device reports "engine running, no trip" | Alternator voltage gives it away. If this happens in practice, phase 3 adds a second interlock (below) |

**Phase 3 option, only if hot-wiring shows up in the logs:** a *latching* relay in the fuel-shutoff or ECU-enable line. It holds its state without power, and firmware is allowed to switch it only when the ignition is off, the voltage says the engine is off and GPS speed is zero. That defeats hot-wiring without ever being able to cut a running engine. Do this only with the truck maker's wiring diagram, and with the dealer's agreement if the truck is under warranty.

### 4.6 Tamper detection

| Trick | How it's caught |
|---|---|
| Cut the device's power | Backup cell reports "power lost" with position; truck can't start anyway |
| Open the box | Lid switch → event |
| Bridge the relay / use the bypass | Start-sense wire |
| Hot-wire the starter | Engine-running voltage with no trip |
| Wrap the GPS antenna in foil, or a GPS jammer | GPS lost while the engine runs and the accelerometer shows movement → event; antenna open-circuit detection |
| Remove the SIM / no signal for days | Logs keep recording; "device silent > 24 h" in the morning report |
| Copy a QR slip and use it again | Each token works once, for one truck, inside its time window |
| Edit a slip (30 km → 300 km) | Signature fails |
| Truck moved on a ship or towed | Moved-without-engine event; not flagged inside port areas or on trips marked as shipment |

For the trucks where you suspect the most, keep the off-the-shelf tracker from the pilot as a second, independent witness. Defeating two unrelated boxes at once is much harder than defeating one.

### 4.7 Building it, step by step

**Stage A: bench prototype (2–3 weeks).**
Mount the LilyGO board, scanner, DC-DC converter and relay module on a board. Power it from a 24 V bench supply; use toggle switches as "ignition" and "start". Firmware v0 reads a QR, verifies the test vector in section 6.4, drives the relay, logs GPS km and syncs to a test server. Done when every acceptance test in section 8.6 that doesn't need a truck passes on the bench.

**Stage B: two trucks in shadow mode (3–4 weeks).**
Put two prototypes in IP65 boxes into two trucks, one on your best-connected island and one on the worst. **Shadow mode**: the relay is wired in but held on, and the device only logs what it *would* have done. Every day, compare device km with the odometer, and look for trips it would wrongly have blocked. Done when km is within ±3% and two weeks pass with no false lock.

**Stage C: own PCB, revision A (4–6 weeks).**
A hardware designer turns the prototype into a 4-layer board in KiCad, using the production column of the parts table. Order 5 assembled boards (JLCPCB or PCBWay, or Lion Circuits in Bengaluru to avoid import delays). Bring up each block in turn. Then put them through the abuse they'll see:

- Heat: 8 h in a truck parked in full sun, or 70 °C in an oven
- Vibration: two weeks on the worst road you have
- Power: cranking dips, a reverse-connected battery, jump-start spikes
- Water and salt: conformal coating, cabin washing

**Stage D: revision B and a small batch (4–6 weeks).**
Fix what stage C found and build enough for the fleet plus 10% spares. Each unit gets a serial label and is tested with the bench routine before it leaves the bench.

**Stage E: fleet rollout.**
Install island by island (section 8). Every new install runs in shadow mode for one week before enforcement is switched on from the office.

---

## 5. Firmware

### 5.1 Stack

- **ESP-IDF 5.x in C.** It gives you secure boot, flash encryption, signed OTA updates and FreeRTOS. Arduino is fine for stage A only.
- **libsodium** (ESP-IDF component) or Monocypher for Ed25519. ESP-IDF's mbedTLS doesn't do Ed25519.
- **esp_modem** with PPP over the modem, so normal `esp_http_client` with TLS works over mobile data.
- **TWAI** driver in listen-only mode for CAN.
- NVS for settings and trip state; a dedicated flash partition (2–4 MB) as a ring buffer for logs: weeks of offline records.

### 5.2 Tasks

| Task | Job |
|---|---|
| power | Supply voltage, ignition, engine-running inference, low-battery modes, last-gasp report |
| gnss | Read fixes, filter bad ones, accumulate km, set the RTC from GPS time |
| scanner | Read QR text from the UART, hand it to auth |
| auth | The state machine below; the only task allowed to command the relay |
| io | Drive the relay, read start-sense and the lid switch |
| comms | Modem, PPP, HTTPS sync, receive SMS, back off when there's no signal |
| log | Append events and positions to the ring buffer |
| ui | LED patterns, buzzer, voice prompts |
| ota | Download, verify and stage firmware updates |

A task watchdog restarts the device if any task hangs. **Trip state is saved to NVS on every change**, so a reboot in the middle of a paid trip resumes it instead of locking the driver out.

### 5.3 State machine

| State | Relay | Light | Enters when | Leaves when |
|---|---|---|---|---|
| LOCKED | off | red, slow blink | boot with no live trip; trip ended | valid token → AUTHORISED |
| AUTHORISED | on | green | valid token accepted | engine starts → IN_TRIP; window ends unused → LOCKED |
| IN_TRIP | on | green; amber blink from 80% | engine running on a token | trip-end rule → LOCKED; budget + grace passed → OVER_BUDGET |
| OVER_BUDGET | soft: on · hard: off after the next stop | red/amber fast blink, buzzer at each start | km > allowed + grace | trip-end rule → LOCKED |
| EMERGENCY | on | amber | owner's emergency token | its window or km ends → LOCKED |

Shadow mode is a flag, not a state: the relay stays on, and everything else runs and logs normally.

Trip-end rules are checked when the ignition goes off: window over, or back in the base yard after leaving it (when the token asks for that), or closed by the office, or over budget on hard policy.

### 5.4 Counting km

- Count only while the engine is running (voltage) **and** the fix is good (≥5 satellites, HDOP ≤ 2.5) **and** speed ≥ 3 km/h. That removes parked GPS drift and ferry voyages.
- Sum the distances between consecutive fixes, one per second while moving.
- If GPS drops out while the engine runs and the accelerometer shows motion, bridge the gap with the straight line between the last and next good fix and mark that stretch as *estimated*.
- Where the truck's CAN bus is available (most BS-VI trucks), use the truck's own distance (J1939 PGN 65217 or 65248) and keep GPS as the cross-check. If the two disagree by more than 5%, report it; someone may be tampering with one of them.
- Keep the running total in RAM and write it to flash every 0.5 km, so flash doesn't wear out.

### 5.5 Checking a trip token

In order, stopping at the first failure:

1. Strip anything up to and including `/T/` (the QR is also a web link; section 6.2). Base32-decode the rest. It must be 84 bytes.
2. Version must be 1; key ID must be one of the server keys the device holds (up to 4).
3. Ed25519 signature must verify over `"KEC-TRIP"` + bytes 0–19.
4. Truck ID must be this truck's.
5. Time: `valid_from − 10 min ≤ now ≤ valid_until`, using GPS time or the RTC. If the device has no trustworthy time (RTC lost and no GPS yet), accept only if the trip ID is higher than any it has seen, and flag the trip `TIME_UNVERIFIED`.
6. The trip ID must not be in the list of the last 64 accepted trip IDs.
7. Accept: save to NVS, add to the seen list, go to AUTHORISED, beep twice, log it.

On rejection: red flash, three beeps (or the voice prompt: "wrong truck", "expired", "already used"), and log it with the reason. Five rejections in 10 minutes → stop scanning for 10 minutes and report it.

### 5.6 Talking to the server

- **Uplink:** `POST /device/v1/sync` over HTTPS with a batch of positions and events. It is signed with the device's own key, so nobody can send fake logs in a truck's name.
- **How often:** every 30 s while moving; every 5 min while waiting for a token; every 30 min parked; immediately on any tamper or over-budget event.
- **Downlink:** the reply carries tokens waiting for this truck, configuration (base yard boundary, port areas, policy) and commands (close trip, revoke trip, OTA available).
- **SMS fallback:** the server can text `KT1 <token>` to the device's SIM. 135 characters plus prefix fits one SMS. Commands by SMS are signed the same way, under a different label (`"KEC-CMD"`).

### 5.7 Security

- **Secure boot v2 and flash encryption** in release mode, JTAG disabled. A stolen box can't be read or reflashed with modified firmware.
- **Device key:** each device creates its own Ed25519 key pair at first boot. The private key never leaves the chip; the installer app reads the public key and registers it.
- The server's TLS certificate is pinned.
- **OTA updates** must be signed. Roll each new version to one truck for a week before the rest.
- **Installer mode** over Bluetooth needs a short-lived installer token signed by the server.

---

## 6. The trip token (exact format)

### 6.1 Layout (84 bytes)

| Bytes | Field | Size | Notes |
|---|---|---|---|
| 0 | version | 1 | `1` |
| 1 | key_id | 1 | which server key signed it (lets you rotate keys) |
| 2 | flags | 1 | bit 0 EMERGENCY · bit 1 RETURN_TO_BASE · bit 2 HARD_LIMIT · bit 3 TIME_HIRE (all-day hire: km budget is a ceiling, time is what's billed) |
| 3 | grace_km | 1 | |
| 4–5 | truck_id | 2 | big-endian |
| 6–7 | km_allowed | 2 | whole km |
| 8–11 | trip_id | 4 | increases per truck |
| 12–15 | valid_from | 4 | Unix seconds, UTC |
| 16–19 | valid_until | 4 | Unix seconds, UTC |
| 20–83 | signature | 64 | Ed25519 over the ASCII bytes `KEC-TRIP` followed by bytes 0–19 |

### 6.2 Encoding

Base32 (RFC 4648, uppercase, no padding) gives 135 characters, which QR's compact alphanumeric mode can carry. Put it behind your verify address in capitals:

```
HTTPS://TRIPS.YOURDOMAIN.IN/T/<135 characters>
```

With a prefix that length it's a **version 7 QR (45×45) at error-correction level M**. Print it at least 3.5 cm wide. Scanned with any phone camera, the link opens a page saying which truck, which client, km, valid until, and whether it's been used, like the challan verify page the purchase bot already has. The truck's scanner ignores the link part and reads only the token.

### 6.3 Why this format

- 84 bytes is small enough for a quick, reliable scan from a cracked phone screen, and for one SMS.
- Binding the truck ID means a slip for Truck 07 is useless on Truck 12.
- The time window and the seen list stop reuse.
- The signature means nothing on the slip can be changed. The private key lives only on the server, so a device opened up in a workshop holds nothing that can create tokens.

### 6.4 Test vector

For the firmware engineer. This uses the **public RFC 8032 test key. It must never be used on real trucks.**

```
secret seed  9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60
public key   d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a

fields       version 1, key_id 1, flags 0, grace 3 km, truck 7, 30 km, trip 1042,
             valid 2026-11-25 07:00 IST (1795570200) to 19:00 IST (1795613400)
payload      010100030007001e000004126b063a186b06e2d8
signature    ad67255422d8d49e17ccaee6c8ea568011fd98878f93a1db817518ce3f1e61ff
             09561ca71e7116fece2532e1007ffc73929af74b95aeef77298db613daef6105
base32       AEAQAAYAA4AB4AAAAQJGWBR2DBVQNYWYVVTSKVBC3DKJ4F6MV3TMR2SWQAI73GEHR6J2
             DW4BOUMM4PY6MH7QSVQ4U4PHCFX6ZYSTFYIAP76HHEU265FZLLXPO4UY3NQT3LXWCBI
```

(The base32 is one unbroken 135-character string; it's wrapped here to fit.) A device that accepts this token, and rejects it once any byte is changed, has a correct verifier.

### 6.5 Keys

- **Use a separate key from the purchase bot's.** If one leaks, the other is unaffected.
- The trip key lives on the server like the purchase bot's key, readable only by the app, with an offline backup (printed seed in a sealed envelope in the office safe).
- Devices hold up to 4 public keys. To rotate, push the new public key in a signed configuration update, start signing with the new `key_id`, then remove the old one.
- **Leak check:** every token a device reports using is matched against the server's own record of tokens issued. A token used that the server never issued means the key has leaked. That raises an alert at once, and you rotate.

---

## 7. Server software

### 7.1 Build it on what you already have

The purchase bot in this repository already solves most of the hard parts. The trip desk is a second app next to it, using the same pieces:

| Need | Already in this repo |
|---|---|
| WhatsApp messages, buttons, templates, webhook signature checks | `whatsapp.py` |
| Rule-based "haan / no" approvals from the owner's number only | `approval.py` |
| Ed25519 signing and a public `/verify` page behind a QR | `signing.py`, `app.py` |
| PDFs with QR codes (trip slip, receipt) | `pdf.py` |
| Zoho Books connection | `zoho.py` (read-only today; needs invoice and payment write access) |
| Google Sheets mirror and Drive filing | `google_sync.py` |
| SQLite store, audit log, scheduler, morning/evening summaries | `db.py`, `store.py`, `app.py`, `workflow.py` |
| One small VPS with Docker and automatic HTTPS | `docker-compose.yml`, `Caddyfile` |

Proposed layout:

```
src/tripdesk/
  routes.py      route table (origin → destination → km) and rate card
  credit.py      client categories, limits, overdue check, wallet holds
  payments.py    payment links + webhook (Razorpay or Cashfree), idempotent
  tokens.py      the binary trip token from section 6
  trips.py       booking → release → token → in trip → reconciled
  devices.py     /device/v1/sync, device keys, SMS fallback
  reconcile.py   planned vs actual km, overage, driver scorecard
  reports.py     morning and evening WhatsApp summaries
  traccar.py     pilot only: off-the-shelf trackers through Traccar
```

### 7.2 Data

| Table | Key fields |
|---|---|
| clients | name, GSTIN, WhatsApp number, category (advance / wallet / credit), credit limit, credit days |
| routes | from, to, km one way, km round trip, island; learned km from real trips |
| rate_cards | truck type, ₹ per km, minimum charge, waiting ₹ per hour, loading charge |
| trucks | registration, type, island, base-yard boundary, 12/24 V, device ID |
| devices | ID, public key, SIM number, firmware, last seen, mode (shadow / enforce) |
| drivers | name, phone, truck, island |
| trips | client, truck, driver, route, km allowed, price, status, times, override reason |
| payments | gateway IDs, amount, status, raw webhook |
| tokens | trip, key ID, payload, signature, issued at, delivered by (data / SMS / QR), first used at |
| telemetry | device, time, position, speed, ignition, voltage, km counter (partitioned by month) |
| events | device, time, type (rejected scan, over budget, power lost, bypass, engine running without trip…), details |
| invoices | trip, Zoho invoice ID, status |
| audit_log | who did what, with the WhatsApp message ID |

SQLite is enough for ~20–30 trucks. Past that, move telemetry to Postgres.

### 7.3 Trip lifecycle

```
DRAFT → QUOTED → AWAITING_PAYMENT ─┐
                 (or CREDIT_CHECK) ─┴→ RELEASED → TOKEN_ISSUED → STARTED → ENDED → RECONCILED → INVOICED
                                         ↘ OVERRIDE_REQUESTED → (owner haan) → RELEASED
any state before STARTED → CANCELLED (refund or release the wallet hold; token revoked)
```

### 7.4 Payments

- Use a payment gateway's **payment links with UPI** (Razorpay and Cashfree both have them). Never a static UPI QR, which someone has to "confirm" by hand. That confirmation step is exactly where money leaks.
- A trip is released **only** by the gateway's webhook, after checking the webhook's signature header. Process each payment ID once only, so a repeated webhook can't release two trips.
- The receipt goes to the client on WhatsApp; the payment is recorded against the invoice in Zoho Books.
- Regular clients on wallets can top up by the same links. UPI Autopay mandates are worth adding later for monthly clients.

### 7.5 WhatsApp flows

| Person | What they see |
|---|---|
| Dispatcher | `book 07 ravi quarry-jetty` → quote + client status → `Released ✅ T-1042` or `Payment link sent to Ravi` or `Blocked: ₹60,000 overdue 52 days. Asked owner.` |
| Client | "Your booking T-1042: Truck 07, quarry ⇄ jetty, 30 km, ₹X. Pay here." → "Paid ✅ Truck 07 released." → invoice PDF after the trip |
| Driver | "T-1042 · Ravi · quarry ⇄ jetty · 30 km · till 7 pm" + the QR image (for when the truck is offline) |
| Owner | Override requests as haan / no buttons; instant alerts for engine-running-without-trip, bypass, power cut, over budget; morning and evening summaries |

Client messages need an approved **utility** template, the same process as the purchase bot's `action_required` template (see [SETUP.md](SETUP.md), step 4).

### 7.6 Reports

- **Morning:** trucks released today, devices silent for more than 24 h, yesterday's over-budget km by driver, clients newly blocked.
- **Evening:** trips, km planned vs driven per truck, revenue, collected vs on credit, every override with its reason, every tamper event.
- **Weekly:** driver scorecards; client ageing (0–30, 31–45, 45+ days); routes whose real km differ from the table (fix the table).
- Everything is mirrored to a Google Sheet, like the purchase register.

### 7.7 Pilot with off-the-shelf trackers

- Run **Traccar** (open source) next to the bot. It supports hundreds of tracker protocols; check the model you buy is on its supported-devices list, and that it has a digital output for an immobiliser relay, before buying.
- Release = the trip desk asks Traccar to switch the tracker's output on, which energises the same starter relay. Trip end = switch it off.
- The tracker has no km budget of its own, so over-budget is caught on the server and reported. If the truck is offline it's caught late, but it's still caught, because trackers buffer and upload later.
- This gets you tracking, the payment gate where there's data, the credit engine and the reports in weeks. It also gives you the data to decide whether the custom device is needed at all (section 9.1, decision gate).

---

## 8. Installing it on a truck

For a trusted auto electrician. Same procedure for the pilot tracker and the Trip Lock.

### 8.1 Before you start

- Photograph the dashboard, fuse box and battery. Write down the registration number, model, year, BS norm (IV or VI), odometer reading and voltage (12 or 24).
- Check the truck starts normally and has no warning lights. Note the resting battery voltage (healthy 24 V: 24.8–25.6 V).
- Get the wiring diagram for that model. On a truck under warranty, ask the dealer first; some dealers will install it, or give you a plug-in harness adapter so nothing is cut.
- Tell the driver what's being installed and why (section 10.3).

### 8.2 Tools and materials

Digital multimeter (no bulb test lamp near ECU wiring), ratchet crimp tool, adhesive-lined heat-shrink, 1.0 mm² automotive wire for signals and the original gauge or heavier for the start line, inline blade fuse holders, ring terminals with star washers, convoluted loom, cable ties, the matching colour of loom tape, the relay and holder, bypass connector, tamper seals, the install sheet.

**No twist-and-tape joints and no scotch-lock taps.** They fail under vibration within months, and a failed start-line joint looks exactly like the system blocking a paid truck.

### 8.3 Wiring

DIN terminal numbers, which every auto electrician knows: **30** battery positive (always live), **15** ignition on, **50** start, **31** ground.

```
TRIP LOCK connector
  POWER ........ battery + (30), through a 3 A fuse
  GND .......... chassis ground (31)
  IGN SENSE .... ignition (15)
  RELAY OUT .... relay coil pin 86        (relay coil pin 85 → ground 31)
  START SENSE .. starter side of the cut  (the relay pin 87 side)

The start line (50), cut and routed through the relay's normally-open contacts:

  ignition switch START ──► relay 30 ═══ contacts ═══ relay 87 ──┬──► starter relay / solenoid
        (key side)                                               └──► START SENSE
                                                                     (starter side)

  BYPASS: sealed 2-pin connector across relay 30 ↔ 87, normally empty
```

### 8.4 Steps

1. **Disconnect the battery negative.**
2. **Mount the box** behind the dashboard or a cabin side panel, bolted or tied to a metal bracket. Not in the engine bay, not on heater ducts, not where washing water collects. Leave a drip loop on every cable.
3. **Antenna** under the top of the dashboard near the windscreen, with a clear view of the sky: not under a metal sun visor, not behind tinted film with metal in it. Keep its cable away from power wires.
4. **Power:** constant feed from terminal 30 at the battery or main fuse box, 3 A inline fuse within 20 cm of the tap. Ground with a ring terminal and star washer to a clean factory ground point or battery negative.
5. **Ignition sense:** find terminal 15 with the meter: 0 V key off, battery voltage key on, **still present while cranking**. (Accessory circuits drop out while cranking; don't use those.)
6. **Find the start line (50):** battery voltage only while the key is held at START. On some BS-VI trucks the key sends a start request to an ECU; use the wiring diagram to find that wire. **Never cut CAN wires, ECU power, fuel lines, or anything in the brake or steering systems.**
7. **Cut the start line.** Key side to relay pin 30, starter side to pin 87. Coil 86 to the device's relay output, coil 85 to ground. If the line feeds the starter solenoid directly (heavy current), use the 40 A relay and keep the original wire gauge or heavier.
8. **Start sense:** a wire from the starter side (pin 87 side) to the device's START SENSE input.
9. **Bypass connector** across pins 30 and 87, sealed, tucked away, the link given to the supervisor in a numbered tamper-evident bag.
10. **Hide the relay** inside the factory loom, away from the box, wrapped in the same tape as the factory loom.
11. **Scanner pod** on the dashboard within arm's reach of the driver's seat, angled up, under the dashboard lip so the sun doesn't shine into it.
12. **Optional:** CAN through a Y-cable at the diagnostic connector (listen-only, nothing cut); fuel-level sensor fitted by a specialist (tank cleaned and resealed).
13. **Reconnect the battery.** In the installer app: link the device to the registration number, check GPS fix, signal and "online" on the server.
14. **Seal** the box screws and the bypass connector with numbered seals and write the numbers on the sheet.

### 8.5 Shadow mode

Every newly installed truck starts in shadow mode for a week: the relay is held on and the device only logs. The office checks km against the odometer and looks for any trip it would wrongly have blocked, then switches the truck to enforce mode remotely. Drivers should know the switch date.

### 8.6 Acceptance tests (all must pass before enforce mode)

| # | Do this | Must happen |
|---|---|---|
| T1 | No token, key to START | No crank. Red light. Attempt logged |
| T2 | Scan a valid token for this truck | Green, two beeps. Truck cranks |
| T3 | Scan a valid token for a different truck | Rejected, "wrong truck" |
| T4 | Scan an expired token | Rejected, "expired" |
| T5 | End the trip, scan the same token again | Rejected, "already used" |
| T6 | Pull the device's power plug while locked | No crank. Server gets "power lost" within 2 minutes |
| T7 | Insert the bypass link while locked | Cranks. Device reports "bypass used" |
| T8 | Crank and run with a valid token | Device stays on through the crank dip. "Engine running" detected within 10 s |
| T9 | Drive a 5 km test loop | Device km within ±3% of the trip meter |
| T10 | Exceed a small test budget (2 km), park in the yard, ignition off | Over-budget reported; next start locked |
| T11 | Send a token to the device by SMS with mobile data off | Accepted |
| T12 | Pull the GPS antenna while driving | "GPS lost while moving" reported |

### 8.7 Install sheet (one per truck, signed and kept)

Registration · model · voltage · device serial · SIM number · installer · date · photo of each connection · seal numbers (box, bypass) · T1–T12 results · odometer at install · signatures of installer and island supervisor.

---

## 9. Rollout plan, team and budget

### 9.1 Phases

| When | What | Done when |
|---|---|---|
| **Weeks 0–1: Discovery** | Count trucks, models, 12/24 V. Survey signal at every base yard, quarry, client site and jetty (which operator, data or SMS only). Collect 3 months of trips, invoices, diesel bills and km if you have them, as the baseline. Write down the route table and rate card. Decide client categories and limits with your father | Survey sheet and baseline filled in |
| **Weeks 1–4: Pilot** | 3 off-the-shelf trackers with starter relays on 3 trucks (shadow mode first). Server: route table, rate card, booking on WhatsApp, payment links, credit engine, release through Traccar, reports | First paid trip released automatically |
| **Weeks 4–8: Measure** | Run the pilot for real. In parallel, stage A of the Trip Lock (bench) | A month of data |
| **Week 8: Decision gate** | **Build the Trip Lock only if** a meaningful share of trip starts happen without data (say more than 1 in 10), or misuse in offline areas is material. Otherwise, roll out off-the-shelf trackers and put the money into fuel sensors | Decision written down |
| **Weeks 8–12** | Stage B: Trip Lock prototypes in 2 trucks, shadow mode | km within ±3%, no false locks |
| **Months 3–5** | Stages C and D: own PCB, abuse tests, small batch | Units pass the bench test |
| **Months 5–6** | Fleet rollout, island by island, a week of shadow mode each | Whole fleet in enforce mode |

### 9.2 Team

| Role | Who |
|---|---|
| Owner of the rules (categories, limits, overrides, driver policy) | You and your father. Nobody else can override |
| Server software | Built in this repository, on the purchase bot's pattern. I can build it with you |
| Firmware and hardware | A freelance embedded engineer with ESP32 and automotive experience (a designer for the PCB if they don't do layout) |
| Installation | One trusted auto electrician per island, trained once on section 8, with the install sheet |
| Island supervisor | Holds the bypass links, checks seals monthly |
| Tax and legal | Your CA (GST on transport invoices, MSME registration; section 10.4) |

### 9.3 Budget (rough planning ranges, before GST; get quotes)

| Item | ₹ |
|---|---|
| **Pilot**: 3 trackers, relays, harness and installation | 25,000–40,000 |
| Pilot running cost: SIMs, server upgrade for Traccar | 1,000–2,000 / month |
| **Trip Lock development**: prototypes | 40,000–75,000 |
| Hardware design (schematic, PCB, 2 revisions) | 1,00,000–2,50,000 |
| Firmware to field-ready | 2,50,000–5,00,000 |
| Optional EMC pre-scan at a test lab | 50,000–1,50,000 |
| **Per truck in production**: device + install kit + labour | 8,500–13,500 |
| Per truck running: M2M SIM | 150–300 / month |
| Optional fuel-level sensor per truck | 12,000–25,000 |
| Payment gateway | per-transaction fee (check current UPI and card rates) |

Compare that with what one truck leaks in a month today. The discovery baseline gives you that number. It should drive how far down this list you go.

---

## 10. Running it

### 10.1 Daily and weekly

- Read the evening report. **Every override and every tamper event gets a phone call the next morning.** If nothing happens after an alert, drivers learn the alerts don't matter.
- Weekly: driver scorecards, client ageing, devices that went silent, route-table corrections.
- Monthly: the supervisor checks every seal and sends photos.

### 10.2 Drivers

Pure policing invites sabotage. Pair the controls with an incentive:

- A per-trip bonus for clean trips (no over-budget km, no tamper events), paid monthly.
- Over-budget km deducted at the rate card, but only once it's in the driver's appointment letter and he's signed it.
- An emergency number: if the truck won't start for a paid trip, the office can send an emergency token within minutes. A driver who's left stranded with no help will find his own way around the lock.

### 10.3 Privacy

Tell drivers in writing that trucks are tracked, what's recorded and why. Location tracking of company vehicles for work is normal practice, but under the DPDP Act a written notice is the safe course. Put it in the appointment letter, and keep only the data you use.

### 10.4 Clients and getting paid

- Put the credit category and limit in writing with each regular client before switching enforcement on: "trucks are released automatically while your account is within ₹X and nothing is older than 45 days."
- **Register the transport business on Udyam (MSME) if it isn't already.** Under the MSMED Act, business buyers must pay registered micro and small enterprises within the agreed period, at most 45 days. Late payments carry compound interest at three times the RBI bank rate, and you can file on the MSME Samadhaan portal. Section 43B(h) of the Income Tax Act also stops business clients deducting what they owe you as an expense until they've paid it. Large clients' accountants care about that. Confirm the details with your CA.
- Invoices go to Zoho Books automatically, so the ledger the credit engine reads is the same one your accountant uses.

### 10.5 Compliance to check

- **AIS-140:** some categories of commercial vehicle must carry a certified tracking device. Ask the A&N transport department whether yours do. If they do, choose a certified model for the pilot and keep it as the tracker.
- **Warranty:** see section 8.1.
- **SMS:** business SMS in India needs DLT registration (sender ID and templates) before the server can text devices. Start it early; it takes days.

---

## 11. Risks

| Risk | What reduces it |
|---|---|
| Paid truck can't start (device fault, no network, lost slip) | Three delivery paths; QR works offline; emergency token; sealed bypass; spares on each island |
| Device stops a truck mid-drive | Impossible by wiring: it only switches the start line |
| Drivers defeat the device | Fail-locked relay, start-sense, engine-voltage detection, tamper reports, second tracker on suspect trucks, incentives |
| Staff release trucks without payment | Only the gateway webhook, the credit rules or the owner can release; every token is traced to its reason |
| Signing key stolen from the server | Separate key, key rotation, used-but-never-issued check |
| GPS km wrong | CAN distance where available, filters, odometer checks in shadow mode, route table learns from real trips |
| Good clients upset by blocks | Categories and limits agreed in writing up front; owner override in one tap |
| Hardware fails in heat and salt | Off-the-shelf first; abuse testing in stage C; LiFePO4, coating, sealed connectors |
| Project stalls on hardware | Pilot and software deliver value in weeks; custom hardware only past the decision gate |

---

## 12. What I need from you

1. How many trucks, which models and years, and which are 24 V.
2. Which islands they work on, and the signal you get at the base yard, the quarries, the main client sites and the jetties (operator, and whether data works or only calls and SMS).
3. How trips are booked and charged today: who takes the call, how the price is set, how and when you get paid.
4. Your top 10 clients by revenue, and what each owes and for how long. That sets the first credit limits.
5. What you suspect most: side trips, diesel, cash trips, or something else.
6. Whether the logistics business is a separate company in Zoho Books and on Udyam.

With 1–3 I can start building the trip desk in this repository straight away, and the pilot can be on trucks within a month.
