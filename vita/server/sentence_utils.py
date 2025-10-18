"""
Sentence extraction utilities for VITA text processing.

This module contains functions for intelligently extracting sentences from text,
handling edge cases like decimal numbers, abbreviations, and streaming text.
"""


def is_decimal_period(text: str, period_index: int) -> bool:
    """
    Check if a period at the given index is part of a decimal number.
    
    Args:
        text: The input text
        period_index: Index of the period character
        
    Returns:
        True if the period is part of a decimal number, False otherwise
    """
    if period_index == 0 or period_index == len(text) - 1:
        return False
    
    char_before = text[period_index - 1]
    char_after = text[period_index + 1]
    
    # Period is part of decimal if surrounded by digits
    if char_before.isdigit() and char_after.isdigit():
        return True
    
    # Also check for cases like "2.4 meters" where there might be a space after
    # but we want to keep it as part of the number
    if (char_before.isdigit() and 
        char_after == ' ' and 
        period_index + 2 < len(text) and 
        text[period_index + 2].isdigit()):
        return True
        
    return False


def is_potential_decimal_start(text: str, period_index: int) -> bool:
    """
    Check if a period might be the start of a decimal number (lookahead for streaming).
    
    This is used during streaming when we don't have the complete decimal yet.
    
    Args:
        text: The input text
        period_index: Index of the period character
        
    Returns:
        True if the period might be the start of a decimal number, False otherwise
    """
    if period_index == 0:
        return False
    
    char_before = text[period_index - 1]
    
    # Only consider it a potential decimal if there's a digit before the period
    if char_before.isdigit():
        return True
    
    return False


def is_abbreviation_period(text: str, period_index: int) -> bool:
    """
    Check if a period is part of a common abbreviation.
    
    Args:
        text: The input text
        period_index: Index of the period character
        
    Returns:
        True if the period is part of an abbreviation, False otherwise
    """
    if period_index == 0:
        return False
    
    char_before = text[period_index - 1]
    char_after = text[period_index + 1] if period_index + 1 < len(text) else 'END'
    
    # Common abbreviations: e.g., i.e., etc., vs., Dr., Mr., Mrs., etc.
    # Look for patterns like letter.letter or letter.space
    if char_before.isalpha():
        # Check for specific common abbreviations
        if period_index >= 1:
            # Single letter abbreviations followed by space or comma (not end of text)
            # Only treat as abbreviation if it's clearly an abbreviation context
            if char_before.lower() in 'egivs' and char_after in ' ,':
                # Additional check: make sure this isn't just the end of a word
                # Look for patterns that suggest abbreviation vs. end of word
                if period_index >= 2:
                    # Check if there are multiple letters before (suggesting end of word)
                    # vs. single letter (suggesting abbreviation)
                    char_before_before = text[period_index - 2]
                    if char_before_before.isalpha():
                        # Multiple letters before - likely end of word, not abbreviation
                        return False
                return True
            # Two letter abbreviations
            if period_index >= 2:
                two_chars = text[period_index-2:period_index].lower()
                if two_chars in ['dr', 'mr', 'ms', 'mrs', 'pm', 'am'] and (char_after in ' ,' or char_after == 'END'):
                    return True
            # Multi-part abbreviations like "e.g." where first period is followed by letter
            if char_before.lower() in 'ei' and char_after.isalpha():
                # Check if this is part of "e.g." or "i.e."
                if period_index + 1 < len(text):
                    next_char = text[period_index + 1]
                    if (char_before.lower() == 'e' and next_char.lower() == 'g') or \
                       (char_before.lower() == 'i' and next_char.lower() == 'e'):
                        return True
            
            # Time abbreviations like "p.m." and "a.m."
            if char_before.lower() in 'ap' and char_after.isalpha():
                # Check if this is the first period in "p.m." or "a.m."
                if char_after.lower() == 'm' and period_index + 2 < len(text) and text[period_index + 2] == '.':
                    return True
            elif char_before.lower() in 'pm' and char_after == ' ':
                # Check if this is the second period in "p.m." or "a.m."
                if period_index >= 2:
                    char_before_before = text[period_index - 2]
                    if char_before_before.lower() == '.' and char_before.lower() == 'm':
                        # This is the second period in "a.m." or "p.m."
                        return True
    
    return False


