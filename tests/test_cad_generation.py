from pathlib import Path
import re

from edf_esc.cad import build_board, build_footprints, build_schematic, build_symbol_library


def test_board_is_four_layer_98_by_58_and_top_side_only():
    board = build_board()
    assert '(2 "In1.Cu" power)' in board
    assert '(4 "In2.Cu" power)' in board
    assert '(31 "B.Cu" signal)' in board
    assert '(gr_rect (start 0 0) (end 98 58)' in board
    # no component bodies on the bottom side
    assert 'B.Cu") (at' not in board


def test_board_contains_exact_parallel_power_stage_and_independent_inputs():
    board = build_board()
    assert len(re.findall(r'fp_text reference "Q[AB]\d+"', board)) == 36
    assert len(re.findall(r'fp_text reference "RG[AB]\d+"', board)) == 36
    for net in ("BAT_A+", "BAT_A-", "MOTOR_A_U", "MOTOR_A_V", "MOTOR_A_W",
                "BAT_B+", "BAT_B-", "MOTOR_B_U", "MOTOR_B_V", "MOTOR_B_W"):
        assert f'"{net}"' in board
    assert "BAT_COMBINED" not in board


def test_schematic_names_all_mandatory_functional_blocks():
    schematic = build_schematic()
    for token in (
        "DRV8300DRGER", "PY32F030K28U6TR", "INA190A3IDDFR", "XL4016E1",
        "XL1509-ADJ", "XC6206P332MR", "KELVIN_A+", "KELVIN_A-",
        "KELVIN_B+", "KELVIN_B-", "BEMF_A_U", "BEMF_A_V", "BEMF_A_W",
        "BEMF_B_U", "BEMF_B_V", "BEMF_B_W", "CUR_ADC_A", "CUR_ADC_B",
        "COMP_THR_A", "COMP_THR_B",
    ):
        assert token in schematic
    assert schematic.count('(symbol (lib_id "EDF_ESC:SFS06R025GF")') == 36


def test_schematic_has_exact_connected_symbol_instance_inventory():
    schematic = build_schematic()
    assert schematic.count('(symbol (lib_id "EDF_ESC:SFS06R025GF")') == 36
    assert schematic.count('(symbol (lib_id "EDF_ESC:R")') == 90
    assert schematic.count('(symbol (lib_id "EDF_ESC:DRV8300DRGER")') == 2
    assert schematic.count('(symbol (lib_id "EDF_ESC:PY32F030K28U6TR")') == 2
    assert schematic.count('(symbol (lib_id "EDF_ESC:INA190A3IDDFR")') == 2
    assert schematic.count('(symbol (lib_id "EDF_ESC:XL1509-ADJ")') == 1
    assert schematic.count('(symbol (lib_id "EDF_ESC:XL4016E1")') == 1
    assert schematic.count('(symbol (lib_id "EDF_ESC:XC6206P332MR")') == 1
    assert '(wire ' in schematic
    assert '(label "PWM_A_UH"' in schematic
    assert '(label "PWM_A_WL"' in schematic
    assert 'FET MANIFEST:' not in schematic


def test_schematic_uses_binding_pin_names_and_no_invented_driver_fault_pin():
    schematic = build_schematic()
    for token in (
        '(pin passive line',
        '(name "INLA"', '(number "1"', '(name "EP"', '(number "25"',
        '(name "VCC"', '(name "PA0"', '(name "PB8"', '(number "33"',
        '(name "VS"', '(name "ENABLE"', '(name "IN+"', '(name "IN-"',
        '(name "SOURCE"', '(name "GATE"', '(name "DRAIN"',
    ):
        assert token in schematic
    assert 'nFAULT' not in schematic


def test_driver_low_side_gates_map_to_low_side_net_names():
    schematic = build_schematic()
    # DRV8300 pin 9/10/11 are the GLC/GLB/GLA low-side outputs
    assert '(label "G_A_WL"' in schematic
    assert '(label "G_A_VL"' in schematic
    assert '(label "G_A_UL"' in schematic


def test_schematic_labels_are_at_serialized_pin_endpoints():
    schematic = build_schematic()
    for net in ("CURRENT_A", "KELVIN_A+", "KELVIN_A-", "PWM_A_UH", "G_A_UH_1",
                "BAT_A-", "MOTOR_A_V", "12V_SW", "BEC_FB", "5V_BEC"):
        assert f'(label "{net}" ' in schematic
    wire_points = re.findall(
        r'\(wire \(pts \(xy ([0-9.]+) ([0-9.]+)\) \(xy ([0-9.]+) ([0-9.]+)\)', schematic)
    assert len(wire_points) > 500
    # every wire is either horizontal-only, or a straight 2.54 mm stub
    for x1, y1, x2, y2 in wire_points:
        x1f, y1f, x2f, y2f = float(x1), float(y1), float(x2), float(y2)
        assert abs(y1f - y2f) < 1e-9
        assert abs(abs(x2f - x1f) - 2.54) < 1e-9
    # all endpoints sit on the 1.27 mm connection grid
    for x1, y1, x2, y2 in wire_points:
        for v in (float(x1), float(y1), float(x2), float(y2)):
            assert abs(v / 1.27 - round(v / 1.27)) < 1e-6


def test_control_devices_have_full_package_pad_counts():
    board = build_board()
    driver = board.split('fp_text reference "UGA"', 1)[1].split("(footprint", 1)[0]
    mcu = board.split('fp_text reference "UCA"', 1)[1].split("(footprint", 1)[0]
    current_amp = board.split('fp_text reference "UCSA"', 1)[1].split("(footprint", 1)[0]
    assert driver.count("(pad ") == 25
    assert mcu.count("(pad ") == 33
    assert current_amp.count("(pad ") == 8


def test_board_zone_topology_is_channel_local():
    board = build_board()
    # channel-local battery planes on In1/In2 and phases on B.Cu
    assert '(net_name "BAT_A-") (layer "In2.Cu")' in board
    assert '(net_name "BAT_A+") (layer "In1.Cu")' in board
    assert '(net_name "BAT_B-") (layer "In2.Cu")' in board
    assert '(net_name "BAT_B+") (layer "In1.Cu")' in board
    for ph in ("U", "V", "W"):
        for ch in "AB":
            assert f'(net_name "MOTOR_{ch}_{ph}") (layer "B.Cu")' in board


def test_checked_in_cad_matches_generator():
    root = Path(__file__).parents[1]
    assert (root / "hardware/edf-esc.kicad_pcb").read_text(encoding="utf-8") == build_board()
    assert (root / "hardware/edf-esc.kicad_sch").read_text(encoding="utf-8") == build_schematic()
    for name, content in build_footprints().items():
        assert (root / "hardware/lib/edf-esc.pretty" / name).read_text(encoding="utf-8") == content
    assert (root / "hardware/lib/edf-esc.kicad_sym").read_text(encoding="utf-8") == build_symbol_library()
