"""
Unit Tests for Indian License Plate Normalization and Format Validation (Phase 3D)
"""

from app.ocr.normalizer import (
    disambiguate_indian_plate_positions,
    is_valid_indian_plate_format,
    normalize_license_plate,
    process_plate_text,
)


def test_normalize_license_plate_standard_formatting():
    # Whitespace and hyphen removal
    assert normalize_license_plate("gj 01-ab 1234") == "GJ01AB1234"
    assert normalize_license_plate("GJ-01-AB-1234") == "GJ01AB1234"
    assert normalize_license_plate("  dl 1 ca 1234  ") == "DL1CA1234"
    assert normalize_license_plate("mh.12.cd.5678") == "MH12CD5678"
    assert normalize_license_plate("GJ/01/AB/1234") == "GJ01AB1234"
    assert normalize_license_plate("gj_01_ab_1234") == "GJ01AB1234"

    # Deterministic HSRP IND prefix stripping
    assert normalize_license_plate("ind GJ01AB1234") == "GJ01AB1234"
    assert normalize_license_plate("IND-GJ01AB1234") == "GJ01AB1234"

    # Zero silent character mutation: O, I, B, Z are NEVER mutated
    assert normalize_license_plate("GJO1AB1234") == "GJO1AB1234"
    assert normalize_license_plate("GJI1AB1234") == "GJI1AB1234"
    assert normalize_license_plate("GZB1AB1234") == "GZB1AB1234"


def test_normalize_license_plate_empty_and_special_cases():
    assert normalize_license_plate("") == ""
    assert normalize_license_plate("   ") == ""
    assert normalize_license_plate("---") == ""
    assert normalize_license_plate(None) == ""  # type: ignore


def test_is_valid_indian_plate_format():
    # Standard passenger formats
    assert is_valid_indian_plate_format("GJ01AB1234") is True
    assert is_valid_indian_plate_format("MH12CD5678") is True
    assert is_valid_indian_plate_format("KA05MJ9999") is True
    assert is_valid_indian_plate_format("DL1CA1234") is True
    assert is_valid_indian_plate_format("GJ1A1234") is True

    # Bharat Series (BH)
    assert is_valid_indian_plate_format("22BH1234AA") is True
    assert is_valid_indian_plate_format("21BH9999A") is True

    # Invalid formats
    assert is_valid_indian_plate_format("INVALID") is False
    assert is_valid_indian_plate_format("1234567890") is False
    assert is_valid_indian_plate_format("AB12") is False
    assert is_valid_indian_plate_format("GJ01AB1234567890") is False
    assert is_valid_indian_plate_format("") is False


def test_process_plate_text_convenience_helper():
    norm, valid = process_plate_text("gj-01 ab 1234")
    assert norm == "GJ01AB1234"
    assert valid is True

    norm2, valid2 = process_plate_text("unknown text")
    assert norm2 == "UNKNOWNTEXT"
    assert valid2 is False


def test_disambiguate_o_and_zero_positional():
    # 'O' in RTO digit position 2 or 3 should become '0'
    text1, valid1, muts1 = disambiguate_indian_plate_positions("GJO1AB1234")
    assert text1 == "GJ01AB1234"
    assert valid1 is True
    assert ("O", "0") in [(m[1], m[2]) for m in muts1]

    # 'O' in trailing 4 digits should become '0'
    text2, valid2, muts2 = disambiguate_indian_plate_positions("GJ01AB12O4")
    assert text2 == "GJ01AB1204"
    assert valid2 is True
    assert ("O", "0") in [(m[1], m[2]) for m in muts2]

    # 'O' in series letter position should NOT be changed
    text3, valid3, muts3 = disambiguate_indian_plate_positions("GJ01OB1234")
    assert text3 == "GJ01OB1234"
    assert valid3 is True
    # Ensure no mutation happened on letter 'O' in position 4
    assert not any(m[0] == 4 for m in muts3)


def test_disambiguate_s_and_five_positional():
    # 'S' in RTO digit position 3 should become '5'
    text1, valid1, muts1 = disambiguate_indian_plate_positions("GJ0SAB1234")
    assert text1 == "GJ05AB1234"
    assert valid1 is True
    assert ("S", "5") in [(m[1], m[2]) for m in muts1]

    # 'S' in trailing 4 digits should become '5'
    text2, valid2, muts2 = disambiguate_indian_plate_positions("GJ01AB123S")
    assert text2 == "GJ01AB1235"
    assert valid2 is True
    assert ("S", "5") in [(m[1], m[2]) for m in muts2]

    # '5' in series letter position should become 'S'
    text3, valid3, muts3 = disambiguate_indian_plate_positions("GJ015B1234")
    assert text3 == "GJ01SB1234"
    assert valid3 is True
    assert ("5", "S") in [(m[1], m[2]) for m in muts3]


def test_disambiguate_leading_mounting_bracket_artifacts():
    # 'M' followed by valid state 'AP'
    text1, valid1, muts1 = disambiguate_indian_plate_positions("MAP31AT5064")
    assert text1 == "AP31AT5064"
    assert valid1 is True
    assert any("leading_artifact" in m[3] for m in muts1)

    # 'I' followed by valid state 'GJ'
    text2, valid2, muts2 = disambiguate_indian_plate_positions("IGJ01AB1234")
    assert text2 == "GJ01AB1234"
    assert valid2 is True

    # '1' followed by valid state 'MH'
    text3, valid3, muts3 = disambiguate_indian_plate_positions("1MH12CD5678")
    assert text3 == "MH12CD5678"
    assert valid3 is True


def test_disambiguate_8_char_plate_without_series():
    # 8-char plate: [2 state][2 RTO][4 number] with 'O' in trailing digits
    text, valid, muts = disambiguate_indian_plate_positions("AR20O692")
    assert text == "AR200692"
    assert valid is True
    assert ("O", "0") in [(m[1], m[2]) for m in muts]


def test_disambiguate_raw_preservation_and_invalid_candidates():
    raw = "XYZNOTAPLATE"
    text, valid, muts = disambiguate_indian_plate_positions(raw)
    assert raw == "XYZNOTAPLATE"  # Raw string unmodified
    assert text == "XYZNOTAPLATE"
    assert valid is False
    assert muts == []

    # Empty and None inputs
    assert disambiguate_indian_plate_positions("") == ("", False, [])
    assert disambiguate_indian_plate_positions(None) == ("", False, [])  # type: ignore


def test_process_plate_text_backward_compatibility():
    # Default apply_disambiguation=False retains strict verbatim behavior
    norm_strict, valid_strict = process_plate_text("GJO1AB1234")
    assert norm_strict == "GJO1AB1234"
    assert valid_strict is False

    # apply_disambiguation=True engages positional disambiguation
    norm_disambig, valid_disambig = process_plate_text("GJO1AB1234", apply_disambiguation=True)
    assert norm_disambig == "GJ01AB1234"
    assert valid_disambig is True

