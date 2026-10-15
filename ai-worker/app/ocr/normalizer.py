"""
Indian License Plate Normalization and Format Validation (Phase 3D)
Source of Truth: backend/src/modules/vehicles/utils/plate-normalizer.ts & master_architecture.md
Deterministic cleaning: converts raw OCR reads to canonical uppercase alphanumeric representations.
Format validation is a diagnostic signal; it does NOT mutate or fabricate plate text.
"""

import re
from typing import Tuple

# Standard Indian State / RTO registration pattern:
# 2-letter state code + 1-2 digit RTO code + optional 0-3 letter series + 4-digit number
# Examples: GJ01AB1234, GJ1A1234, DL1CA1234, MH12CD5678
STANDARD_INDIAN_PLATE_PATTERN = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$")

# Bharat (BH) series registration pattern:
# 2-digit year of registration + BH + 4-digit number + 1-2 letter series
# Example: 22BH1234AA
BHARAT_SERIES_PLATE_PATTERN = re.compile(r"^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$")


def normalize_license_plate(input_str: str) -> str:
    """
    Deterministically standardize raw OCR text to canonical uppercase alphanumeric string.
    Strips whitespace, hyphens, dots, slashes, underscores, and special characters.
    Also strips leading HSRP country prefix 'IND' when followed by a valid Indian plate series.

    Examples:
        'gj 01-ab 1234'    -> 'GJ01AB1234'
        'GJ-01/AB-1234'    -> 'GJ01AB1234'
        'ind GJ01AB1234'   -> 'GJ01AB1234'
        '  mh.12.cd 5678 ' -> 'MH12CD5678'
        ''                 -> ''
    """
    if not input_str or not isinstance(input_str, str):
        return ""

    # Uppercase and strip all non-alphanumeric characters
    cleaned = re.sub(r"[^a-zA-Z0-9]", "", input_str.strip()).upper()

    # Deterministic HSRP prefix stripping: remove leading 'IND' if followed by valid registration pattern
    if cleaned.startswith("IND") and len(cleaned) >= 7:
        remainder = cleaned[3:]
        if STANDARD_INDIAN_PLATE_PATTERN.match(remainder) or BHARAT_SERIES_PLATE_PATTERN.match(remainder):
            return remainder

    return cleaned


def is_valid_indian_plate_format(plate: str) -> bool:
    """
    Validate whether a normalized plate string matches known Indian vehicle registration patterns.
    Diagnostic check only; does not reject non-matching plates or mutate characters.
    """
    if not plate or len(plate) < 4 or len(plate) > 15:
        return False

    if STANDARD_INDIAN_PLATE_PATTERN.match(plate):
        return True

    if BHARAT_SERIES_PLATE_PATTERN.match(plate):
        return True

    return False


# Known 2-letter Indian State and Union Territory RTO codes
VALID_INDIAN_STATE_CODES = {
    "AN", "AP", "AR", "AS", "BR", "CH", "CG", "DD", "DL", "DN", "GA", "GJ",
    "HP", "HR", "JH", "JK", "KA", "KL", "LA", "LD", "MH", "ML", "MN", "MP",
    "MZ", "NL", "OD", "PB", "PY", "RJ", "SK", "TN", "TR", "TS", "UK", "UP", "WB"
}