def extract_all_sentences(text: str, debug: bool = False) -> tuple[list[str], str]:
    """
    Extract all complete sentences from text, return sentences list and remaining text.
    
    This function intelligently handles:
    - Decimal numbers (e.g., "2.4 meters")
    - Abbreviations (e.g., "Dr.", "e.g.", "i.e.")
    - Sentence boundaries (periods followed by capital letters)
    - Streaming text (incomplete decimals)
    
    Args:
        text: The input text to process
        debug: If True, print debug information
        
    Returns:
        Tuple of (sentences_list, remaining_text)
    """
    sentences = []
    remaining = text
    start = 0
    i = 0
    
    while i < len(text):
        c = text[i]
        if c in '.!?\n':
            # Check if this period is part of a decimal number
            if c == '.' and is_decimal_period(text, i):
                if debug:
                    print(f"DEBUG: Skipping confirmed decimal period at index {i}: '{text[i-1:i+2]}'")
                i += 1
                continue
            
            # Check if this might be a decimal start (for streaming text)
            if c == '.' and is_potential_decimal_start(text, i):
                # For streaming text, be more conservative about splitting
                # If the period is at the end of text or followed by whitespace,
                # it might be an incomplete decimal - don't split yet
                if i == len(text) - 1:
                    # Period at end of text - could be incomplete decimal
                    if debug:
                        print(f"DEBUG: Skipping potential decimal period at end of text at index {i}: '{text[i-1:i+1]}'")
                    i += 1
                    continue
                elif i + 1 < len(text) and text[i + 1] in ' \t\n':
                    # Period followed by whitespace - could be incomplete decimal
                    # BUT: Check if this looks like a complete sentence before a new sentence
                    if i + 2 < len(text) and text[i + 2].isupper():
                        # Period followed by space and capital letter - likely sentence boundary
                        # Don't skip this period, treat it as sentence ending
                        if debug:
                            print(f"DEBUG: Period followed by space and capital letter - treating as sentence boundary at index {i}: '{text[i-1:i+3]}'")
                        pass
                    else:
                        # Period followed by whitespace but not a new sentence - skip
                        if debug:
                            print(f"DEBUG: Skipping potential decimal period followed by whitespace at index {i}: '{text[i-1:i+2]}'")
                        i += 1
                        continue
            
            # Check if this period is part of a common abbreviation
            if c == '.' and is_abbreviation_period(text, i):
                if debug:
                    print(f"DEBUG: Skipping abbreviation period at index {i}: '{text[i-2:i+2]}'")
                i += 1
                continue
            
            # This is a real sentence ending
            sentence = text[start:i+1].strip()
            if sentence:
                sentences.append(sentence)
                if debug:
                    print(f"DEBUG: Added sentence: '{sentence}'")
            
            # Skip whitespace after sentence ending
            start = i + 1
            while start < len(text) and text[start] in ' \t\n':
                start += 1
            remaining = text[start:]
        i += 1
    
    return sentences, remaining


def test_sentence_extraction():
    """
    Test function to verify sentence extraction works correctly.
    
    This function tests various edge cases including:
    - Decimal numbers
    - Abbreviations
    - Sentence boundaries
    - Complex sentences
    """
    test_cases = [
        # Basic sentences
        "Hello world.",
        "This is a test.",
        
        # Decimal numbers
        "The speed is 15.5 km/h.",
        "Move forward 0.5 meters.",
        "I need 2.5 kg of flour and 1.2 liters of water.",
        
        # Abbreviations
        "Dr. Smith went to the store.",
        "I can perform different dance types (e.g., greeting, inform, shake hands), but inten.",
        "The meeting is at 3 p.m. today.",
        
        # Sentence boundaries
        "My name is GO 2. I'm a quadruped robot designed for mobility and human interaction.",
        "I cannot make something 1 meter tall. I'm a small quadruped robot and cannot grow or change my size. I can only perform actions within my physical capabilities.",
        
        # Complex cases
        "I can move backward, but not in a fixed distance like 1 meter. I can move backward using continuous movement controls, which might allow me to move backward the desired distance.",
    ]
    
    print("Testing sentence extraction:")
    print("=" * 80)
    
    for i, test_text in enumerate(test_cases, 1):
        print(f"\nTest {i}: '{test_text}'")
        sentences, remaining = extract_all_sentences(test_text, debug=False)
        print(f"  Sentences ({len(sentences)}): {sentences}")
        print(f"  Remaining: '{remaining}'")
        
        # Validate results
        if len(sentences) == 0 and test_text.strip():
            print("  ❌ ERROR: No sentences extracted from non-empty text")
        elif remaining and not remaining.isspace():
            print(f"  ⚠️  WARNING: Non-empty remaining text: '{remaining}'")
        else:
            print("  ✅ OK")


if __name__ == "__main__":
    test_sentence_extraction()
