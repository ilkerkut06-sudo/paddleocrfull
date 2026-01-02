import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import axios from 'axios';

const API_URL = process.env.REACT_APP_BACKEND_URL || '';

// Language Context
const LanguageContext = createContext();

// Default translations (fallback)
const defaultTranslations = {
  'app.title': 'Turkish LPR System',
  'app.subtitle': 'License Plate Recognition',
  'status.running': 'Running',
  'status.stopped': 'Stopped',
  'nav.dashboard': 'Dashboard',
  'nav.cameras': 'Cameras',
  'nav.apartments': 'Apartments',
  'nav.vehicles': 'Vehicles',
  'nav.logs': 'Logs',
  'nav.settings': 'Settings',
};

export function LanguageProvider({ children }) {
  const [currentLanguage, setCurrentLanguage] = useState(() => {
    return localStorage.getItem('lpr_language') || 'tr';
  });
  const [translations, setTranslations] = useState(defaultTranslations);
  const [availableLanguages, setAvailableLanguages] = useState([]);
  const [loading, setLoading] = useState(true);

  // Fetch available languages
  const fetchLanguages = useCallback(async () => {
    try {
      const res = await axios.get(`${API_URL}/api/languages`);
      setAvailableLanguages(res.data);
    } catch (err) {
      console.error('Failed to fetch languages', err);
      // Set default languages if API fails
      setAvailableLanguages([
        { code: 'tr', name: 'Turkish', native_name: 'Turkce' },
        { code: 'en', name: 'English', native_name: 'English' },
      ]);
    }
  }, []);

  // Fetch translations for current language
  const fetchTranslations = useCallback(async (langCode) => {
    try {
      setLoading(true);
      const res = await axios.get(`${API_URL}/api/languages/${langCode}`);
      setTranslations(res.data.translations || defaultTranslations);
    } catch (err) {
      console.error(`Failed to fetch translations for ${langCode}`, err);
      setTranslations(defaultTranslations);
    } finally {
      setLoading(false);
    }
  }, []);

  // Change language
  const changeLanguage = useCallback((langCode) => {
    setCurrentLanguage(langCode);
    localStorage.setItem('lpr_language', langCode);
    fetchTranslations(langCode);
  }, [fetchTranslations]);

  // Get translation by key
  const t = useCallback((key, defaultValue = null) => {
    return translations[key] || defaultValue || key;
  }, [translations]);

  // Initial load
  useEffect(() => {
    fetchLanguages();
    fetchTranslations(currentLanguage);
  }, []);

  const value = {
    currentLanguage,
    changeLanguage,
    translations,
    availableLanguages,
    loading,
    t,
    fetchLanguages,
    fetchTranslations,
  };

  return (
    <LanguageContext.Provider value={value}>
      {children}
    </LanguageContext.Provider>
  );
}

// Hook to use language context
export function useLanguage() {
  const context = useContext(LanguageContext);
  if (!context) {
    throw new Error('useLanguage must be used within a LanguageProvider');
  }
  return context;
}

// HOC for class components
export function withLanguage(Component) {
  return function WrappedComponent(props) {
    const languageContext = useLanguage();
    return <Component {...props} {...languageContext} />;
  };
}

export default LanguageContext;
