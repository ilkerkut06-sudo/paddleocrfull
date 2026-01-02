# DIL DOSYALARI KLASORU
# ====================

Bu klasorde sistem dil dosyalari bulunur.

## Dosya Formati
- Her dil icin bir .txt dosyasi olusturun (ornek: tr.txt, en.txt, de.txt)
- Dosya adi dil kodu olmalidir (ISO 639-1)
- UTF-8 kodlamasi kullanin

## Satir Formati
anahtar=deger

Ornekler:
app.title=Turkiye Plaka Tanima Sistemi
nav.dashboard=Kontrol Paneli
button.save=Kaydet

## Kurallar
1. Bos satirlar yoksayilir
2. # ile baslayan satirlar yorum satiridir
3. = isareti anahtar ve degeri ayirir
4. Anahtarlar nokta ile kategorize edilebilir (app.title, nav.dashboard)
5. Ozel karakterler direkt yazilabilir (UTF-8)

## Yeni Dil Ekleme
1. Mevcut bir dil dosyasini kopyalayin (ornek: tr.txt)
2. Yeni dosya adi verin (ornek: de.txt - Almanca icin)
3. Tum degerleri yeni dile cevirin
4. Sistemi yeniden baslatin

## Mevcut Diller
- tr.txt = Turkce (varsayilan)
- en.txt = Ingilizce

## Desteklenen Kategoriler
- app.* = Genel uygulama
- status.* = Durum mesajlari
- nav.* = Navigasyon
- dashboard.* = Kontrol paneli
- camera.* = Kamera
- apartment.* = Daire
- vehicle.* = Arac
- plate.* = Plaka
- log.* = Kayitlar
- settings.* = Ayarlar
- test.* = Test
- engine.* = Motor
- button.* = Butonlar
- msg.* = Mesajlar
