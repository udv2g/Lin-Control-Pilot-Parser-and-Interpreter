<!-- Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware -->
# LIN-CP Parser user guide

The LIN-CP Parser shows the LIN conversation between an electric vehicle (EV) and the supply equipment (SE) on the Control Pilot wire. That conversation is the LIN-CP part of the SAE J3068 series. You can watch it live through the LIN-Tool or open a log saved earlier. In both cases you can step through it frame by frame and see what each side said.

This guide is also built into the program: press **F1**, or click the **?** button at the right end of the toolbar. Pick a topic in the tree on the left. Type in the box above the tree to show only the topics that contain a word.

![The main window](images/main-window.png)

**Where to start:**

- New to the program? Read [The main window](#the-main-window), then [Open a log file](#open-a-log-file).
- Connecting to a vehicle or charger? See [Live data](#live-data).
- Checking a frame the program marked red? See [Frame checks](#frame-checks).

## Getting started

### What the program does

The program reads LIN frames, checks each one, decodes it, and shows the result.

- **Reading:** frames come from the LIN-Tool live, or from a file.
- **Checking:** each frame's identifier parity and checksum are verified (see [Frame checks](#frame-checks)).
- **Decoding:** each frame is decoded into named fields, such as SeStatusOp, EvMaxCurrentL1 or EvVIN.
- **Showing:**
  - The panels show the latest value of every field at the frame the slider is on, with the frame (or time) it came from.
  - The debug window holds the full decoded log.

Moving the slider back shows the state of the conversation as it was at that frame. Nothing is lost when you go back and forth.

### Running the program

**Windows:** double-click `dist\LIN-CP-Parser.exe`. It is a single file and needs nothing else installed. The first start takes a few seconds while it unpacks.

**Any system with Python 3.10 or later:**

1. In the project folder, install the two libraries the program uses:
   ```
   python -m pip install -r requirements.txt
   ```
2. Start it:
   ```
   python main.py
   ```
   On Windows, `py main.py` also works.

### The main window

From top to bottom, the window has five areas:

1. **Toolbar:** the buttons along the top left (see [Toolbar buttons](#toolbar-buttons)).
2. **Frame heading:** the frame number, whether the frame is valid, and what kind of frame it is (see [The frame heading](#the-frame-heading)).
3. **Slider:** with step buttons and a **Go to…** box at the right (see [Moving through frames](#moving-through-frames)).
4. **Left column:** fold-out panels for the base-document values (status, versions, ratings, currents, control pages, mode control) (see [Left panels](#left-panels)).
5. **Right column:** tabs for the ID stage, the data stage and the J3072 pages (see [Right tabs](#right-tabs)).

In the bottom right corner a counter shows how many frames are valid, invalid or N/A (see [The frame counter](#the-frame-counter)).

### Open a log file

1. Click the **file** button (the page with a green +), the first button on the toolbar.
2. Pick the file.
   - A pcap, pcapng or timestamped capture opens straight away.
   - For other files, the **Select Frame Format** dialog asks how the file is written. The program has already picked its best guess, so usually you press **Enter**. See [The format dialog](#the-format-dialog).
3. A progress bar shows how far the decoding has got. Large logs take a few seconds per 60,000 frames.
4. The slider is placed at the start of the log. Drag it, or use the arrow keys, to step through the conversation.

The file types the program reads are listed in [File types](#file-types).

### Watch a live session

1. Connect the LIN-Tool to the Control Pilot and ground, and plug its USB cable into the computer.
2. Click the **live** toggle (the third button).
3. Choose the serial port and press **OK**.
4. Frames appear as they arrive. The slider follows the newest frame.

The full description is in [Live data](#live-data).

## Toolbar buttons

The buttons from left to right:

| Button | Name | What it does |
|---|---|---|
| Page with a green + | Open file | Opens a log file. See [Opening files](#opening-files). |
| Page with a bug | Debug window | Opens the decoded log, recent-frame statistics and Modbus messages. See [The debug window](#the-debug-window). |
| ON/OFF switch | Live data | Starts or stops reading the LIN-Tool. See [Live data](#live-data). |
| ON/OFF switch | Frame number / time | Switches the "(Frame: n)" next to each value to the time of that frame. See [Frame number or time](#frame-number-or-time). |
| Circular arrow | Reset Timer | Makes the frame under the slider time 0. See [Reset Timer](#reset-timer). |
| N/A, crossed out | Hide N/A values | Hides fields that were not sent. See [Hide N/A values](#hide-na-values). |
| Floppy disk | Save | Saves the frames as a hex log, an ASC log or a pcap. See [Saving logs](#saving-logs). |
| Bin | Clear | Clears everything after asking. See [Clear all data](#clear-all-data). |
| ? | Help | Opens this guide (also **F1**). |

Hold the mouse over a button to see its name.

### Frame number or time

Each value in the panels is followed by where it came from: "(Frame: 695)" by default.

With the frame/time toggle **on**, that becomes the frame's time measured from the zero point. Times are shown as:

- "(12.345s)" under a minute;
- "(02m 05.120s)" under an hour;
- "(01h 02m 03s)" or "(1d 02h 03m 04s)" for longer.

A frame before the zero point gets a minus sign. Frames decoded while the toggle is on also get a "Time:" line under their heading in the debug log.

**When times are available:**

- **Live:** every frame gets the time it arrived, and the toggle turns on by itself when live data starts.
- **Logs with times:** `.asc` logs, pcap and pcapng files, and timestamped hex captures bring their own times, and the toggle turns on when they are opened.
- **Logs without times** (plain hex and binary logs): no frame has a time, so the toggle leaves the frame numbers in place.

### Reset Timer

Reset Timer makes the frame under the slider the new time 0. Every time shown is then measured from that frame.

For example, say 100 frames took 60 seconds. If you move the slider to frame 50 and press Reset Timer, frame 50 becomes 0 s, frame 100 about +30 s, and frame 1 about −30 s.

Reset Timer works during a live session and on a log with times. On a log without times, the button is grayed out.

The starting zero point:

- **Live session:** the first frame.
- **`.asc` log:** the log's start of measurement.
- **pcap or timestamped capture:** the first packet or read.

### Hide N/A values

The right-hand tabs list every field the standard defines, and most are usually not sent. The hide button removes those lines from the tabs, so only the fields that carry a value are left:

| Tabs | Lines hidden |
|---|---|
| **Se Id Stage**, **Ev Id Stage** | Fields that are N/A or could not be decoded |
| **Se Data**, **Ev Data** | Fields that are N/A, Error, Reserved, Invalid, not supported or "status unknown" |
| **Se-J3072**, **Ev-J3072** | Fields that are N/A, not available or could not be decoded |

Press it again to show them. The button's tooltip says which way it will switch.

### Clear all data

The bin button asks "Are you sure you would like to clear all of the data?". **Yes** removes:

- every frame;
- the decoded state;
- the debug log;
- the frame times.

The window then looks as it did when the program started. Use it between tests instead of restarting the program. It cannot be undone, so save first if you need the frames (see [Saving logs](#saving-logs)).

## Moving through frames

Each position of the slider is one frame. Every panel shows the latest value of each field at that frame, together with the frame (or time) the value came from.

### The slider

- **Drag** the handle to move through the log. The numbers under the slider mark frame positions.
- **Click** the slider and use the **←** and **→** arrow keys to move one frame at a time. **Page Up** and **Page Down** move in larger steps; **Home** and **End** go to the first and last frame.

### Step buttons and Go to

At the right of the frame heading:

| Button | What it does |
|---|---|
| ⏮ (bar and arrow) | First frame |
| « | One frame back |
| Go to… | Type a frame number and press **Enter** to jump there. A number past the end goes to the last frame. |
| » | One frame forward |
| ⏭ (arrow and bar) | Last frame. During a live session this also makes the slider follow new frames again. |

### The frame heading

The large line above the slider reads, for example:

**Frame Number: 700  Valid Frame  Interpretation: EvID**

- **Frame Number:** the frame the slider is on.
- **Valid Frame / Invalid Frame:** the result of the frame's checks (see [Frame checks](#frame-checks)). Valid is green; invalid is red.
- **Interpretation:** the frame type, from its identifier, such as SeStatus, EvID or SeJ3072 (see [Frame types](#frame-types)).

### The frame counter

The box in the bottom right corner reads, for example, **Valid 3418 | Invalid 2 | N/A 0**:

- **Valid:** frames that passed both checks.
- **Invalid:** frames with a wrong checksum or identifier parity. These are counted but not decoded.
- **N/A:** frames that were counted but could not be checked at all.

### Following live data

During a live session the slider jumps to each new frame as it arrives, so the panels show the newest state.

These stop the slider following, so you can look back without it being pulled forward:

- clicking or dragging the slider;
- the step buttons or the first-frame button;
- typing a frame in **Go to…**.

Press the **last frame** button (⏭) to follow the newest frame again.

## Opening files

### File types

| File | How it is recognized | Times |
|---|---|---|
| Hex log, no spaces (`.log`, `.txt`) | Format dialog: **No Spaces (24)** | No |
| Hex log, spaced (`.log`, `.txt`) | Format dialog: **Spaces (36)** | No |
| Binary log (`.bin`, `.log`) | Format dialog: **Binary** | No |
| ASCII bus log (`.asc`) | By the `.asc` extension | Yes |
| Wireshark capture (`.pcap`, `.pcapng`) | From the file's content; opens without the format dialog | Yes |
| Timestamped hex capture (`.txt`, `.log`) | From the file's content; opens without the format dialog | Yes |

The Open dialog's file-type list filters on these extensions; **All Files** shows everything.

You cannot open a file while live data is on; turn live data off first.

### The format dialog

**Select Frame Format** appears for files whose format the program cannot be certain of. It lists:

- **No Spaces (24):** each frame is one line of 24 hexadecimal characters (12 bytes), for example `005580FF81000002FC03FFFB`.
- **Spaces (36):** each frame is written as spaced hex, 36 characters per frame, for example `00 55 80 FF 81 00 00 02 FC 03 FF FB`.
- **Binary:** the raw bytes as the LIN-Tool sends them, 12 bytes per frame.
- **ASCII File (.asc):** an ASCII bus log.
- **Wireshark capture (.pcap / .pcapng, LIN link type):** see [Wireshark captures](#wireshark-captures).
- **Timestamped hex capture:** see [Timestamped hex captures](#timestamped-hex-captures).

The program pre-selects the format it thinks the file is in. Press **OK** (or **Enter**) to accept it, or pick another.

**Enter amount of buffer frames** sets how many of the most recent frames the [Recent Data tab](#recent-data-tab) counts. Leave it empty for 100.

Choosing **Wireshark capture** or **Timestamped hex capture** for a file that is not one gives a message saying so, and clears the previous file.

### Hex and binary logs

Each frame is 12 bytes:

| Byte | Content |
|---|---|
| 1 | 00 or 80 |
| 2 | 55, the LIN sync byte |
| 3 | The protected identifier (PID) |
| 4–11 | 8 data bytes |
| 12 | The checksum |

The program finds frames by these bytes. Bytes that are not part of a frame are shown in the debug log as **Trash Bytes**. A header the other side did not answer is shown as **Header without response**. Neither counts as a frame (see [Frame checks](#frame-checks)).

These logs have no times, so values show frame numbers.

### ASC logs

An ASCII bus log (`.asc`) has one line per frame, with its time, identifier, data and checksum. It is the text format bus-analysis tools write, and this program saves it too.

- **Read:** both `base hex` and `base dec`, and absolute or relative timestamps.
- **Time 0:** the log's start of measurement.
- **Times on:** the frame/time toggle turns on, so the panels, frame headings and Recent Data averages use the times the log recorded.
- **Skipped:** lines other than LIN frames, such as wake-ups, baud-rate changes and receive errors. The number of frame lines that could not be read is reported at the end of the debug log.

### Wireshark captures

A pcap or pcapng file whose link type is LIN (212) opens without the format question. That includes a capture saved by this program or by Wireshark.

- **Times:** each frame keeps its packet's time, and time 0 is the first packet.
- **Headers without a response** come back as headers without a response.
- **LIN event packets** (wake-up, sleep) are skipped, and the number skipped is reported in the debug log.
- **Other link types:** a capture of another link type, such as CAN or Ethernet, is refused with a message that names its link type.

### Timestamped hex captures

A timestamped hex capture is a text file in which each line is one serial read:

```
# comment lines start with #
# connection 1
1796063354.298764  00 55 80 FF 81 00 00 02 FC 03 FF FB 00 55 C1
1796063354.405552  FF 80 00 00 02 FC 03 FF BB
```

- **Line format:** the Unix time in seconds, then the bytes read, as spaced hex.
- **Several frames per line:** a read holds whatever arrived since the previous read. Each frame gets the time of the read that brought its last byte, so frames in one read share a time.
- **Connections:** a `# connection <id>` line starts a new monitor connection. A frame cut off at the end of one connection is dropped instead of being joined to the next connection's bytes, and the number of dropped bytes is reported.

The program recognizes these files from their content, whatever their extension.

### Large files

While a file is decoded, a loading window shows a progress bar and the number of frames done.

| Log | Time to open | Memory |
|---|---|---|
| About 60,000 frames | About 3 seconds | — |
| About 770,000 frames (a 2.5-hour capture) | About 35 seconds | About 300 MB |

The debug log is kept compressed, and only the lines on screen are drawn. Moving the slider stays quick however long the log is.

## Live data

### Connecting the LIN-Tool

The LIN-Tool needs three connections:

- the Control Pilot wire;
- ground;
- a USB cable to the computer, where it appears as a serial port.

It passes every LIN byte on the Control Pilot to the program. The program reads the port at 19200 baud.

### Starting and stopping

1. Click the **live** toggle.
2. The **Select Serial Port** dialog lists the serial ports found.
   - The port used last time is chosen if it is present.
   - You can also type a port name, such as `COM5` or `/dev/ttyUSB0`.
3. **Enter amount of buffer frames** sets how many recent frames the [Recent Data tab](#recent-data-tab) counts. Leave it empty for 100.
4. Press **OK**. The window title changes to "LIN_GUI - Live Data Mode", the frame/time toggle turns on, and frames appear as they arrive.

To stop, click the live toggle again. The frames received stay on screen and can be saved.

If the port cannot be opened, or the adapter is unplugged during the session, the debug log says why.

### While live

- **The slider** follows the newest frame unless you move it yourself (see [Following live data](#following-live-data)).
- **The debug window** can stay open, and its log grows as frames arrive.
- **Reset Timer** works at any time.
- **Save** writes everything received so far.
- **Open** is not available until live data is turned off.

## Reading the panels

### How a value is shown

Each line in a panel shows a field, its value, and where the value came from:

`SeAvailableCurrentL1: 30A   (Frame: 695)`

- **The value** is the latest one sent at or before the frame the slider is on.
- **"(Frame: 695)"** is the frame that carried it. With the frame/time toggle on, this is the frame's time instead (see [Frame number or time](#frame-number-or-time)).

Panels that show both sides put the SE field on the left and the EV field on the right.

**Special values:**

- **N/A:** the field was not sent, or the sender sent its N/A value (all bits set).
- **Error:** the sender reported an error value.
- **Reserved:** the sender used a value the standard reserves.

### Colors

| Color | Meaning |
|---|---|
| Green | Complete, Permit_V, a matching CRC, compatible ratings |
| Orange | Incomplete (a stage still in progress) |
| Red | Error, Deny_V, a CRC mismatch, incompatible ratings, an invalid frame |
| Brown | Deny_V in the Contactor State heading |
| Dark yellow | A CRC cycle still in progress (see [CRC-32 colors](#crc-32-colors)) |
| Light gray | N/A, a field that was not sent |

### Panel headings

Each panel in the left column folds open and closed when you click its heading. The heading also shows a summary, so you can read the state without opening the panel:

| Panel | Summary in its heading |
|---|---|
| Task | The current stage: Ver, Init or Op |
| Contactor State | Permit_V (green) only when both sides permit; Deny_V when either denies; Error when either reports an error |
| Protocol Version | The selected protocol version and its name, for example "252 (SAE J3068/2)" |
| Supported Versions | The versions each side supports |
| Ratings | Compatible, Incompatible or Incomplete (see [Left panels](#left-panels)) |
| The current panels | The highest current of the four conductors |
| EvInfo, SeInfo | The info entries sent, in hex |
| EvModeCtrl, SeModeCtrl | The power-control mode acknowledged or requested |
| SeTargets1 | The units mode of the targets |

Contactor State and SeAvailableCurrent are open when the program starts.

### Left panels

- **Task:** the Ver, Init and Op status of both sides (SeStatusVer, EvStatusVer, SeStatusInit, EvStatusInit), and the ID-stage status of both sides.
- **Contactor State:** SeStatusOp and EvStatusOp. Each is Permit_V when that side allows the contactor to close, Deny_V when it does not, Error when it reports an error.
- **Protocol Version:** the version each side selected, their Ver, Init and Op statuses, and the version page.
- **Supported Versions:** the version list each side sends. Each version number is shown with its name, for example "3 (SAE J3068/1)".
- **Ratings:** the SE's nominal voltages, frequency and maximum currents next to the EV's voltage range, frequencies and current range. The heading reads:
  - **Compatible** when every value that was sent fits: the SE voltage within the EV's range, a frequency the EV accepts, an SE current at or above the EV's minimum;
  - **Incompatible** when one does not;
  - **Incomplete** while values are missing.
- **SeAvailableCurrent:** the current the SE makes available on L1, L2, L3 and N.
- **EvPresentCurrent:** the current the EV is drawing on each conductor.
- **EvRequestedCurrent:** the current the EV asks for on each conductor.
- **EvInfo, SeInfo:** the info list each side sends, with each entry decoded.
- **CaProperties:** the cable node's properties, when a cable node is on the bus.
- **Sleep and Connection:** the connector and inlet types, the EV's response error, and whether the EV is awake.
- **OP3 Control Page:** the control page of the ID and data stages (J3068/1):
  - the ID status;
  - the number of pages and the first and last page;
  - the CRC status;
  - the number of proprietary pages.
- **OP252 Control Page:** the same for the J3072 pages (J3068/2).
- **EvModeCtrl, SeModeCtrl:** the grid-code status, inverter state and power-control modes each side reports or requests (J3068/2).
- **SeTargets1:** the SE's power targets (J3068/2). These are shown raw until the units mode is known.

### Right tabs

- **Se Id Stage, Ev Id Stage:** the identification each side sends in the ID stage:
  - **SE:** EVSE ID, SECC ID, serial number, firmware, manufacturer, public name, PLC and Wi-Fi addresses.
  - **EV:** VIN, EMAID, EVCC ID, driver ID, vehicle name, firmware, manufacturer, proprietary data.

  Text fields sent over several pages are put back together. The color of the whole list is the CRC result (see [CRC-32 colors](#crc-32-colors)).
- **Se Data, Ev Data:** the data stage, such as temperatures, odometer, inlet and outlet latch status, battery values, departure times, AC power and cell values.
- **Se-J3072, Ev-J3072:** the J3072 pages of J3068/2. These include frequency and voltage trip settings, power limits and update times. J3072 times are decoded as calendar dates when they are dates.

### CRC-32 colors

Each side sends its ID and data pages in cycles:

1. A cycle starts with a **control page** (page 0).
2. The cycle's pages follow.
3. It ends with a **CRC page** (page 251), which carries a CRC-32 over the pages in between.

The program computes the CRC itself and compares the two:

- **Green:** the CRC page matched.
- **Red:** it did not match: at least one page in that cycle was not what the sender meant to send.
- **Dark yellow:** the cycle has not reached its CRC page yet.

The color covers the whole cycle. When you move the slider back into a cycle whose CRC page comes later in the log, the frames of that cycle show its result, because the result is known by then.

Dark yellow therefore appears only in two cases:

- for the last cycle of a log, or a live cycle, before its CRC page;
- for a cycle whose control page was not in the log.

The debug log shows each check as **CRC Check: MATCH** or **CRC Check: MISMATCH**, with the computed value.

### Text size

To make the text in a panel larger or smaller, hold **Ctrl** and turn the mouse wheel (or scroll with two fingers) over that panel.

## The debug window

Click the **debug** button (the page with a bug) to open it. It has four tabs.

![The debug window](images/debug-window.png)

### Debug Info tab

The full decoded log, one entry per frame. It opens at once however long the log is, and grows while a live session runs.

A valid frame's entry shows:

- **Frame n:** and, when times are shown, **Time:**.
- **Frame is valid.**
- **Checksum from file** and **Computed Checksum.**
- **Computed Protected ID** and **Original Protected ID.**
- **Frame Type:** the frame identifier, in hex.
- **Data Bytes** and **Frame Bytes:** the bytes, in hex.
- **Interpretation:** the frame type, then every field decoded from it.

An invalid frame's entry shows **Frame is invalid** with the same checksum and identifier values, so you can see which check failed. It is not decoded.

Other entries:

- **Trash Bytes:** bytes that were not part of a frame, for example a frame cut off at the start of a capture.
- **Header without response:** a header that the other side did not answer.
- **CRC Check: MATCH / MISMATCH:** the result of a CRC page.
- **Messages:** file and serial-port messages, such as a skipped line count, a save confirmation or a port error.

### Searching the log

Press **Ctrl+F** to show or hide the **Find** bar.

- Type the text to find. The search ignores case and starts when you pause typing.
- Every match is highlighted in yellow and the current one in blue.
- The counter (for example **3/120**) shows which match is current and how many there are.
- **Enter** moves to the next match.

### Selecting, copying and saving

- **Select:** click a line to select it, or drag over several lines. **Shift+click** extends the selection, and **Ctrl+A** selects everything.
- **Copy:** press **Ctrl+C**, or right-click and choose **Copy**. Copied text is plain text.
- **Save:** writes the whole log to a text file.

### Recent Data tab

The frame types among the most recent frames. The number of frames it looks at is the buffer size you entered when you opened the file or started live data (100 if left empty). For each frame type it shows:

- **Count:** how many of those frames were of this type.
- **Avg Time Between Copies:** the average time between two frames of this type. It needs frame times, so it is filled in for live sessions and logs with times.

Frame types the program does not know are listed with their identifier, so unexpected traffic stands out.

### Modbus tabs

In the SunSpec stage of J3068/2, each side can send Modbus messages through the J3072 pages. The program puts each message back together from its pages and lists it in hex:

- **Modbus EV to SE:** messages the EV sends.
- **Modbus SE to EV:** messages the SE sends.

After each message:

- **(CRC OK):** the Modbus CRC-16 matched.
- **(no valid Modbus CRC):** it did not.
- **(incomplete: a page is missing):** one of its pages never arrived.
- **(in progress):** more pages are still to come.

**Save** writes the tab's messages to a `.log` file.

## Saving logs

Click the **save** button (the floppy disk), choose a name, and pick a type. If you type a name without an extension, the type picked in the dialog decides it; a hex log is the default.

| Type | What is written | Opens again in this program |
|---|---|---|
| Hex log (`.log`, `.txt`) | Every frame as spaced hex, one per line, as received | Yes |
| ASCII bus log (`.asc`) | One line per frame with its time, identifier, data and checksum | Yes, with its times |
| pcap (`.pcap`) | One packet per frame, link type LIN (212) | Yes, with its times |

The save writes the frames of the file you opened, or everything received in the live session.

**Saving without times:** a log without times (plain hex or binary) has no times to write. Its frames are written 10 ms apart in the `.asc` and `.pcap` files, and the save message in the debug log says so.

**The pcap file and Wireshark:** Wireshark decodes the pcap file as LIN frames. In it:

- each frame's identifier and data are shown;
- a wrong checksum is flagged as a checksum error;
- a header without a response is marked "no slave response".

**Sharing a log:** a saved log can be sent to someone else and opened in their copy of the program, so a recording made at one site can be studied at another.

## Frame checks

### Valid and invalid frames

Every frame gets two checks:

1. **Identifier parity:** the protected identifier (PID) carries two parity bits over the 6-bit frame identifier. The program computes the PID from the identifier and compares it with the one received.
2. **Checksum:** the program computes the checksum and compares it with the last byte of the frame.
   - Frames 60 and 61 (0x3C, 0x3D) use the **classic** checksum, over the data bytes only.
   - All other frames use the **enhanced** checksum, over the PID and the data bytes.

A frame that passes both checks is **valid**: it is decoded and counted as valid. A frame that fails either is **invalid**: it is counted as invalid and shown red in the frame heading. It is not decoded, so the panels keep their previous values. Its debug entry shows both checksums and both PIDs.

### Headers without a response

A LIN header is sent by the master: a break, the sync byte 55, and the PID. A response should follow it.

When no response follows, the debug log shows **Header without response** with its bytes. This is not counted as a frame. Saved logs keep these headers:

- the hex log writes their bytes;
- the ASC log writes a comment;
- the pcap marks them "no slave response".

### Trash bytes

Bytes that do not belong to any frame are shown in the debug log as **Trash Bytes**. They are not counted as frames.

Trash bytes usually come from:

- a frame cut off at the start or end of a capture;
- noise on the line;
- a capture started in the middle of a frame.

### Frame types

The frame identifiers the program decodes:

| Identifier | Frame type |
|---|---|
| 0x00 | SeVersionList |
| 0x01 | EvVersionList |
| 0x02 | SeStatus |
| 0x03 | EvStatus |
| 0x04 | EvPresentCurrents |
| 0x05 | SeNomVoltages |
| 0x06 | SeMaxCurrents |
| 0x07 | EvMaxVoltages |
| 0x08 | EvMinVoltages |
| 0x09 | EvMaxMinCurrents |
| 0x0A | Cable Node |
| 0x0B | SeInfoList |
| 0x0C | EvInfoList |
| 0x0F | EvID |
| 0x10 | SeID |
| 0x15 | EvModeCtrl |
| 0x16 | SeModeCtrl |
| 0x17 | EvJ3072 |
| 0x18 | SeJ3072 |
| 0x19 | SeTargets1 |

Any other identifier is shown as "Unknown Frame" with its number. It is still checked and counted.

## Troubleshooting

### Nothing appears in live mode

Work through these in order:

1. **The port:** check that the port chosen is the LIN-Tool's. Unplug it and see which port disappears from the list.
2. **The wiring:** check that the Control Pilot and ground are connected.
3. **The debug window:** a port that could not be opened, or an adapter unplugged during the session, is reported there.
4. **Activity on the line:** LIN traffic starts only after the EV and SE begin talking. Plug the vehicle in, or wake it.

### Every frame is invalid

The file was probably opened in the wrong format. Open it again and pick another option in [The format dialog](#the-format-dialog). For example, choose **Spaces (36)** instead of **No Spaces (24)**.

### The times show frame numbers

The log has no times: it is a plain hex or binary log. Logs with times are `.asc`, pcap and timestamped hex captures. A live session always has times.

### A pcap is refused

The program reads only captures whose link type is LIN (212). The message names the link type the file has, for example 227 for CAN.

### The panels show values from earlier frames

This is expected. Each value is the latest one sent at or before the slider's frame, and the frame number next to it says where it came from. A frame type that is sent rarely keeps its older value until it is sent again.

## Glossary

| Term | Meaning |
|---|---|
| EV | Electric vehicle |
| SE | Supply equipment (the charger) |
| CP | Control Pilot, the wire that carries the LIN conversation |
| LIN | Local Interconnect Network, the bus protocol used on the Control Pilot |
| PID | Protected identifier: the 6-bit frame identifier plus two parity bits |
| Frame | A header (break, sync, PID) and its response (8 data bytes and a checksum) |
| Ver, Init, Op | The version, initialization and operation stages of the conversation |
| ID stage | The stage in which each side sends its identification (VIN, EVSE ID…) |
| Data stage | The stage in which each side sends its operating data |
| Control page | Page 0 of a multi-page frame; starts a cycle and describes its pages |
| CRC page | Page 251; carries the CRC-32 of the cycle's pages |
| J3072 pages | The pages that carry the J3072 settings (J3068/2) |
| Buffer frames | How many recent frames the Recent Data tab looks at |
| N/A | Not sent, or the sender's "not available" value |
