"""Language Manager Module

Handles multi-language support with text file based translations.
Languages are stored in /app/diller/ folder as .txt files.
"""
import os
import logging
from typing import Dict, List, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

class LanguageManager:
    """
    Manages language translations from text files.
    
    File format (each .txt file in diller/ folder):
    - Each line: key=value
    - Lines starting with # are comments
    - Empty lines are ignored
    """
    
    def __init__(self, languages_dir: str = None):
        self.languages_dir = languages_dir or os.path.join(
            os.path.dirname(os.path.dirname(__file__)), 'diller'
        )
        self._translations: Dict[str, Dict[str, str]] = {}
        self._available_languages: List[Dict[str, str]] = []
        self._default_language = 'tr'  # Turkish as default
        
        self._load_all_languages()
    
    def _load_all_languages(self):
        """Load all language files from the languages directory"""
        try:
            if not os.path.exists(self.languages_dir):
                os.makedirs(self.languages_dir)
                logger.warning(f"Created languages directory: {self.languages_dir}")
                return
            
            for filename in os.listdir(self.languages_dir):
                if filename.endswith('.txt') and not filename.startswith('README'):
                    lang_code = filename[:-4]  # Remove .txt
                    self._load_language(lang_code, os.path.join(self.languages_dir, filename))
            
            logger.info(f"Loaded {len(self._translations)} languages: {list(self._translations.keys())}")
            
        except Exception as e:
            logger.error(f"Error loading languages: {e}")
    
    def _load_language(self, lang_code: str, filepath: str):
        """Load a single language file"""
        try:
            translations = {}
            lang_name = self._get_language_name(lang_code)
            
            with open(filepath, 'r', encoding='utf-8') as f:
                for line_num, line in enumerate(f, 1):
                    line = line.strip()
                    
                    # Skip empty lines and comments
                    if not line or line.startswith('#'):
                        continue
                    
                    # Parse key=value
                    if '=' in line:
                        key, value = line.split('=', 1)
                        translations[key.strip()] = value.strip()
            
            self._translations[lang_code] = translations
            self._available_languages.append({
                'code': lang_code,
                'name': lang_name,
                'native_name': self._get_native_name(lang_code),
                'keys_count': len(translations)
            })
            
            logger.info(f"Loaded language '{lang_code}' with {len(translations)} translations")
            
        except Exception as e:
            logger.error(f"Error loading language file {filepath}: {e}")
    
    def _get_language_name(self, code: str) -> str:
        """Get English name for language code"""
        names = {
            'tr': 'Turkish',
            'en': 'English',
            'de': 'German',
            'fr': 'French',
            'es': 'Spanish',
            'ar': 'Arabic',
            'ru': 'Russian',
            'zh': 'Chinese',
            'ja': 'Japanese',
            'ko': 'Korean',
        }
        return names.get(code, code.upper())
    
    def _get_native_name(self, code: str) -> str:
        """Get native name for language code"""
        names = {
            'tr': 'Turkce',
            'en': 'English',
            'de': 'Deutsch',
            'fr': 'Francais',
            'es': 'Espanol',
            'ar': 'العربية',
            'ru': 'Русский',
            'zh': '中文',
            'ja': '日本語',
            'ko': '한국어',
        }
        return names.get(code, code.upper())
    
    def get_translations(self, lang_code: str = None) -> Dict[str, str]:
        """Get all translations for a language"""
        lang_code = lang_code or self._default_language
        
        if lang_code not in self._translations:
            # Fallback to default language
            lang_code = self._default_language
        
        if lang_code not in self._translations:
            # Fallback to English if default not available
            lang_code = 'en'
        
        return self._translations.get(lang_code, {})
    
    def get_translation(self, key: str, lang_code: str = None, default: str = None) -> str:
        """Get a single translation by key"""
        translations = self.get_translations(lang_code)
        return translations.get(key, default or key)
    
    def get_available_languages(self) -> List[Dict[str, str]]:
        """Get list of available languages"""
        return self._available_languages
    
    def reload_languages(self):
        """Reload all language files"""
        self._translations = {}
        self._available_languages = []
        self._load_all_languages()
    
    def add_translation(self, lang_code: str, key: str, value: str) -> bool:
        """Add or update a translation"""
        try:
            filepath = os.path.join(self.languages_dir, f"{lang_code}.txt")
            
            # Read existing content
            existing_lines = []
            if os.path.exists(filepath):
                with open(filepath, 'r', encoding='utf-8') as f:
                    existing_lines = f.readlines()
            
            # Check if key exists and update, or append
            key_found = False
            new_lines = []
            for line in existing_lines:
                if line.strip().startswith(f"{key}="):
                    new_lines.append(f"{key}={value}\n")
                    key_found = True
                else:
                    new_lines.append(line)
            
            if not key_found:
                new_lines.append(f"{key}={value}\n")
            
            # Write back
            with open(filepath, 'w', encoding='utf-8') as f:
                f.writelines(new_lines)
            
            # Update in-memory translations
            if lang_code not in self._translations:
                self._translations[lang_code] = {}
            self._translations[lang_code][key] = value
            
            return True
            
        except Exception as e:
            logger.error(f"Error adding translation: {e}")
            return False
    
    def create_language(self, lang_code: str, base_lang: str = 'en') -> bool:
        """Create a new language file based on existing one"""
        try:
            base_filepath = os.path.join(self.languages_dir, f"{base_lang}.txt")
            new_filepath = os.path.join(self.languages_dir, f"{lang_code}.txt")
            
            if os.path.exists(new_filepath):
                logger.warning(f"Language file already exists: {new_filepath}")
                return False
            
            if not os.path.exists(base_filepath):
                logger.error(f"Base language file not found: {base_filepath}")
                return False
            
            # Copy base file
            with open(base_filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Update header
            header = f"# {self._get_language_name(lang_code)} Language File\n"
            header += f"# Created from {base_lang}.txt\n"
            header += "# Please translate all values\n\n"
            
            with open(new_filepath, 'w', encoding='utf-8') as f:
                f.write(header + content)
            
            # Reload to include new language
            self.reload_languages()
            
            return True
            
        except Exception as e:
            logger.error(f"Error creating language: {e}")
            return False


# Global instance
_language_manager: Optional[LanguageManager] = None

def get_language_manager() -> LanguageManager:
    """Get the global language manager instance"""
    global _language_manager
    if _language_manager is None:
        _language_manager = LanguageManager()
    return _language_manager
