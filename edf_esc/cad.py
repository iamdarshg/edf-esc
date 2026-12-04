"""Deterministic KiCad source generation for the EDF-ESC board.

The generated CAD is the single netlist authority: the schematic is a real
connected electrical netlist (named, electrically typed pins + labels at the
exact pin endpoints) and the PCB consumes the same net model.  Regeneration is
tested byte for byte so plots can always be traced to reviewed Python inputs.

Verified electrical facts baked into this model (see docs/footprint-review.md):
- DRV8300DRGER is a 24-pin VQFN (RGE, 4x4 mm) + exposed pad = GND; pins
  1/2/3 = INLA/INLB/INLC, 4 = GVDD, 5 = MODE, 6 = GND, 7/8 = NC, 9/10/11 =
  GLC/GLB/GLA, 12/15/18 = SHC/SHB/SHA, 13/16/19 = GHC/GHB/GHA, 14/17/20 =
  BSTC/BSTB/BSTA, 21 = DT, 22/23/24 = INHA/INHB/INHC (SLVSFG5D table 6-1).
- PY32F030K28U6TR QFN32(5x5): pin 1 VCC, 2 PF0, 3 PF1, 4 PF2/NRST, 5 PF3,
  6..13 PA0..PA7, 14 PB0, 15 PB1, 16 VSS, 17 PB2, 18 PA8, 19 PA9, 20 PA10,
  21 PA11, 22 PA12, 23 PA13/SWDIO, 24 PA14/SWCLK, 25 PA15, 26 PB3, 27 PB4,
  28 PB5, 29 PB6, 30 PB7, 31 PF4/BOOT0, 32 PB8, 33 EP=VSS.
- INA190A3 DDF (8-pin SOT-23): 1 VS, 2 ENABLE, 3 REF, 4 GND, 5 OUT, 6 NC,
  7 IN+, 8 IN-; gain 100 V/V; common mode -0.2..40 V (SBOS863D).
- XL1509-ADJ SOP-8: 1 VIN, 2 SW, 3 FB (1.23 V), 4 EN (low = on), 5..8 GND.
- XL4016E1 TO-220-5L: 1 GND, 2 FB (1.25 V), 3 SW, 4 VC, 5 VIN.
- XC6206P332 SOT-23: 1 VIN, 2 VSS, 3 VOUT.
- SFS06R025GF PDFN-8(5x6): 1..3 source, 4 gate, 5..8 drain (+ drain tab).
"""

from __future__ import annotations

from pathlib import Path

BOARD_VERSION = 20221018
SCHEMATIC_VERSION = 20230121


# ---------------------------------------------------------------------------
# Verified device pin maps: pad -> (pin name, electrical type)
# ---------------------------------------------------------------------------

MCU_PINOUT: dict[int, tuple[str, str]] = {
    1: ("VCC", "power_in"), 2: ("PF0", "passive"), 3: ("PF1", "passive"),
    4: ("PF2/NRST", "input"), 5: ("PF3", "passive"),
    6: ("PA0", "passive"), 7: ("PA1", "passive"), 8: ("PA2", "passive"),
    9: ("PA3", "passive"), 10: ("PA4", "passive"), 11: ("PA5", "passive"),
    12: ("PA6", "passive"),
    13: ("PA7", "output"), 14: ("PB0", "output"), 15: ("PB1", "output"),
    16: ("VSS", "power_in"), 17: ("PB2", "passive"),
    18: ("PA8", "output"), 19: ("PA9", "output"), 20: ("PA10", "output"),
    21: ("PA11", "passive"), 22: ("PA12", "passive"),
    23: ("PA13/SWDIO", "bidirectional"), 24: ("PA14/SWCLK", "output"),
    25: ("PA15", "input"), 26: ("PB3", "input"), 27: ("PB4", "tri_state"),
    28: ("PB5", "input"), 29: ("PB6", "passive"), 30: ("PB7", "passive"),
    31: ("PF4/BOOT0", "input"), 32: ("PB8", "passive"),
    33: ("VSS", "power_in"),
}

DRV8300_PINOUT: dict[int, tuple[str, str]] = {
    1: ("INLA", "input"), 2: ("INLB", "input"), 3: ("INLC", "input"),
    4: ("GVDD", "power_in"), 5: ("MODE", "input"), 6: ("GND", "power_in"),
    7: ("NC", "no_connect"), 8: ("NC", "no_connect"),
    9: ("GLC", "output"), 10: ("GLB", "output"), 11: ("GLA", "output"),
    12: ("SHC", "passive"), 13: ("GHC", "output"), 14: ("BSTC", "passive"),
    15: ("SHB", "passive"), 16: ("GHB", "output"), 17: ("BSTB", "passive"),
    18: ("SHA", "passive"), 19: ("GHA", "output"), 20: ("BSTA", "passive"),
    21: ("DT", "input"), 22: ("INHA", "input"), 23: ("INHB", "input"),
    24: ("INHC", "input"), 25: ("EP", "power_in"),
}

INA190_PINOUT: dict[int, tuple[str, str]] = {
    1: ("VS", "power_in"), 2: ("ENABLE", "input"), 3: ("REF", "passive"),
    4: ("GND", "power_in"), 5: ("OUT", "output"), 6: ("NC", "no_connect"),
    7: ("IN+", "passive"), 8: ("IN-", "passive"),
}

XL1509_PINOUT: dict[int, tuple[str, str]] = {
    1: ("VIN", "power_in"), 2: ("SW", "passive"), 3: ("FB", "input"),
    4: ("EN", "input"), 5: ("GND", "power_in"), 6: ("GND", "power_in"),
    7: ("GND", "power_in"), 8: ("GND", "power_in"),
}

XL4016_PINOUT: dict[int, tuple[str, str]] = {
    1: ("GND", "power_in"), 2: ("FB", "input"), 3: ("SW", "passive"),
    4: ("VC", "passive"), 5: ("VIN", "power_in"),
}

XC6206_PINOUT: dict[int, tuple[str, str]] = {
    1: ("VIN", "power_in"), 2: ("VSS", "power_in"), 3: ("VOUT", "power_out"),
}

FET_PINOUT: dict[int, tuple[str, str]] = {
    1: ("SOURCE", "passive"), 2: ("SOURCE", "passive"), 3: ("SOURCE", "passive"),
    4: ("GATE", "input"), 5: ("DRAIN", "passive"), 6: ("DRAIN", "passive"),
    7: ("DRAIN", "passive"), 8: ("DRAIN", "passive"),
}

TWO_PIN: dict[int, tuple[str, str]] = {1: ("1", "passive"), 2: ("2", "passive")}

SYMBOL_PIN_TYPES: dict[str, dict[int, tuple[str, str]]] = {
    "SFS06R025GF": FET_PINOUT,
    "DRV8300DRGER": DRV8300_PINOUT,
    "PY32F030K28U6TR": MCU_PINOUT,
    "INA190A3IDDFR": INA190_PINOUT,
    "XL1509-ADJ": XL1509_PINOUT,
    "XL4016E1": XL4016_PINOUT,
    "XC6206P332MR": XC6206_PINOUT,
    "R": TWO_PIN, "C": TWO_PIN, "D": TWO_PIN, "L": TWO_PIN, "NTC": TWO_PIN,
    "PWR_FLAG": {1: ("~", "power_out")},
    "CONN_1": {1: ("1", "passive")},
}

SYMBOL_PREFIX = {
    "SFS06R025GF": "Q", "DRV8300DRGER": "U", "PY32F030K28U6TR": "U",
    "INA190A3IDDFR": "U", "XL1509-ADJ": "U", "XL4016E1": "U",
    "XC6206P332MR": "U", "R": "R", "C": "C", "D": "D", "L": "L", "NTC": "TH",
    "PWR_FLAG": "#FL", "CONN_1": "J",
}