def disambiguate_indian_plate_positions(raw_text: str) -> Tuple[str, bool, list]:
    """
    Conservative positional character disambiguation for Indian license plates.
    Only applies disambiguation when candidate structure matches standard plate syntax:
    [2 Alpha State] [1-2 Digit RTO] [0-3 Alpha Series] [4 Digit Registration]
    
    Preserves raw OCR text separately.
    Records every character change in mutations list.
    Preserves invalid or ambiguous candidates without forcing a format match.
    Format validity indicates structural syntax compliance, NOT ground-truth correctness.
    """
    if not raw_text or not isinstance(raw_text, str):
        return "", False, []

    # Clean non-alphanumeric and uppercase
    norm = re.sub(r"[^A-Za-z0-9]", "", raw_text.strip()).upper()
    mutations = []

    if not norm:
        return "", False, []

    # Strip leading HSRP country prefix 'IND' if present
    if norm.startswith("IND") and len(norm) >= 7:
        mutations.append((0, "IND", "", "stripped_leading_IND"))
        norm = norm[3:]

    # Artifact check: If 10-11 chars and first char is artifact like 'I', 'M', '1' followed by valid state code
    if len(norm) in (10, 11) and norm[0] in ("I", "M", "1", "T", "L") and norm[1:3] in VALID_INDIAN_STATE_CODES:
        mutations.append((0, norm[0], "", f"stripped_leading_artifact_{norm[0]}"))
        norm = norm[1:]

    chars = list(norm)
    n = len(chars)

    if 8 <= n <= 10:
        state_candidate = "".join(chars[:2])
        state_sub = state_candidate
        if state_candidate not in VALID_INDIAN_STATE_CODES:
            temp_state = list(state_candidate)
            if temp_state[0] == "0":
                temp_state[0] = "O"
            if temp_state[1] == "0":
                temp_state[1] = "O"
            if temp_state[0] == "1":
                temp_state[0] = "I"
            if temp_state[1] == "1":
                temp_state[1] = "I"
            if "".join(temp_state) in VALID_INDIAN_STATE_CODES:
                mutations.append((0, state_candidate, "".join(temp_state), "state_disambiguation"))
                chars[:2] = temp_state
                state_sub = "".join(temp_state)

        if state_sub in VALID_INDIAN_STATE_CODES:
            # Position 2 is ALWAYS a numeric digit in standard Indian plates
            pos2_map = {"O": "0", "D": "0", "Q": "0", "I": "1", "L": "1", "Z": "2", "S": "5", "B": "8"}
            if chars[2] in pos2_map:
                mutations.append((2, chars[2], pos2_map[chars[2]], "rto_digit_pos2"))
                chars[2] = pos2_map[chars[2]]

            # Standard 8-char Indian format: [2 state][2 RTO][4 number] -> all pos 2..7 are digits
            if n == 8:
                if chars[3].isdigit() or chars[3] in pos2_map:
                    for idx in range(2, 8):
                        if chars[idx] in pos2_map:
                            mutations.append((idx, chars[idx], pos2_map[chars[idx]], f"digit_pos{idx}"))
                            chars[idx] = pos2_map[chars[idx]]
            else:
                # n >= 9: Position 3 is numeric digit
                if chars[3] in pos2_map:
                    mutations.append((3, chars[3], pos2_map[chars[3]], "rto_digit_pos3"))
                    chars[3] = pos2_map[chars[3]]

                # Last 4 positions are ALWAYS numeric digits (0-9)
                for idx in range(n - 4, n):
                    if chars[idx] in pos2_map:
                        mutations.append((idx, chars[idx], pos2_map[chars[idx]], f"trailing_digit_pos{idx}"))
                        chars[idx] = pos2_map[chars[idx]]

                # Series letters between RTO digits and last 4 digits MUST BE LETTERS
                start_series = 4 if chars[3].isdigit() else 3
                end_series = n - 4
                series_map = {"0": "O", "1": "I", "5": "S", "8": "B"}
                for idx in range(start_series, end_series):
                    if chars[idx] in series_map:
                        mutations.append((idx, chars[idx], series_map[chars[idx]], f"series_letter_pos{idx}"))
                        chars[idx] = series_map[chars[idx]]

    disambiguated = "".join(chars)
    valid_format = is_valid_indian_plate_format(disambiguated)
    return disambiguated, valid_format, mutations


def process_plate_text(
    raw_text: str,
    apply_disambiguation: bool = False,
) -> Tuple[str, bool]:
    """
    Convenience helper returning normalized text and format validity boolean.
    Preserves backward compatibility: defaults to apply_disambiguation=False.
    When apply_disambiguation=True, applies conservative positional disambiguation.
    """
    if apply_disambiguation:
        disambiguated, is_valid, _ = disambiguate_indian_plate_positions(raw_text)
        return disambiguated, is_valid
    normalized = normalize_license_plate(raw_text)
    format_valid = is_valid_indian_plate_format(normalized)
    return normalized, format_valid

