"""Turkish License Plate Validator

Turkish plate format: NN AAA NNNN
- NN: City code (01-81)
- AAA: 1-3 letters (only A-Z, no Turkish special characters)
- NNNN: 2-4 digits

Examples:
- 34 ABC 1234 (Istanbul)
- 06 A 12 (Ankara)
- 35 AB 123 (Izmir)
"""
import re
from typing import Optional, Tuple

class TurkishPlateValidator:
    """
    Validates and normalizes Turkish license plates.
    Strictly enforces Turkish plate format - no Turkish special characters allowed.
    """
    
    # City codes: 01 (Adana) to 81 (Düzce)
    VALID_CITY_CODES = set(range(1, 82))
    
    # Patterns for different plate formats
    # Format: City Code (2 digits) + Letters (1-3) + Numbers (2-4)
    PLATE_PATTERNS = [
        # Standard patterns
        r'^(\d{2})\s*([A-Z]{1,3})\s*(\d{2,4})$',
        # With space or dash separators
        r'^(\d{2})[-\s]?([A-Z]{1,3})[-\s]?(\d{2,4})$',
    ]
    
    # Characters that might be misread by OCR
    OCR_CORRECTIONS = {
        '0': 'O',  # Zero to O (in letter section)
        'O': '0',  # O to zero (in number section)
        '1': 'I',  # One to I (in letter section)
        'I': '1',  # I to one (in number section)
        'L': '1',  # L to one (in number section)
        '5': 'S',  # 5 to S (in letter section)
        'S': '5',  # S to 5 (in number section)
        '8': 'B',  # 8 to B (in letter section)
        'B': '8',  # B to 8 (in number section)
        '6': 'G',  # 6 to G (in letter section)
        '2': 'Z',  # 2 to Z (in letter section)
        'Z': '2',  # Z to 2 (in number section)
    }
    
    # Turkish special characters that are NOT allowed
    TURKISH_CHARS = set('ÇĞİÖŞÜçğıöşü')
    
    @classmethod
    def normalize(cls, plate_text: str) -> str:
        """
        Normalize plate text by:
        - Converting to uppercase
        - Removing special characters
        - Removing extra whitespace
        """
        if not plate_text:
            return ""
        
        # Convert to uppercase
        result = plate_text.upper()
        
        # Remove Turkish special characters
        for char in cls.TURKISH_CHARS:
            result = result.replace(char.upper(), '')
            result = result.replace(char, '')
        
        # Replace common Turkish char mappings
        replacements = {
            'Ç': 'C', 'Ğ': 'G', 'İ': 'I', 'Ö': 'O', 'Ş': 'S', 'Ü': 'U',
            'ç': 'C', 'ğ': 'G', 'ı': 'I', 'ö': 'O', 'ş': 'S', 'ü': 'U'
        }
        for old, new in replacements.items():
            result = result.replace(old, new)
        
        # Keep only alphanumeric and spaces
        result = re.sub(r'[^A-Z0-9\s]', '', result)
        
        # Normalize whitespace
        result = ' '.join(result.split())
        
        return result.strip()
    
    @classmethod
    def validate(cls, plate_text: str) -> Tuple[bool, Optional[str], Optional[str]]:
        """
        Validate a Turkish license plate.
        
        Returns:
            Tuple of (is_valid, normalized_plate, error_message)
        """
        if not plate_text:
            return False, None, "Empty plate text"
        
        # Normalize the input
        normalized = cls.normalize(plate_text)
        
        if not normalized:
            return False, None, "No valid characters found"
        
        # Try each pattern
        for pattern in cls.PLATE_PATTERNS:
            match = re.match(pattern, normalized.replace(' ', ''))
            if match:
                city_code = int(match.group(1))
                letters = match.group(2)
                numbers = match.group(3)
                
                # Validate city code
                if city_code not in cls.VALID_CITY_CODES:
                    return False, None, f"Invalid city code: {city_code}"
                
                # Validate letter count (1-3)
                if not (1 <= len(letters) <= 3):
                    return False, None, f"Invalid letter count: {len(letters)}"
                
                # Validate number count (2-4)
                if not (2 <= len(numbers) <= 4):
                    return False, None, f"Invalid number count: {len(numbers)}"
                
                # Check for any Turkish special characters
                if any(c in cls.TURKISH_CHARS for c in plate_text):
                    return False, None, "Turkish special characters detected"
                
                # Format the normalized plate
                formatted_plate = f"{city_code:02d} {letters} {numbers}"
                return True, formatted_plate, None
        
        return False, None, "Does not match Turkish plate format"
    
    @classmethod
    def try_ocr_corrections(cls, plate_text: str) -> Tuple[bool, Optional[str]]:
        """
        Try to correct common OCR mistakes and validate.
        
        Returns:
            Tuple of (is_valid, corrected_plate)
        """
        # First try without corrections
        is_valid, normalized, _ = cls.validate(plate_text)
        if is_valid:
            return True, normalized
        
        # Try OCR corrections
        normalized = cls.normalize(plate_text)
        if len(normalized) < 5:
            return False, None
        
        # Extract potential parts
        text = normalized.replace(' ', '')
        
        # Try to identify city code (first 2 digits)
        if len(text) >= 2 and text[:2].isdigit():
            city_part = text[:2]
            rest = text[2:]
            
            # Find where letters end and numbers begin
            letter_end = 0
            for i, c in enumerate(rest):
                if c.isalpha():
                    letter_end = i + 1
                elif c.isdigit() and letter_end > 0:
                    break
            
            if letter_end > 0:
                letter_part = rest[:letter_end]
                number_part = rest[letter_end:]
                
                # Apply corrections to letter part (digits -> letters)
                corrected_letters = ''
                for c in letter_part:
                    if c.isdigit() and c in cls.OCR_CORRECTIONS:
                        corrected_letters += cls.OCR_CORRECTIONS[c]
                    elif c.isalpha():
                        corrected_letters += c
                
                # Apply corrections to number part (letters -> digits)
                corrected_numbers = ''
                for c in number_part:
                    if c.isalpha() and c in cls.OCR_CORRECTIONS:
                        corrected_numbers += cls.OCR_CORRECTIONS[c]
                    elif c.isdigit():
                        corrected_numbers += c
                
                # Try to validate corrected plate
                corrected = f"{city_part} {corrected_letters} {corrected_numbers}"
                is_valid, normalized, _ = cls.validate(corrected)
                if is_valid:
                    return True, normalized
        
        return False, None
    
    @classmethod
    def get_city_name(cls, city_code: int) -> Optional[str]:
        """Get city name from city code"""
        CITY_NAMES = {
            1: "Adana", 2: "Adıyaman", 3: "Afyonkarahisar", 4: "Ağrı", 5: "Amasya",
            6: "Ankara", 7: "Antalya", 8: "Artvin", 9: "Aydın", 10: "Balıkesir",
            11: "Bilecik", 12: "Bingöl", 13: "Bitlis", 14: "Bolu", 15: "Burdur",
            16: "Bursa", 17: "Çanakkale", 18: "Çankırı", 19: "Çorum", 20: "Denizli",
            21: "Diyarbakır", 22: "Edirne", 23: "Elazığ", 24: "Erzincan", 25: "Erzurum",
            26: "Eskişehir", 27: "Gaziantep", 28: "Giresun", 29: "Gümüşhane", 30: "Hakkari",
            31: "Hatay", 32: "Isparta", 33: "Mersin", 34: "İstanbul", 35: "İzmir",
            36: "Kars", 37: "Kastamonu", 38: "Kayseri", 39: "Kırklareli", 40: "Kırşehir",
            41: "Kocaeli", 42: "Konya", 43: "Kütahya", 44: "Malatya", 45: "Manisa",
            46: "Kahramanmaraş", 47: "Mardin", 48: "Muğla", 49: "Muş", 50: "Nevşehir",
            51: "Niğde", 52: "Ordu", 53: "Rize", 54: "Sakarya", 55: "Samsun",
            56: "Siirt", 57: "Sinop", 58: "Sivas", 59: "Tekirdağ", 60: "Tokat",
            61: "Trabzon", 62: "Tunceli", 63: "Şanlıurfa", 64: "Uşak", 65: "Van",
            66: "Yozgat", 67: "Zonguldak", 68: "Aksaray", 69: "Bayburt", 70: "Karaman",
            71: "Kırıkkale", 72: "Batman", 73: "Şırnak", 74: "Bartın", 75: "Ardahan",
            76: "Iğdır", 77: "Yalova", 78: "Karabük", 79: "Kilis", 80: "Osmaniye",
            81: "Düzce"
        }
        return CITY_NAMES.get(city_code)
    
    @classmethod
    def extract_city_code(cls, plate: str) -> Optional[int]:
        """Extract city code from a validated plate"""
        is_valid, normalized, _ = cls.validate(plate)
        if is_valid and normalized:
            return int(normalized[:2])
        return None


# Quick test
if __name__ == "__main__":
    test_plates = [
        "34 ABC 1234",  # Valid Istanbul
        "06 A 12",       # Valid Ankara
        "35 AB 123",     # Valid Izmir
        "99 ABC 123",    # Invalid city code
        "34 ABCD 123",   # Invalid letter count
        "34 A 1",        # Invalid number count
        "34ABC1234",     # Valid without spaces
        "34-ABC-1234",   # Valid with dashes
    ]
    
    for plate in test_plates:
        is_valid, normalized, error = TurkishPlateValidator.validate(plate)
        print(f"{plate} -> Valid: {is_valid}, Normalized: {normalized}, Error: {error}")