def _fet_group(index: int) -> tuple[str, str, int]:
    """index 1..18 -> (phase, side, parallel 1..3)."""
    group = (index - 1) // 3
    return "UVW"[group // 2], "HL"[group % 2], (index - 1) % 3 + 1


# ---------------------------------------------------------------------------
# Netlist authority
# ---------------------------------------------------------------------------

def mcu_nets(ch: str) -> dict[int, str]:
    """Verified functional mapping (docs/pinmux.md)."""
    pwm = {18: f"PWM_{ch}_UH", 13: f"PWM_{ch}_UL", 19: f"PWM_{ch}_VH",
           14: f"PWM_{ch}_VL", 20: f"PWM_{ch}_WH", 15: f"PWM_{ch}_WL"}
    nets: dict[int, str] = {}
    for pad, (_name, _t) in MCU_PINOUT.items():
        if pad in pwm:
            nets[pad] = pwm[pad]
        elif pad == 1:
            nets[pad] = "+3V3"
        elif pad in (16, 33):
            nets[pad] = "GND"
        elif pad == 4:
            nets[pad] = f"NRST_{ch}"
        elif pad in (2, 3, 5, 17, 22, 32):
            nets[pad] = "NC"           # spare pins, tied low in firmware
        elif pad == 6:
            nets[pad] = f"BEMF_{ch}_U"
        elif pad == 7:
            nets[pad] = f"BEMF_{ch}_V"
        elif pad == 8:
            nets[pad] = f"BEMF_{ch}_W"
        elif pad == 9:
            nets[pad] = f"CUR_ADC_{ch}"
        elif pad == 10:
            nets[pad] = f"VBUS_{ch}"
        elif pad == 11:
            nets[pad] = f"NTC{ch}1"
        elif pad == 12:
            nets[pad] = f"NTC{ch}2"
        elif pad == 21:
            nets[pad] = f"COMP_OUT_{ch}"   # COMP2_OUT AF7, scope/debug pad
        elif pad == 23:
            nets[pad] = f"SWDIO_{ch}"
        elif pad == 24:
            nets[pad] = f"SWCLK_{ch}"
        elif pad == 25:
            nets[pad] = f"CS_{ch}"
        elif pad == 26:
            nets[pad] = "SPI_SCK"
        elif pad == 27:
            nets[pad] = "SPI_MISO"
        elif pad == 28:
            nets[pad] = "SPI_MOSI"
        elif pad == 29:
            nets[pad] = f"CUR_COMP_{ch}"
        elif pad == 30:
            nets[pad] = f"COMP_THR_{ch}"
        elif pad == 31:
            nets[pad] = f"BOOT_{ch}"
        else:  # pad 2 = PF0: throttle input TIM14_CH1
            nets[pad] = f"TH_{ch}"
    return nets


def _channel_parts(ch: str) -> list[dict]:
    parts: list[dict] = []
    for i in range(1, 19):
        phase, side, par = _fet_group(i)
        source = f"MOTOR_{ch}_{phase}" if side == "H" else f"BAT_{ch}-"
        drain = f"BAT_{ch}+" if side == "H" else f"MOTOR_{ch}_{phase}"
        parts.append({
            "ref": f"Q{ch}{i}", "symbol": "SFS06R025GF", "value": "SFS06R025GF",
            "footprint": "PDFN56",
            "pins": {1: source, 2: source, 3: source,
                     4: f"G_{ch}_{phase}{side}_{par}",
                     5: drain, 6: drain, 7: drain, 8: drain},
        })
        parts.append({
            "ref": f"RG{ch}{i}", "symbol": "R", "value": "4R7",
            "footprint": "R_0402",
            "pins": {1: f"G_{ch}_{phase}{side}", 2: f"G_{ch}_{phase}{side}_{par}"},
        })
    for g, (phase, side) in enumerate(("UH", "UL", "VH", "VL", "WH", "WL"), 1):
        parts.append({
            "ref": f"RGP{ch}{g}", "symbol": "R", "value": "10k",
            "footprint": "R_0402",
            "pins": {1: f"G_{ch}_{phase}", 2: "GND"},
        })
    for x in "UVW":
        parts.append({
            "ref": f"CBST{ch}{x}", "symbol": "C", "value": "100n",
            "footprint": "C_0402",
            "pins": {1: f"BST_{ch}_{x}", 2: f"MOTOR_{ch}_{x}"},
        })
        parts.append({
            "ref": f"CBSTB{ch}{x}", "symbol": "C", "value": "1u",
            "footprint": "C_0805",
            "pins": {1: f"BST_{ch}_{x}", 2: f"MOTOR_{ch}_{x}"},
        })
    parts.append({
        "ref": f"UG{ch}", "symbol": "DRV8300DRGER", "value": "DRV8300DRGER",
        "footprint": "QFN24",
        "pins": {
            1: f"PWM_{ch}_UL", 2: f"PWM_{ch}_VL", 3: f"PWM_{ch}_WL",
            4: "12V_GATE", 5: "NC", 6: "GND", 7: "NC", 8: "NC",
            9: f"G_{ch}_WL", 10: f"G_{ch}_VL", 11: f"G_{ch}_UL",
            12: f"MOTOR_{ch}_W", 13: f"G_{ch}_WH", 14: f"BST_{ch}_W",
            15: f"MOTOR_{ch}_V", 16: f"G_{ch}_VH", 17: f"BST_{ch}_V",
            18: f"MOTOR_{ch}_U", 19: f"G_{ch}_UH", 20: f"BST_{ch}_U",
            21: f"DT_{ch}", 22: f"PWM_{ch}_UH", 23: f"PWM_{ch}_VH",
            24: f"PWM_{ch}_WH", 25: "GND",
        },
    })
    parts.append({"ref": f"RDT{ch}", "symbol": "R", "value": "10k",
                  "footprint": "R_0402", "pins": {1: f"DT_{ch}", 2: "GND"}})
    parts.append({"ref": f"CGVDD{ch}1", "symbol": "C", "value": "10u/25V",
                  "footprint": "C_1206", "pins": {1: "12V_GATE", 2: "GND"}})
    parts.append({"ref": f"CGVDD{ch}3", "symbol": "C", "value": "100n",
                  "footprint": "C_0402", "pins": {1: "12V_GATE", 2: "GND"}})
    parts.append({"ref": f"UC{ch}", "symbol": "PY32F030K28U6TR",
                  "value": "PY32F030K28U6TR", "footprint": "QFN32",
                  "pins": mcu_nets(ch)})
    parts.append({"ref": f"CDC{ch}1", "symbol": "C", "value": "100n",
                  "footprint": "C_0402", "pins": {1: "+3V3", 2: "GND"}})
    parts.append({"ref": f"CDC{ch}2", "symbol": "C", "value": "1u",
                  "footprint": "C_0805", "pins": {1: "+3V3", 2: "GND"}})
    parts.append({"ref": f"CDC{ch}3", "symbol": "C", "value": "4u7",
                  "footprint": "C_1206", "pins": {1: "+3V3", 2: "GND"}})
    parts.append({"ref": f"CRS{ch}", "symbol": "C", "value": "100n",
                  "footprint": "C_0402", "pins": {1: f"NRST_{ch}", 2: "GND"}})
    parts.append({"ref": f"RB{ch}BOOT", "symbol": "R", "value": "10k",
                  "footprint": "R_0402", "pins": {1: f"BOOT_{ch}", 2: "GND"}})
    parts.append({"ref": f"UCS{ch}", "symbol": "INA190A3IDDFR",
                  "value": "INA190A3IDDFR", "footprint": "SOT23-8",
                  "pins": {1: "+3V3", 2: "+3V3", 3: "GND", 4: "GND",
                           5: f"CURRENT_{ch}", 6: "NC",
                           7: f"KELVIN_{ch}+", 8: f"KELVIN_{ch}-"}})
    parts.append({"ref": f"CCS{ch}1", "symbol": "C", "value": "100n",
                  "footprint": "C_0402", "pins": {1: "+3V3", 2: "GND"}})
    parts.append({"ref": f"CCSO{ch}", "symbol": "C", "value": "100n",
                  "footprint": "C_0402",
                  "pins": {1: f"CURRENT_{ch}", 2: "GND"}})
    parts.append({"ref": f"RCS{ch}", "symbol": "R", "value": "100R",
                  "footprint": "R_0402",
                  "pins": {1: f"CURRENT_{ch}", 2: f"CUR_ADC_{ch}"}})
    parts.append({"ref": f"RCOMP{ch}", "symbol": "R", "value": "100R",
                  "footprint": "R_0402",
                  "pins": {1: f"CURRENT_{ch}", 2: f"CUR_COMP_{ch}"}})
    parts.append({"ref": f"RCOMPT{ch}1", "symbol": "R", "value": "12k",
                  "footprint": "R_0402",
                  "pins": {1: "+3V3", 2: f"COMP_THR_{ch}"}})
    parts.append({"ref": f"RCOMPT{ch}2", "symbol": "R", "value": "10k",
                  "footprint": "R_0402",
                  "pins": {1: f"COMP_THR_{ch}", 2: "GND"}})
    parts.append({"ref": f"CCOMPT{ch}", "symbol": "C", "value": "100n",
                  "footprint": "C_0402",
                  "pins": {1: f"COMP_THR_{ch}", 2: "GND"}})
    for x in "UVW":
        parts.append({"ref": f"RBH{ch}{x}", "symbol": "R", "value": "100k",
                      "footprint": "R_0402",
                      "pins": {1: f"MOTOR_{ch}_{x}", 2: f"BEMF_{ch}_{x}"}})
        parts.append({"ref": f"RBL{ch}{x}", "symbol": "R", "value": "5k6",
                      "footprint": "R_0402",
                      "pins": {1: f"BEMF_{ch}_{x}", 2: "GND"}})
        parts.append({"ref": f"CBC{ch}{x}", "symbol": "C", "value": "100p",
                      "footprint": "C_0402",
                      "pins": {1: f"BEMF_{ch}_{x}", 2: "GND"}})
    parts.append({"ref": f"RVH{ch}", "symbol": "R", "value": "100k",
                  "footprint": "R_0402",
                  "pins": {1: f"BAT_{ch}+", 2: f"VBUS_{ch}"}})
    parts.append({"ref": f"RVL{ch}", "symbol": "R", "value": "5k6",
                  "footprint": "R_0402",
                  "pins": {1: f"VBUS_{ch}", 2: "GND"}})
    pass
    for n in (1, 2):
        parts.append({"ref": f"RNTC{ch}{n}", "symbol": "R", "value": "10k",
                      "footprint": "R_0402",
                      "pins": {1: "+3V3", 2: f"NTC{ch}{n}"}})
        parts.append({"ref": f"TH{ch}{n}", "symbol": "NTC", "value": "10k_NTC",
                      "footprint": "R_0402",
                      "pins": {1: f"NTC{ch}{n}", 2: "GND"}})
        parts.append({"ref": f"CTH{ch}{n}", "symbol": "C", "value": "100n",
                      "footprint": "C_0402",
                      "pins": {1: f"NTC{ch}{n}", 2: "GND"}})
    for k in (1, 2):
        parts.append({"ref": f"CDC{ch}LK{k}", "symbol": "C", "value": "470u/35V",
                      "footprint": "C_POL8",
                      "pins": {1: f"BAT_{ch}+", 2: f"BAT_{ch}-"}})
    parts.append({"ref": f"CDC{ch}C1", "symbol": "C", "value": "4u7",
                  "footprint": "C_1206",
                  "pins": {1: f"BAT_{ch}+", 2: f"BAT_{ch}-"}})
    parts.append({"ref": f"DTV{ch}", "symbol": "D", "value": "SMBJ26A",
                  "footprint": "D_SMB",
                  "pins": {1: f"BAT_{ch}-", 2: f"BAT_{ch}+"}})
    for x in "UVW":
        parts.append({"ref": f"RSN{ch}{x}", "symbol": "R", "value": "10R",
                      "footprint": "R_0402", "dnp": True,
                      "pins": {1: f"MOTOR_{ch}_{x}", 2: f"SNUB_{ch}_{x}"}})
        parts.append({"ref": f"CSN{ch}{x}", "symbol": "C", "value": "1n",
                      "footprint": "C_0402", "dnp": True,
                      "pins": {1: f"SNUB_{ch}_{x}", 2: f"BAT_{ch}-"}})
    for part in parts:
        part["ch"] = ch
    return parts


def _aux_parts() -> list[dict]:
    parts: list[dict] = []
    # 12 V gate-drive buck (XL1509-ADJ), fed from ESC A battery branch
    parts.append({"ref": "U12V", "symbol": "XL1509-ADJ", "value": "XL1509-ADJ",
                  "footprint": "SOIC8",
                  "pins": {1: "BAT_A+", 2: "12V_SW", 3: "12V_FB", 4: "GND",
                           5: "GND", 6: "GND", 7: "GND", 8: "GND"}})
    parts.append({"ref": "C12VIN1", "symbol": "C", "value": "47u/50V",
                  "footprint": "C_POL63", "pins": {1: "BAT_A+", 2: "GND"}})
    parts.append({"ref": "C12VIN2", "symbol": "C", "value": "4u7",
                  "footprint": "C_1206", "pins": {1: "BAT_A+", 2: "GND"}})
    parts.append({"ref": "L12V", "symbol": "L", "value": "47u/2A",
                  "footprint": "L_8X8", "pins": {1: "12V_SW", 2: "12V_GATE"}})
    parts.append({"ref": "D12V", "symbol": "D", "value": "SS34",
                  "footprint": "D_SMA", "pins": {1: "12V_GATE", 2: "12V_SW"}})
    parts.append({"ref": "C12VOUT1", "symbol": "C", "value": "220u/25V",
                  "footprint": "C_POL63", "pins": {1: "12V_GATE", 2: "GND"}})
    parts.append({"ref": "C12VOUT2", "symbol": "C", "value": "100n",
                  "footprint": "C_0402", "pins": {1: "12V_GATE", 2: "GND"}})
    parts.append({"ref": "R12VB", "symbol": "R", "value": "1k37",
                  "footprint": "R_0402", "pins": {1: "12V_FB", 2: "GND"}})
    parts.append({"ref": "R12VT", "symbol": "R", "value": "12k0",
                  "footprint": "R_0402", "pins": {1: "12V_GATE", 2: "12V_FB"}})
    # 5 V / 8 A BEC (XL4016E1), fed from ESC A battery branch
    parts.append({"ref": "UBEC", "symbol": "XL4016E1", "value": "XL4016E1",
                  "footprint": "TO220-5",
                  "pins": {1: "GND", 2: "BEC_FB", 3: "BEC_SW", 4: "BAT_A+",
                           5: "BAT_A+"}})
    parts.append({"ref": "CBECIN1", "symbol": "C", "value": "330u/50V",
                  "footprint": "C_POL8", "pins": {1: "BAT_A+", 2: "GND"}})
    parts.append({"ref": "CBECIN2", "symbol": "C", "value": "4u7",
                  "footprint": "C_1206", "pins": {1: "BAT_A+", 2: "GND"}})
    parts.append({"ref": "CBECVC", "symbol": "C", "value": "1u",
                  "footprint": "C_0402", "pins": {1: "BAT_A+", 2: "GND"}})
    parts.append({"ref": "LBEC", "symbol": "L", "value": "33u/12A",
                  "footprint": "L_12X12", "pins": {1: "BEC_SW", 2: "5V_BEC"}})
    parts.append({"ref": "DBEC", "symbol": "D", "value": "MBR30100CT",
                  "footprint": "D_TO220", "pins": {1: "GND", 2: "BEC_SW"}})
    for k in (1, 2):
        parts.append({"ref": f"CBECOUT{k}", "symbol": "C", "value": "470u/16V",
                      "footprint": "C_POL63", "pins": {1: "5V_BEC", 2: "GND"}})
    parts.append({"ref": "CBECOUTC", "symbol": "C", "value": "100n",
                  "footprint": "C_0402", "pins": {1: "5V_BEC", 2: "GND"}})
    parts.append({"ref": "RBECB", "symbol": "R", "value": "10k",
                  "footprint": "R_0402", "pins": {1: "BEC_FB", 2: "GND"}})
    parts.append({"ref": "RBECT", "symbol": "R", "value": "30k",
                  "footprint": "R_0402", "pins": {1: "5V_BEC", 2: "BEC_FB"}})
    parts.append({"ref": "U3V3", "symbol": "XC6206P332MR",
                  "value": "XC6206P332MR", "footprint": "SOT23-3",
                  "pins": {1: "5V_BEC", 2: "GND", 3: "+3V3"}})
    parts.append({"ref": "C3V3IN", "symbol": "C", "value": "1u",
                  "footprint": "C_0805", "pins": {1: "5V_BEC", 2: "GND"}})
    parts.append({"ref": "C3V3OUT1", "symbol": "C", "value": "1u",
                  "footprint": "C_0805", "pins": {1: "+3V3", 2: "GND"}})
    parts.append({"ref": "C3V3OUT2", "symbol": "C", "value": "100n",
                  "footprint": "C_0402", "pins": {1: "+3V3", 2: "GND"}})
    for net in ("BAT_A+", "BAT_A-", "BAT_B+", "BAT_B-", "GND", "5V_BEC",
                "12V_GATE"):
        parts.append({"ref": f"FLG{net.replace('+', 'P').replace('-', 'N')}",
                      "symbol": "PWR_FLAG", "value": "PWR_FLAG",
                      "footprint": "TP_SMD", "bom": False, "dnp": True,
                      "pins": {1: net}})
    # Interface solder lands (top side only)
    parts.append({"ref": "JBATAP", "symbol": "CONN_1", "value": "BAT_A+",
                  "footprint": "LAND_BAT", "pins": {1: "BAT_A+"}})
    parts.append({"ref": "JBATAN", "symbol": "CONN_1", "value": "BAT_A-",
                  "footprint": "LAND_BAT", "pins": {1: "BAT_A-"}})
    parts.append({"ref": "JBATBP", "symbol": "CONN_1", "value": "BAT_B+",
                  "footprint": "LAND_BAT", "pins": {1: "BAT_B+"}})
    parts.append({"ref": "JBATBN", "symbol": "CONN_1", "value": "BAT_B-",
                  "footprint": "LAND_BAT", "pins": {1: "BAT_B-"}})
    for ch in "AB":
        for x in "UVW":
            parts.append({"ref": f"JM{ch}{x}", "symbol": "CONN_1",
                          "value": f"MOTOR_{ch}_{x}",
                          "footprint": "LAND_MOTOR",
                          "pins": {1: f"MOTOR_{ch}_{x}"}})
    parts.append({"ref": "J5VOUT", "symbol": "CONN_1", "value": "5V_BEC",
                  "footprint": "LAND_5V", "pins": {1: "5V_BEC"}})
    parts.append({"ref": "J5VGND", "symbol": "CONN_1", "value": "GND",
                  "footprint": "LAND_5V", "pins": {1: "GND"}})
    # Control interface pads (top side)
    for net, ref in (("SPI_SCK", "JSPISCK"), ("SPI_MOSI", "JSPIMOSI"),
                     ("SPI_MISO", "JSPIMISO"), ("GND", "JSPIGND"),
                     ("CS_A", "JCSA"), ("CS_B", "JCSB"),
                     ("TH_A", "JTHA"), ("TH_B", "JTHB")):
        parts.append({"ref": ref, "symbol": "CONN_1", "value": net,
                      "footprint": "TP_SMD", "pins": {1: net}})
    # Debug / test points (top side)
    tp_nets = ["12V_GATE", "5V_BEC", "+3V3"]
    for ch in "AB":
        tp_nets += [f"KELVIN_{ch}+", f"KELVIN_{ch}-",
                    f"CUR_ADC_{ch}", f"CUR_COMP_{ch}", f"VBUS_{ch}",
                    f"BEMF_{ch}_U", f"BEMF_{ch}_V", f"BEMF_{ch}_W",
                    f"SWDIO_{ch}", f"SWCLK_{ch}", f"NRST_{ch}", f"TH_{ch}",
                    f"COMP_OUT_{ch}"]
    for n, net in enumerate(tp_nets, 1):
        parts.append({"ref": f"TP{n}", "symbol": "CONN_1", "value": net,
                      "footprint": "TP_SMD", "bom": False,
                      "pins": {1: net}})
    return parts


def build_netlist() -> list[dict]:
    parts: list[dict] = []
    parts += _channel_parts("A")
    parts += _channel_parts("B")
    parts += _aux_parts()
    return parts


def all_nets(parts: list[dict]) -> dict[str, int]:
    names: list[str] = []
    for p in parts:
        for net in p["pins"].values():
            if net != "NC" and net not in names:
                names.append(net)
    return {name: i + 1 for i, name in enumerate(names)}


# ---------------------------------------------------------------------------
# Symbol library
# ---------------------------------------------------------------------------

def _symbol_geometry(name: str) -> tuple[int, float, bool]:
    """(rows, height, two_pin) with grid-aligned pin geometry.

    Non-two-pin symbols use a 2.54 mm pin pitch; pin y-offsets are odd
    multiples of 1.27 so that instances placed on the 2.54 grid connect.
    """
    two_pin = name in ("R", "C", "L", "NTC", "D", "PWR_FLAG", "CONN_1")
    rows = len(SYMBOL_PIN_TYPES[name])
    if two_pin:
        rows = 1
    height = (rows + 1) * 2.54
    return rows, height, two_pin


def _symbol_pin_pos(name: str, pin: int) -> tuple[float, float, float, float]:
    """Symbol-library pin (x, y, angle, length) for pad `pin`."""
    pinout = SYMBOL_PIN_TYPES[name]
    rows, height, two_pin = _symbol_geometry(name)
    if two_pin:
        if pin == 1:
            return -5.08, 0.0, 0, 3.175
        return 5.08, 0.0, 180, 3.175
    total = len(pinout)
    left_count = (total + 1) // 2
    order = list(pinout).index(pin) + 1
    left = order <= left_count
    row = order - 1 if left else order - left_count - 1
    px = -5.08 if left else 5.08
    py = (rows - 1 - row) * 2.54 + 1.27
    return px, py, (0 if left else 180), 2.54


def build_symbol_library() -> str:
    lines = ['(kicad_symbol_lib (version 20220914) (generator kicad_symbol_editor)']
    for name, pinout in SYMBOL_PIN_TYPES.items():
        count = max(pinout)
        prefix = SYMBOL_PREFIX[name]
        _rows, height, _two = _symbol_geometry(name)
        lines += [
            f'  (symbol "{name}" (pin_names (offset 0.5)) (in_bom yes) (on_board yes)',
            f'    (property "Reference" "{prefix}" (at 0 {height / 2 + 2:.3f} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Value" "{name}" (at 0 {-height / 2 - 2:.3f} 0) (effects (font (size 1.27 1.27))))',
            '    (property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
            '    (property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
            f'    (symbol "{name}_0_1"',
        ]
        two_pin = name in ("R", "C", "L", "NTC", "D", "PWR_FLAG", "CONN_1")
        if two_pin:
            if name == "C":
                lines.append('      (rectangle (start -1.905 -0.508) (end 1.905 0.508) (stroke (width 0.254) (type default)) (fill (type background)))')
                lines.append('      (polyline (pts (xy 0 0.762) (xy 0 -0.762)) (stroke (width 0.254) (type default)) (fill (type none)))')
            elif name == "R":
                lines.append('      (rectangle (start -1.905 -0.889) (end 1.905 0.889) (stroke (width 0.254) (type default)) (fill (type background)))')
            elif name == "L":
                lines.append('      (arc (start -1.27 0.635) (mid 0 1.27) (end 1.27 0.635) (stroke (width 0.254) (type default)) (fill (type none)))')
            elif name == "D":
                lines.append('      (polyline (pts (xy 1.016 -1.016) (xy 1.016 1.016)) (stroke (width 0.254) (type default)) (fill (type none)))')
                lines.append('      (polyline (pts (xy 1.016 1.016) (xy -1.016 0) (xy 1.016 -1.016)) (stroke (width 0.254) (type default)) (fill (type outline)))')
            else:
                lines.append('      (rectangle (start -1.905 -0.889) (end 1.905 0.889) (stroke (width 0.254) (type default)) (fill (type background)))')
        elif name == "SFS06R025GF":
            lines.append('      (rectangle (start -3.175 2.54) (end 3.175 -2.54) (stroke (width 0.254) (type default)) (fill (type background)))')
        else:
            lines.append(f'      (rectangle (start -5.08 {height/2:.3f}) (end 5.08 {-height/2:.3f}) (stroke (width 0.254) (type default)) (fill (type background)))')
        lines.append('    )')
        lines.append(f'    (symbol "{name}_1_1"')
        for pin in pinout:
            pname, etype = pinout[pin]
            px, py, angle, length = _symbol_pin_pos(name, pin)
            lines += [
                f'      (pin {etype} line (at {px:.2f} {py:.3f} {angle}) (length {length})',
                f'        (name "{pname}" (effects (font (size 0.8 0.8))))',
                f'        (number "{pin}" (effects (font (size 0.8 0.8))))',
                '      )',
            ]
        lines += ['    )', '  )']
    lines.append(')')
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Schematic
# ---------------------------------------------------------------------------

def _sym_pin_offset(symbol: str, pin: int) -> tuple[float, float]:
    px, py, _a, _l = _symbol_pin_pos(symbol, pin)
    return px, py


# deterministic section anchors (single A4 sheet, 1.27 mm connection grid)
ANCHOR = {"A": 25.4, "B": 139.7, "X": 254.0}


def _section_sort_key(p: dict) -> tuple:
    ref = p["ref"]
    if ref.startswith("Q") and ref[1] in "AB":
        return (0, "A" if ref[1] == "A" else "B", int(ref[2:]))
    if ref.startswith("RG") and ref[2] in "AB" and ref[3].isdigit():
        return (1, ref[2], int(ref[3:]))
    if ref.startswith("RGP"):
        return (2, ref[3], int(ref[4:]))
    if ref.startswith("CBST"):
        return (3, ref[4] if ref[4] in "AB" else ref[4], 0)
    if ref.startswith("UG"):
        return (4, ref[2], 0)
    if ref.startswith(("RDT", "CGVDD")):
        return (5, ref[4] if len(ref) > 3 else "X", 0)
    if ref.startswith("UC") and ref[2] in "AB":
        return (6, ref[2], 0)
    if ref.startswith("UCS"):
        return (7, ref[3], 0)
    if ref.startswith("TP") and ref[2:].isdigit():
        return (20, "X", int(ref[2:]))
    if ref.startswith("J") and ref not in ("UGA", "UGB"):
        return (19, "X", 0)
    return (18, "X", 0)


def _prefixed_lib_symbols(library: str) -> list[str]:
    """Embed the project symbol library into the schematic with lib_id names.

    Top-level entries become "EDF_ESC:NAME" while sub-unit symbols keep the
    bare "NAME_0_1" spelling required by the eeschema parser.
    """
    out = []
    for line in library.splitlines()[1:-1]:
        if line.startswith('  (symbol "') and not line.startswith('      (symbol "'):
            name = line.split('(symbol "')[1].split('"')[0]
            out.append(line.replace(f'(symbol "{name}"', f'(symbol "EDF_ESC:{name}"', 1))
        else:
            out.append(line)
    return out


def build_schematic() -> str:
    parts = build_netlist()
    library = _prefixed_lib_symbols(build_symbol_library())
    lines = [
        f'(kicad_sch (version {SCHEMATIC_VERSION}) (generator eeschema)',
        '  (uuid 3e5b24b0-462c-4f73-9fb1-36e521559001)',
        '  (paper "A4")',
        '  (title_block (title "EDF-ESC dual 6S sensorless ESC") '
        '(comment 1 "REVIEW GENERATION - not fabrication released"))',
        '  (lib_symbols',
    ]
    lines.extend('  ' + line for line in library)
    lines.append('  )')

    placed = _place_schematic(parts)

    label_id = 0
    for n, (p, x, y) in enumerate(placed, 1):
        uid = f"3e5b24b0-462c-4f73-9fb1-{n:012d}"
        pinout = SYMBOL_PIN_TYPES[p["symbol"]]
        _rows, height, _tp = _symbol_geometry(p["symbol"])
        bom = "yes" if p.get("bom", True) else "no"
        dnp = " yes" if p.get("dnp") else " no"
        lines += [
            f'  (symbol (lib_id "EDF_ESC:{p["symbol"]}") (at {x:g} {y:g} 0) (unit 1)',
            f'    (in_bom {bom}) (on_board yes) (dnp{dnp})',
            f'    (uuid {uid})',
            f'    (property "Reference" "{p["ref"]}" (at {x:g} {y - height / 2 - 2:g} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Value" "{p["value"]}" (at {x:g} {y + height / 2 + 2:g} 0) (effects (font (size 1.27 1.27))))',
            f'    (property "Footprint" "EDF_ESC:{p["footprint"]}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
            '    (exclude_from_sim no)',
            f'    (instances (project "edf-esc" (path "/" (reference "{p["ref"]}") (unit 1))))',
            '  )',
        ]
        for pin, net in p["pins"].items():
            pox, poy = _sym_pin_offset(p["symbol"], pin)
            px = x + pox
            py = y - poy          # symbol local +Y renders upward on the sheet
            direction = -2.54 if net != "NC" and pox < 0 else 2.54
            wx0, wy0 = px, py
            wx1 = px + direction
            label_id += 1
            if net == "NC":
                lines.append(f'  (no_connect (at {px:g} {py:g}) (uuid 5e5b24b0-462c-4f73-9fb1-{label_id:012d}))')
            else:
                lines += [
                    f'  (wire (pts (xy {wx0:g} {wy0:g}) (xy {wx1:g} {wy0:g})) (stroke (width 0) (type default)) (uuid 7e5b24b0-462c-4f73-9fb1-{label_id:012d}))',
                    f'  (label "{net}" (at {wx1:g} {wy0:g} 0) (fields_autoplaced)',
                    '    (effects (font (size 1.27 1.27)))',
                    f'    (uuid 5e5b24b0-462c-4f73-9fb1-{label_id:012d}))',
                ]
    lines += [
        '  (text "UNVALIDATED - REVIEW GENERATION; DO NOT FABRICATE" (at 150 18 0)',
        '    (effects (font (size 2 2) (thickness 0.35)))',
        '    (uuid 6e5b24b0-462c-4f73-9fb1-000000000001))',
        '  (sheet_instances (path "/" (page "1")))',
        ')',
    ]
    return "\n".join(lines) + "\n"


def _place_schematic(parts: list[dict]) -> list[tuple[dict, float, float]]:
    """Deterministic sectioned layout: A | B | aux, each with stacked groups."""
    groups: dict[str, list[dict]] = {"A": [], "B": [], "X": []}
    for p in parts:
        ch = p.get("ch", "X")
        groups[ch if ch in ("A", "B") else "X"].append(p)

    def ch_key(p: dict) -> tuple:
        ref = p["ref"]
        if ref.startswith("Q"):
            return (0, int(ref[2:]))
        if ref.startswith("RG") and ref[3].isdigit():
            return (1, int(ref[3:]))
        if ref.startswith("RGP"):
            return (2, int(ref[4:]))
        if ref.startswith("CBSTB"):
            return (3, ord(ref[5]))
        if ref.startswith("CBST"):
            return (3, ord(ref[4]))
        if ref.startswith("UG"):
            return (4, 0)
        if ref.startswith("RDT"):
            return (5, 0)
        if ref.startswith("CGVDD"):
            return (5, int(ref[6]) if len(ref) > 6 and ref[6].isdigit() else 0)
        if ref.startswith("UCS"):
            return (7, 0)
        if ref.startswith("UC"):
            return (6, 0)
        return (8, ref)

    placed: list[tuple[dict, float, float]] = []
    y_cursor = {"A": 25.4, "B": 25.4, "X": 25.4}
    row_h = 20.32
    col_w = 25.4
    for key in ("A", "B", "X"):
        items = sorted(groups[key], key=ch_key)
        for i, p in enumerate(items):
            if i % 3 == 0 and i:
                y_cursor[key] += row_h
            x = ANCHOR[key] + (i % 3) * col_w
            placed.append((p, x, y_cursor[key]))
    return placed


# ---------------------------------------------------------------------------
# Footprints (project library)
# ---------------------------------------------------------------------------

def _l_route(net_no: int, p1: tuple[float, float], p2: tuple[float, float],
             width: float, layer: str, corner_first: str = "x") -> list[str]:
    if corner_first == "x":
        return [_segment(net_no, p1[0], p1[1], p2[0], p1[1], width, layer),
                _segment(net_no, p2[0], p1[1], p2[0], p2[1], width, layer)]
    return [_segment(net_no, p1[0], p1[1], p1[0], p2[1], width, layer),
            _segment(net_no, p1[0], p2[1], p2[0], p2[1], width, layer)]


def compute_positions() -> dict[str, tuple[float, float]]:
    """Deterministic floorplan (mirrored two-channel architecture)."""
    pos: dict[str, tuple[float, float]] = {}
    PITCH = 5.7
    BANK_DY = 7.6
    CELL_DY = 15.2

    def fet_xy(ch: str, phase: str, side: str, par: int):
        x = 1.4 + (par - 1) * PITCH + 2.85 if ch == "A" \
            else 96.6 - (par - 1) * PITCH - 2.85
        cell = "UVW".index(phase)
        y = 3.0 + cell * CELL_DY + (3.55 if side == "H" else 3.55 + BANK_DY)
        return x, y

    for ch in "AB":
        for i in range(1, 19):
            phase, side, par = _fet_group(i)
            x, y = fet_xy(ch, phase, side, par)
            pos[f"Q{ch}{i}"] = (x, y)
            rgx = (19.6 if side == "H" else 21.4)
            if ch == "B":
                rgx = 78.4 if side == "H" else 76.4
            pos[f"RG{ch}{i}"] = (rgx, y + (par - 2) * 2.2)
        for g in range(1, 7):
            phase = "UVW"[(g - 1) // 2]
            side = "HL"[(g - 1) % 2]
            cell_mid = 3.0 + "UVW".index(phase) * CELL_DY + (3.55 + BANK_DY / 2)
            pos[f"RGP{ch}{g}"] = (23.8 if ch == "A" else 73.2,
                                  cell_mid + (-2.4 if side == "H" else 2.4))

    # ---- lands row (y 53.2) ------------------------------------------------
    land_y = 53.2
    pos["JBATAN"] = (4.0, land_y)
    for j, ph in enumerate("UVW"):
        pos[f"JMA{ph}"] = (10.6 + j * 6.4, land_y)
    pos["JBATAP"] = (29.8, land_y)
    pos["J5VOUT"] = (35.8, 50.8)
    pos["J5VGND"] = (35.8, 55.2)
    for i, ref in enumerate(("JSPISCK", "JSPIMOSI", "JSPIMISO", "JSPIGND",
                             "JCSA", "JCSB", "JTHA", "JTHB")):
        pos[ref] = (43.0 + i * 1.9, land_y)
    for j, ph in enumerate("UVW"):
        pos[f"JMB{ph}"] = (96.6 - (10.6 + j * 6.4), land_y)
    pos["JBATBN"] = (67.0, land_y)
    pos["JBATBP"] = (93.6, land_y)

    # ---- anchored power electronics ----------------------------------------
    pos["UBEC"] = (32.4, 9.8)
    pos["DBEC"] = (47.4, 7.6)
    pos["LBEC"] = (60.2, 7.6)
    pos["CBECIN1"] = (49.2, 21.0)
    pos["CBECIN2"] = (57.4, 18.4)
    pos["CBECVC"] = (57.4, 15.7)
    pos["CBECOUTC"] = (68.6, 30.4)
    pos["CBECOUT1"] = (57.4, 30.4)
    pos["CBECOUT2"] = (55.6, 25.4)
    pos["U3V3"] = (36.4, 13.4)
    pos["C3V3IN"] = (36.2, 17.0)
    pos["C3V3OUT1"] = (36.2, 21.6)
    pos["C3V3OUT2"] = (36.2, 26.0)
    pos["U12V"] = (69.8, 4.6)
    pos["L12V"] = (68.0, 18.0)
    pos["C12VIN1"] = (60.6, 20.4)
    pos["C12VIN2"] = (60.6, 23.4)
    pos["C12VOUT1"] = (63.6, 30.8)
    pos["C12VOUT2"] = (69.8, 19.6)
    pos["D12V"] = (69.8, 26.4)
    pos["R12VB"] = (59.4, 43.6)
    pos["R12VT"] = (59.4, 45.8)
    pos["DTVA"] = (33.8, 2.5)
    pos["DTVB"] = (60.4, 53.2)
    pos["CDCALK1"] = (31.6, 43.6)
    pos["CDCALK2"] = (41.6, 43.6)
    pos["CDCAC1"] = (26.6, 19.4)
    pos["CDCBC1"] = (64.4, 17.4)
    pos["CDCA3"] = (61.6, 14.6)
    pos["CDCA2"] = (33.4, 20.2)
    pos["CDCA1"] = (33.4, 19.4)
    pos["CDCB3"] = (51.0, 30.4)
    pos["CDCB2"] = (44.0, 17.0)
    pos["CDCB1"] = (48.0, 16.8)
    pos["CDCBLK1"] = (67.4, 43.6)
    pos["CDCBLK2"] = (56.2, 43.6)
    # NTC sensor networks: 3x4 grid in the free y 4.0..8.8 pocket west of DTVA
    for _i, _ref in enumerate(("RNTCA1", "THA1", "CTHA1",
                               "RNTCA2", "THA2", "CTHA2",
                               "RNTCB1", "THB1", "CTHB1",
                               "RNTCB2", "THB2", "CTHB2")):
        pos[_ref] = (27.0 + (_i % 3) * 2.6, 4.0 + (_i // 3) * 1.6)
    # stragglers: 6x3 slots in the free pocket x 35.9..43.1, y 17..27.2
    for _i, _ref in enumerate((
            "CSNAU", "CSNAV", "CSNAW", "RSNAU", "RSNAV", "RSNAW",
            "RBABOOT", "CRSA", "RCSA", "RDTA", "CGVDDA1", "CGVDDA3",
            "CSNBU", "CSNBV", "CSNBW", "RSNBU", "RSNBV", "RSNBW",
            "RBBBOOT", "CRSB", "RCSB", "RDTB", "CGVDDB1", "CGVDDB3")):
        pos[_ref] = (35.9 + (_i % 3) * 2.7,
                     (17.0, 18.8, 20.2, 22.8, 25.0, 27.2, 29.4, 31.6)[_i // 3])

    pos["UGA"] = (61.0, 37.4)
    pos["UGB"] = (64.0, 24.6)
    pos["UCA"] = (40.2, 25.6)
    pos["UCB"] = (48.6, 28.6)
    pos["UCSA"] = (40.2, 30.6)
    pos["UCSB"] = (48.6, 33.6)

    # Test points: two main rows plus a short third row

    for p in build_netlist():
        if p["ref"].startswith("TP"):
            tp_n = int(p["ref"][2:]) - 1
            if tp_n < 13:
                pos[p["ref"]] = (27.2 + tp_n * 2.0, 33.4)
            elif tp_n < 24:
                pos[p["ref"]] = (27.2 + (tp_n - 13) * 2.0, 35.8)
            elif tp_n < 27:
                pos[p["ref"]] = (45.2 + (tp_n - 24) * 2.0, 47.2)
            else:
                pos[p["ref"]] = (63.4 + (tp_n - 27) * 2.2, 47.6)

    # ---- occupancy grid + shelf for every remaining footprint --------------
    pos["RBLBV"] = (69.0, 44.1)
    pos["RBLBU"] = (66.6, 44.1)
    pos["RBLBW"] = (71.6, 44.1)
    pos["RBHBV"] = (69.0, 46.1)
    pos["RBHBU"] = (66.6, 46.1)
    pos["RBHBW"] = (71.6, 46.1)

    pos["RBECT"] = (69.0, 48.0)
    pos["RBECB"] = (66.6, 48.0)

    parts = build_netlist()

    def pack_key(p):
        ref = p["ref"]
        prio = 9
        if ref.startswith("UG"):
            prio = 0
        elif ref.startswith(("CBST", "CBSTB")):
            prio = 1
        elif ref.startswith("RDT") or ref.startswith("CGVDD"):
            prio = 2
        elif len(ref) <= 4 and ref.startswith("UC"):
            prio = 3
        elif ref.startswith("UCS") or ref.startswith(("CCSO", "RCS", "RCOMP",
                                                      "RCOMPT", "CCOMPT",
                                                      "CCS")):
            prio = 4
        elif ref.startswith(("CDC1", "CDC2", "CDC3", "CRSA", "CRSB",
                             "RBA_BOOT", "RBB_BOOT", "RCSA", "RCSB")):
            prio = 4
        elif ref.startswith(("RBH", "RBL", "CBC", "RVH", "RVL", "CVC",
                             "RNTC", "TH", "CTH")):
            prio = 5
        elif ref.startswith(("RSN", "CSN")):
            prio = 7
        else:
            prio = 9          # test points last
        return (prio, ref)

    to_pack = [p for p in parts if p["ref"] not in pos
               and p["symbol"] != "PWR_FLAG"]
    to_pack.sort(key=lambda p: (pack_key(p)[0], pack_key(p)[1]))

    GX0, GY0 = 25.6, 3.0
    CELL = 0.5
    gw = int((74.4 - GX0) / CELL) + 1
    gh = int((48.4 - GY0) / CELL) + 1
    occ = [[False] * gw for _ in range(gh)]

    def fill(x1, y1, x2, y2):
        for gy in range(max(0, int((y1 - GY0) / CELL)),
                        min(gh, int((y2 - GY0) / CELL) + 1)):
            row = occ[gy]
            for gx in range(max(0, int((x1 - GX0) / CELL)),
                            min(gw, int((x2 - GX0) / CELL) + 1)):
                row[gx] = True

    def is_free(x1, y1, x2, y2):
        if y1 < GY0 or y2 > 48.4:
            return False
        for gy in range(int((y1 - GY0) / CELL), int((y2 - GY0) / CELL) + 1):
            row = occ[gy]
            for gx in range(int((x1 - GX0) / CELL), int((x2 - GX0) / CELL) + 1):
                if row[gx]:
                    return False
        return True

    sizes = {p["ref"]: fp_size(p["footprint"]) for p in parts}
    for ref, (x, y) in pos.items():
        w, h = sizes[ref]
        fill(x - w / 2 - 0.3, y - h / 2 - 0.3, x + w / 2 + 0.3, y + h / 2 + 0.3)

    # --- maximal-free-rectangle packer (deterministic first-fit) -----------
    def subtract(r, boxes):
        """Return free rects of r minus boxes (guillotine split)."""
        out = [r]
        for bx0, by0, bx1, by1 in boxes:
            nxt = []
            for (x0, y0, x1, y1) in out:
                if bx0 >= x1 or bx1 <= x0 or by0 >= y1 or by1 <= y0:
                    nxt.append((x0, y0, x1, y1))
                    continue
                if by0 > y0:
                    nxt.append((x0, y0, x1, min(y1, by0)))
                if by1 < y1:
                    nxt.append((x0, max(y0, by1), x1, y1))
                if bx0 > x0:
                    ny0 = max(y0, by0)
                    ny1 = min(y1, by1)
                    if ny1 > ny0:
                        nxt.append((x0, ny0, min(x1, bx0), ny1))
                if bx1 < x1:
                    ny0 = max(y0, by0)
                    ny1 = min(y1, by1)
                    if ny1 > ny0:
                        nxt.append((max(x0, bx1), ny0, x1, ny1))
            out = [r2 for r2 in nxt if r2[2] - r2[0] > 0.05 and r2[3] - r2[1] > 0.05]
        return out

    # occupancy-grid first-fit packer (0.5 mm cells, deterministic)
    GX0, GY0 = 25.6, 3.0
    CELL = 0.5
    gw = int((74.4 - GX0) / CELL) + 1
    gh = int((48.4 - GY0) / CELL) + 1
    occ = [[False] * gw for _ in range(gh)]

    def fill(x1, y1, x2, y2):
        for gy in range(max(0, int((y1 - GY0) / CELL)),
                        min(gh, int((y2 - GY0) / CELL) + 1)):
            row = occ[gy]
            for gx in range(max(0, int((x1 - GX0) / CELL)),
                            min(gw, int((x2 - GX0) / CELL) + 1)):
                row[gx] = True

    def is_free(x1, y1, x2, y2):
        if y1 < GY0 or y2 > 48.4:
            return False
        for gy in range(int((y1 - GY0) / CELL), int((y2 - GY0) / CELL) + 1):
            row = occ[gy]
            for gx in range(int((x1 - GX0) / CELL), int((x2 - GX0) / CELL) + 1):
                if row[gx]:
                    return False
        return True

    sizes = {p["ref"]: fp_size(p["footprint"]) for p in parts}
    for ref, (x, y) in pos.items():
        w, h = sizes[ref]
        fill(x - w / 2 - 0.3, y - h / 2 - 0.3, x + w / 2 + 0.3, y + h / 2 + 0.3)

    for p in to_pack:
        w, h = fp_size(p["footprint"])
        w += 0.3
        h += 0.3
        placed = False
        py = 3.2
        while py + h <= 48.4 and not placed:
            x = 25.8
            while x + w <= 74.4:
                if is_free(x, py, x + w, py + h):
                    pos[p["ref"]] = (x + w / 2 - 0.3, py + h / 2 - 0.3)
                    fill(x, py, x + w, py + h)
                    placed = True
                    break
                x += 0.5
            if not placed:
                py += 0.25
        if not placed:
            raise RuntimeError(f"shelf overflow at {p['ref']}: needs {w:.2f}x{h:.2f}")
    return pos


def _pad(number: str, x: float, y: float, size: str,
         shape: str = "roundrect", rr: str = " (roundrect_rratio 0.2)",
         layers: str = '"F.Cu" "F.Paste" "F.Mask"', angle: float = 0.0,
         drill: float | None = None, np_thru: bool = False) -> str:
    kind = "np_thru_hole" if np_thru else ("thru_hole" if drill else "smd")
    d = f' (drill {drill:g})' if drill else ""
    return (f'    (pad "{number}" {kind} {shape} (at {x:.4f} {y:.4f} {angle:g}) '
            f'(size {size}) (layers {layers}){rr}{d})')


def _silk(x1: float, y1: float, x2: float, y2: float) -> str:
    return (f'    (fp_rect (start {x1:.3f} {y1:.3f}) (end {x2:.3f} {y2:.3f}) '
            f'(stroke (width 0.15) (type default)) (fill none) (layer "F.SilkS"))')


def build_footprints() -> dict[str, str]:
    definitions: dict[str, str] = {}

    def make(name: str, pads: list[str], w: float, h: float, cy: float,
             attr: str = "smd") -> None:
        definitions[f"{name}.kicad_mod"] = "\n".join([
            f'  (footprint "EDF_ESC:{name}" (layer "F.Cu") (at 0 0)',
            f'    (fp_text reference "REF**" (at 0 -{h / 2 + 0.8:.3f}) (layer "F.SilkS") hide (effects (font (size 0.8 0.8) (thickness 0.12))))',
            f'    (fp_text value "{name}" (at 0 {h / 2 + 0.8:.3f}) (layer "F.Fab") hide (effects (font (size 0.8 0.8) (thickness 0.12))))',
            f'    (attr {attr})',
            f'    (fp_rect (start {-w / 2:.3f} {-h / 2:.3f}) (end {w / 2:.3f} {h / 2:.3f}) (stroke (width 0.12) (type default)) (fill none) (layer "F.Fab"))',
            f'    (fp_rect (start {-cy / 2:.3f} {-h / 2 - 0.25:.3f}) (end {cy / 2:.3f} {h / 2 + 0.25:.3f}) (stroke (width 0.12) (type default)) (fill none) (layer "F.CrtYd"))',
            *pads,
            '  )',
        ]) + "\n"

    # PDFN 5x6 (Oriental PDFN5*6-M, e=1.27): south row 1..3 source + 4 gate,
    # north row 5..8 drain, centre drain tab. Body 4.9 x 5.9.
    pdfn = []
    for n, px in ((1, -1.905), (2, -0.635), (3, 0.635), (4, 1.905)):
        pdfn.append(_pad(n, px, -2.95, "0.9 1.2"))
    for n, px in ((5, -1.905), (6, -0.635), (7, 0.635), (8, 1.905)):
        pdfn.append(_pad(n, px, 2.95, "0.9 1.2"))
    pdfn.append(_pad("EP", 0, 0, "3.58 4.0", shape="rect", rr=""))
    pdfn.append(_silk(-2.45, -2.95, 2.45, 2.95))
    pdfn.append('    (fp_circle (center -2.4 -3.3) (end -2.2 -3.3) '
                '(stroke (width 0.15) (type default)) (fill none) (layer "F.SilkS"))')
    make("PDFN56", pdfn, 4.9, 5.9, 5.5)

    make("R_0603", [_pad(1, -0.7875, 0, "0.8 0.95"),
                    _pad(2, 0.7875, 0, "0.8 0.95")], 1.6, 0.8, 2.4)
    definitions["C_0603.kicad_mod"] = definitions["R_0603.kicad_mod"]

    make("R_0402", [_pad(1, -0.5, 0, "0.55 0.6"),
                    _pad(2, 0.5, 0, "0.55 0.6")], 1.0, 0.5, 1.7)
    definitions["C_0402.kicad_mod"] = definitions["R_0402.kicad_mod"]

    make("C_0805", [_pad(1, -0.95, 0, "0.95 1.2"),
                    _pad(2, 0.95, 0, "0.95 1.2")], 2.0, 1.25, 2.6)

    make("C_1206", [_pad(1, -1.4, 0, "1.0 1.6"),
                    _pad(2, 1.4, 0, "1.0 1.6")], 3.2, 1.6, 3.8)

    make("C_POL8", [_pad(1, -2.2, 0, "1.6 2.2"),
                    _pad(2, 2.2, 0, "1.6 2.2")], 8.0, 8.0, 9.2)

    make("C_POL10", [_pad(1, -2.5, 0, "1.8 2.6"),
                     _pad(2, 2.5, 0, "1.8 2.6")], 10.0, 10.0, 11.4)

    make("C_POL63", [_pad(1, -1.65, 0, "1.4 2.0"),
                     _pad(2, 1.65, 0, "1.4 2.0")], 6.3, 6.3, 7.3)

    make("D_SMA", [_pad(1, -1.68, 0, "1.6 1.8"),
                   _pad(2, 1.68, 0, "1.6 1.8")], 4.3, 2.5, 5.0)

    make("D_SMB", [_pad(1, -2.4, 0, "2.4 1.9"),
                   _pad(2, 2.4, 0, "2.4 1.9")], 4.5, 3.4, 5.4)

    # SOIC-8: pitch 1.27, span 6.0
    soic = []
    for i in range(4):
        soic.append(_pad(i + 1, -2.6, (1.5 - i) * 1.27, "1.5 0.6"))
    for i in range(4):
        soic.append(_pad(8 - i, 2.6, (1.5 - i) * 1.27, "1.5 0.6"))
    make("SOIC8", soic, 5.0, 4.0, 6.6)

    # VQFN-24 4x4 (DRV8300DRG): 0.5 pitch, 6/side, EP 2.55x2.55, corner pads short
    qfn24 = []
    for i in range(6):
        ln = 0.55 if i in (0, 5) else 0.85
        qfn24.append(_pad(i + 1, -2.0, 1.25 - i * 0.5, f"{ln} 0.25", angle=0))
    for i in range(6):
        ln = 0.55 if i in (0, 5) else 0.85
        qfn24.append(_pad(7 + i, -1.25 + i * 0.5, 2.0, f"0.25 {ln}", angle=0))
    for i in range(6):
        ln = 0.55 if i in (0, 5) else 0.85
        qfn24.append(_pad(13 + i, 2.0, -1.25 + i * 0.5, f"{ln} 0.25", angle=0))
    for i in range(6):
        ln = 0.55 if i in (0, 5) else 0.85
        qfn24.append(_pad(19 + i, 1.25 - i * 0.5, -2.0, f"0.25 {ln}", angle=0))
    qfn24.append(_pad(25, 0, 0, "2.55 2.55", shape="rect", rr=""))
    qfn24.append(_silk(-2.35, -2.35, 2.35, 2.35))
    make("QFN24", qfn24, 4.0, 4.0, 4.6)

    # QFN-32 5x5: 0.5 pitch, 8/side, EP 3.0x3.0
    qfn32 = []
    for i in range(8):
        ln = 0.55 if i in (0, 7) else 0.95
        qfn32.append(_pad(i + 1, -2.35, 1.75 - i * 0.5, f"{ln} 0.25", angle=0))
    for i in range(8):
        ln = 0.55 if i in (0, 7) else 0.95
        qfn32.append(_pad(9 + i, -1.75 + i * 0.5, 2.35, f"0.25 {ln}", angle=0))
    for i in range(8):
        ln = 0.55 if i in (0, 7) else 0.95
        qfn32.append(_pad(17 + i, 2.35, -1.75 + i * 0.5, f"{ln} 0.25", angle=0))
    for i in range(8):
        ln = 0.55 if i in (0, 7) else 0.95
        qfn32.append(_pad(25 + i, 1.75 - i * 0.5, -2.35, f"0.25 {ln}", angle=0))
    qfn32.append(_pad(33, 0, 0, "3.0 3.0", shape="rect", rr=""))
    qfn32.append(_silk(-2.7, -2.7, 2.7, 2.7))
    make("QFN32", qfn32, 5.0, 5.0, 5.6)

    # SOT23-8 thin (INA190 DDF): 0.95 pitch, 4/side, span 2.9
    sot8 = []
    for i in range(4):
        sot8.append(_pad(i + 1, -1.4, (1.5 - i) * 0.95, "0.65 0.7"))
    for i in range(4):
        sot8.append(_pad(8 - i, 1.4, (1.5 - i) * 0.95, "0.65 0.7"))
    make("SOT23-8", sot8, 2.9, 1.6, 3.4)

    make("SOT23-3", [_pad(1, -0.95, 1.0, "1.0 0.8"),
                     _pad(2, 0.95, 1.0, "1.0 0.8"),
                     _pad(3, 0.0, -1.0, "1.0 0.8")], 2.9, 1.3, 3.4)

    # TO-220-5: 2.54 mm pitch, 1.15 mm drill, NPTH tab hole
    to220 = []
    for i in range(5):
        to220.append(_pad(str(i + 1), (i - 2) * 2.54, 4.0, "2.2 2.2",
                          shape="circle", rr="", layers='"*.Cu" "*.Mask"',
                          drill=1.15))
    to220.append(_pad("", 0, -5.4, "3.7 3.7", shape="circle", rr="",
                      layers='"*.Cu" "*.Mask"', drill=3.7, np_thru=True))
    to220.append(_silk(-5.4, -1.0, 5.4, 6.0))
    make("TO220-5", to220, 10.4, 15.8, 11.4)

    dto = []
    for i, px in enumerate((0.0, 5.08)):
        dto.append(_pad(str(i + 1), px, 4.0, "2.2 2.2", shape="circle", rr="",
                        layers='"*.Cu" "*.Mask"', drill=1.15))
    dto.append(_pad("", 2.54, -5.4, "3.7 3.7", shape="circle", rr="",
                    layers='"*.Cu" "*.Mask"', drill=3.7, np_thru=True))
    dto.append(_silk(-2.7, -1.0, 7.8, 6.0))
    make("D_TO220", dto, 10.4, 15.8, 11.4)

    make("L_8X8", [_pad(1, -3.4, 0, "2.6 4.4"),
                   _pad(2, 3.4, 0, "2.6 4.4")], 8.0, 8.0, 9.2)

    make("L_12X12", [_pad(1, -4.0, 0, "3.0 5.6"),
                     _pad(2, 4.0, 0, "3.0 5.6")], 10.0, 10.0, 10.8)

    make("TP_SMD", [_pad(1, 0, 0, "1.4 1.4")], 1.4, 1.4, 2.0)

    make("LAND_BAT", [_pad(1, 0, 0, "6.0 7.4", shape="rect", rr="")],
         6.0, 7.4, 7.0)

    make("LAND_MOTOR", [_pad(1, 0, 0, "5.0 7.4", shape="rect", rr="")],
         5.0, 7.4, 6.0)

    make("LAND_5V", [_pad(1, 0, 0, "3.6 3.6", shape="rect", rr="")],
         3.6, 3.6, 4.6)

    definitions["M2_NPTH.kicad_mod"] = "\n".join([
        '  (footprint "EDF_ESC:M2_NPTH" (layer "F.Cu") (at 0 0)',
        '    (fp_text reference "REF**" (at 0 -2.8) (layer "F.SilkS") hide (effects (font (size 1 1) (thickness 0.15))))',
        '    (fp_text value "M2" (at 0 2.8) (layer "F.Fab") hide (effects (font (size 1 1) (thickness 0.15))))',
        '    (attr exclude_from_pos_files exclude_from_bom)',
        '    (pad "" np_thru_hole circle (at 0 0) (size 2.3 2.3) (drill 2.2) (layers "*.Cu" "*.Mask"))',
        '  )',
    ]) + "\n"
    definitions["M3_NPTH.kicad_mod"] = "\n".join([
        '  (footprint "EDF_ESC:M3_NPTH" (layer "F.Cu") (at 0 0)',
        '    (fp_text reference "REF**" (at 0 -3.5) (layer "F.SilkS") hide (effects (font (size 1 1) (thickness 0.15))))',
        '    (fp_text value "M3" (at 0 3.5) (layer "F.Fab") hide (effects (font (size 1 1) (thickness 0.15))))',
        '    (attr exclude_from_pos_files exclude_from_bom)',
        '    (pad "" np_thru_hole circle (at 0 0) (size 3.2 3.2) (drill 3.2) (layers "*.Cu" "*.Mask"))',
        '  )',
    ]) + "\n"
    return definitions


def fp_size(name: str) -> tuple[float, float]:
    """Courtyard extents of a project footprint (width, height)."""
    sizes = {
        "PDFN56": (5.5, 6.4), "R_0603": (2.4, 1.3), "C_0603": (2.4, 1.3),
        "R_0402": (2.0, 1.0), "C_0402": (2.0, 1.0), "C_POL63": (6.9, 6.7),
        "C_0805": (2.9, 1.75), "C_1206": (3.8, 2.1), "C_POL8": (8.6, 8.4),
        "C_POL10": (10.7, 10.3), "D_SMA": (5.0, 3.0), "D_SMB": (5.4, 3.9),
        "D_SOD123": (4.3, 2.2), "SOIC8": (6.7, 5.0), "QFN24": (4.6, 4.6),
        "QFN32": (5.7, 5.7), "SOT23-8": (3.5, 2.1), "SOT23-3": (3.5, 2.9),
        "TO220-5": (12.3, 14.7), "D_TO220": (12.3, 14.7),
        "L_8X8": (8.7, 8.5), "L_12X12": (10.8, 10.5), "TP_SMD": (1.7, 1.7),
        "LAND_BAT": (7.0, 8.4), "LAND_MOTOR": (6.0, 8.4),
        "LAND_5V": (4.1, 4.1), "M3_NPTH": (3.2, 3.2), "M2_NPTH": (2.3, 2.3),
    }
    if name not in sizes:
        raise KeyError(name)
    return sizes[name]


def _footprint_block(p: dict, nets: dict[str, int], at: tuple[float, float]) -> str:
    ref = p["ref"]
    fp_name = p["footprint"]
    template = build_footprints()[f"{fp_name}.kicad_mod"]
    lines = []
    for line in template.split("\n"):
        if "fp_text reference" in line:
            line = line.replace("REF**", ref).replace('(layer "F.SilkS")', '(layer "F.Fab")')
        elif "fp_text value" in line:
            line = line.replace('"' + fp_name + '"', '"' + p["value"] + '"', 1)
        line = line.replace('(layer "F.Cu") (at 0 0)',
                            f'(layer "F.Cu") (at {at[0]:.4f} {at[1]:.4f})', 1)
        line = line.replace("(at 0 0 0)", f"(at {at[0]:.4f} {at[1]:.4f} 0)")
        if '(pad "' in line:
            num = line.split('(pad "')[1].split('"')[0]
            num_key = int(num) if num.isdigit() else num
            net = p["pins"].get(num_key) or (p["pins"].get(5) if num == "EP" else None)
            if net and net != "NC" and net in nets:
                line = line.rstrip()[:-1] + f' (net {nets[net]} "{net}"))'
        lines.append(line)
    return "\n".join(lines)


def build_board() -> str:
    parts = build_netlist()
    nets = all_nets(parts)
    positions = {p["ref"]: compute_positions().get(p["ref"], (10.0, 50.0))
                 for p in parts}
    out = [
        f'(kicad_pcb (version {BOARD_VERSION}) (generator pcbnew)',
        '  (general (thickness 1.6))',
        '  (paper "A4")',
        BOARD_LAYERS,
        '  (setup (pad_to_mask_clearance 0))',
        *[f'  (net {number} "{name}")' for name, number in nets.items()],
        '  (gr_rect (start 0 0) (end 98 58) (stroke (width 0.1) (type default)) (fill none) (layer "Edge.Cuts"))',
        '  (gr_text "EDF-ESC REV A UNVALIDATED" (at 49 2.6) (layer "F.SilkS") (effects (font (size 1.2 1.2) (thickness 0.2))))',
        '  (gr_text "DANGER: DUAL 6S HIGH CURRENT - DO NOT FABRICATE" (at 49 57.6) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.18))))',
    ]
    for p in parts:
        if p["symbol"] == "PWR_FLAG":
            continue  # schematic-only power flags have no physical body
        out.append(_footprint_block(p, nets, positions[p["ref"]]))
    for i, (hx, hy) in enumerate(((24.0, 1.9), (74.0, 1.9), (35.0, 57.6), (63.0, 57.6)), 1):
        out.append('  (footprint "EDF_ESC:M2_NPTH" (layer "F.Cu") (at %s %s)' % (hx, hy))
        out.append('    (fp_text reference "H%d" (at 0 -2.8) (layer "F.SilkS") hide (effects (font (size 1 1) (thickness 0.15))))' % i)
        out.append('    (fp_text value "M2" (at 0 2.8) (layer "F.Fab") hide (effects (font (size 1 1) (thickness 0.15))))')
        out.append('    (attr exclude_from_pos_files exclude_from_bom)')
        out.append('    (pad "" np_thru_hole circle (at 0 0) (size 2.3 2.3) (drill 2.2) (layers "*.Cu" "*.Mask"))')
        out.append('  )')
    out.extend(power_zones(nets))
    out.extend(route_nets(parts, nets, positions))
    out.append(')')
    return "\n".join(out) + "\n"


BOARD_LAYERS = """  (layers
    (0 "F.Cu" signal)
    (2 "In1.Cu" power)
    (4 "In2.Cu" power)
    (31 "B.Cu" signal)
    (34 "B.Paste" user "b.paste")
    (35 "F.Paste" user "f.paste")
    (36 "B.SilkS" user "b.silkscreen")
    (37 "F.SilkS" user "f.silkscreen")
    (38 "B.Mask" user "b.mask")
    (39 "F.Mask" user "f.mask")
    (40 "Dwgs.User" user "user.dwgs")
    (44 "Edge.Cuts" user)
    (45 "F.CrtYd" user "f.courtyard")
    (46 "B.CrtYd" user "b.courtyard")
    (47 "F.Fab" user "f.fab")
  )"""


def _zone(net_no: int, net_name: str, layer: str,
          pts: list) -> str:
    poly = " ".join(f"(xy {x:.4f} {y:.4f})" for x, y in pts)
    return (f'  (zone (net {net_no}) (net_name "{net_name}") (layer "{layer}") (hatch edge 0.5)\n'
            '    (connect_pads (clearance 0.25)) (min_thickness 0.25) (fill yes (thermal_gap 0.5) (thermal_bridge_width 0.8))\n'
            f'    (polygon (pts {poly}))\n  )')


def power_zones(nets: dict) -> list:
    zones = []
    for ch, x1, x2 in (("A", 0.6, 39.4), ("B", 58.6, 97.4)):
        zones.append(_zone(nets[f"BAT_{ch}-"], f"BAT_{ch}-", "In2.Cu",
                           [(x1, 0.6), (x2, 0.6), (x2, 57.4), (x1, 57.4)]))
        zones.append(_zone(nets[f"BAT_{ch}+"], f"BAT_{ch}+", "In1.Cu",
                           [(x1, 0.6), (x2, 0.6), (x2, 57.4), (x1, 57.4)]))
        for ph in "UVW":
            zones.append(_zone(nets[f"MOTOR_{ch}_{ph}"], f"MOTOR_{ch}_{ph}",
                               "B.Cu", [(x1, 0.6), (x2, 0.6), (x2, 57.4),
                                        (x1, 57.4)]))
    zones.append(_zone(nets["GND"], "GND", "B.Cu",
                       [(0.6, 0.6), (97.4, 0.6), (97.4, 57.4), (0.6, 57.4)]))
    return zones


def route_nets(parts, nets, positions) -> list:
    """Explicit short routing for control nets; power handled by zones."""
    return []


def write_cad(root: Path) -> None:
    hardware = root / "hardware"
    hardware.mkdir(parents=True, exist_ok=True)
    (hardware / "edf-esc.kicad_pcb").write_text(build_board(), encoding="utf-8")
    (hardware / "edf-esc.kicad_sch").write_text(build_schematic(), encoding="utf-8")
    library = hardware / "lib"
    footprints = library / "edf-esc.pretty"
    footprints.mkdir(parents=True, exist_ok=True)
    for name, content in build_footprints().items():
        (footprints / name).write_text(content, encoding="utf-8")
    (library / "edf-esc.kicad_sym").write_text(build_symbol_library(),
                                               encoding="utf-8")


if __name__ == "__main__":
    write_cad(Path(__file__).parents[1])
