# Turkish LPR System - Windows Installation

## Gereksinimler / Requirements

1. **Python 3.9+**
   - Download: https://www.python.org/downloads/
   - Installation: Add Python to PATH

2. **Node.js 18+**
   - Download: https://nodejs.org/
   - LTS version recommended

3. **MongoDB 6.0+**
   - Download: https://www.mongodb.com/try/download/community
   - Install as Windows Service (recommended)

## Kurulum / Installation

1. `kurulum.bat` dosyasini calistirin
   Run `kurulum.bat`

## Kullanim / Usage

### Sistemi Baslatma / Start System
```
baslat.bat
```

### Sistemi Durdurma / Stop System  
```
durdur.bat
```

## URL Adresleri / URLs

- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8001
- **API Docs:** http://localhost:8001/docs

## Dil Degistirme / Change Language

1. Ayarlar (Settings) ikonuna tiklayin
2. Dil (Language) bolumunden dil secin
3. Kaydet (Save) butonuna tiklayin

## Yeni Dil Ekleme / Add New Language

1. `diller/` klasorune gidin
2. `tr.txt` veya `en.txt` dosyasini kopyalayin
3. Yeni dil kodu ile adlandirin (ornek: `de.txt`)
4. Tum satirlari yeni dile cevirin
5. Sistemi yeniden baslatin

## Sorun Giderme / Troubleshooting

### MongoDB baglanti hatasi
- MongoDB servisinin calistigindan emin olun
- Windows Services'den MongoDB durumunu kontrol edin

### Port cakismasi
- 3000 veya 8001 portlarinin baska uygulamalar tarafindan kullanilmadigindan emin olun

### Python kutuphane hatasi
- `pip install -r backend/requirements.txt` komutunu calistirin

## Destek / Support

Sorunlar icin GitHub Issues kullanin.
