<!-- Copyright (c) 2026, Systems and Standards Group, Institute of Energy Conversion, University of Delaware -->
# Lin Control Pilot Parser and Interpreter
[![Tests](https://github.com/udv2g/Lin-Control-Pilot-Parser-and-Interpreter/actions/workflows/tests.yml/badge.svg)](https://github.com/udv2g/Lin-Control-Pilot-Parser-and-Interpreter/actions/workflows/tests.yml)

[SAE J3068](https://www.sae.org/search/?qt=j3068) interpretation\
CVORG / The University of Delaware   
By Colden Rother and Dr. Ejzak

## Introduction

![](README_images/LINGUI_Poster-1.png)

This project focuses on displaying Local Interconnected Network(LIN) protocol communications transmitted through the Control Pilot (CP) wire between an Electric Vehicle (EV) and Supply Equipment (SE). This is achieved by using the LIN-Tool (PCB), which directly reads Binary data from the CP wire. Users can connect to the LIN-Tool via USB, linking it to the serial port on their computer to interpret live LIN traffic through the provided GUI. The setup requires three connections: Control Pilot, Ground, and a USB connection to the serial port on the user's device. Using the GUI, users can interpret the LIN conversation in real time or from previously saved files between the EV and SE.

This is a hardware and software implementation of the communications is in the (LIN-CP) portion of [SAE J3068 series](https://en.wikipedia.org/wiki/SAE_J3068#Digital_Communication_for_AC_charging_%28LIN-CP%29).

---
## Recent Updates

- Added Support for SAE J3068, SAE J3068/1, and SAE J3068/2 [**NOTE** SAE J3068/2 may have bugs please report any that do not adhere to the standard this is currently under development] 
- CRC32 check for multiplexed frames implemented into debug log.
- Added support for Python Code Gen from [here](https://github.com/udv2g/saej3068-emulator/tree/slash2/code%20gen) (the `code gen` folder of the `slash2` branch of saej3068-emulator; see "PYTHON Usage" in that branch's README). Directions on how to change the parameters for what multiplexed frames are included and how to generate the code look at the link in the previous sentence. 

## Future Updates

- Make CRC32 check part of GUI to show matches and mismatches in color
- update GUI to be more user friendly
- add more to dropdown boxes as SAE J3068 series Standard progresses
---

## Software/GUI
The GUI has a multifunctional design to carry out a variety of tasks including parsing various LIN communication configurations from saved files, as well as live binary directly from CP line. The overall goal is to be able to interpret different communications and decisions being made between the EVSE during their synchronization.

### Prerequisites
There is 2 options for running this program.  <br><br>**1. [Only use if you have a Windows devices]** navigate to where you downloaded the program and double-click `dist\LIN-CP-Parser.exe`, a single executable for 64-bit (x64) Windows built from this source with PyInstaller (`main.spec`). This method doesn't require you to have any pre-downloaded items such as Python or specific libraries. <br>
<br>**2. [Non-Windows devices/Windows Development]** Before running the application, ensure you have the following installed on your system:

- **Python 3.10 or later**  
  This application was tested on [Python Version 3.13.5](https://www.python.org/downloads/).

- **PyQt5 and pyserial**  
  The GUI uses the PyQt5 framework, and `pyserial` for live serial data. Install both from the project directory:
  ```bash
  python -m pip install -r requirements.txt
  ```

- **Other Standard Libraries**  
  The code utilizes standard Python libraries such as `os`, `ctypes`, `re`, `copy`, `queue`, etc., which come with the standard Python distribution.

- **Tests (optional)**  
  The tests run the GUI headless on the logs in `Test_Files`; no serial port or LIN-Tool is needed:
  ```bash
  python -m pip install -r requirements-dev.txt
  python -m pytest tests
  ```
  GitHub runs the same tests on every push and pull request (`.github/workflows/tests.yml`): on Linux with Python 3.10 and 3.13, and on Windows and macOS with Python 3.13.

---

### Usage

**The full user guide is [docs/USER_GUIDE.md](docs/USER_GUIDE.md).** It explains every button, panel and tab, the file formats, live data, saving, and how frames are checked. The same guide is built into the program: press **F1** or click the **?** button at the right end of the toolbar, then pick a topic from the tree or search it.

Quick start:

1. Start the program: double-click `dist\LIN-CP-Parser.exe` on Windows, or run `python main.py`.
2. Click the file button (the first button) and open a log. A `.asc`, `.pcap` or `.pcapng` log, or a timestamped capture, opens with its times. For a hex or binary log, confirm the format the program suggests.
3. Drag the slider, or click it and use the arrow keys, to step through the frames. The panels show each value as it was at that frame.
4. To watch a vehicle and charger live, connect the LIN-Tool, click the live toggle (the third button) and choose its serial port.
5. Open the debug window (the second button) for the full decoded log, with search, copy and save.

---

## Lin Tool PCB
The hardware design is provided as a schematic and PCB layout that are in KiCad format. KiCad can be downloaded [here](https://www.kicad.org/). The PCB, as mentioned above, directly reads from the CP line and allows users to access these signals on their computer via the serial port.

To order the PCB, we recommend using [JLCPCB](https://jlcpcb.com/). JLCPCB not only prints your custom circuit board but also assembles all the components on the chip, provided they are compatible with their inventory. This design was made using their in stock parts at the time. Directions on how to order a PCB using a gerber file can be found [here](https://jlcpcb.com/help/article/how-do-I-place-a-layout-order). JLCPCB is a trusted PCB manufacturer and a cost-effective option. However, please note that the PCB will ship directly from China and may take up to a week to arrive.



### Parts List

| Quantity | Identifier  | Description       | Example Part Number(s) |
|----------|-------------|-------------------|------------------------|
| 1        | J1          | USB component     | C456014                |
| 1        | U1          | USB to serial chip | CH340B                 |
| 1        | U2          | Voltage doubler   | MAX1682                |
| 1        | U3          | LIN bus transceiver | TJA1021T               |
| 1        | U4          | LDO regulator     | AM51117                |
| 4        | C1,C4,C5,C6 | 10 uF Capacitors  | C96446                 |
| 3        | C2,C3,C7    | 0.1 uF Capacitors | C14663                 |
| 1        | R1          | 120Ω Resistor      | C22787                 |
| 1        | R2          | 510Ω Resistor      | C23193                 |

---

## LinTool Case

Small 3D printed case to protect PCB for Lab use. There is a normal wired case and a Coaxial cable case

**NOTE** you will need 4, 2-56 screws

These .stl files can be found in [Lin_tool_cases](Lin_tool_cases) folder withing this project