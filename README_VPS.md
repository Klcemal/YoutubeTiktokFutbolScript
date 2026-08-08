# VPS Tek Tıkla Kurulum ve Yayın Rehberi

Bu sistem, VPS (Linux) üzerinde yayını otomatik olarak kurmanız ve başlatmanız için optimize edilmiştir.

## 1. Hazırlık ve Manuel Kurulum

Eğer otomatik kurulumda hata alıyorsanız, aşağıdaki komutları tek tek çalıştırarak tarayıcıyı manuel kurabilirsiniz:

### Google Chrome Manuel Kurulum:
```bash
wget https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
sudo apt install ./google-chrome-stable_current_amd64.deb -y
```

### Ardından Diğer Bağımlılıkları ve Scripti Kurun:
```bash
chmod +x kurulum.sh
./kurulum.sh
```


**Bu script ne yapar?**
- Gerekli sistem paketlerini (Python, Chromium, FFmpeg, Screen vb.) kurar.
- Python sanal ortamını (venv) oluşturur.
- Gerekli kütüphaneleri yükler.
- Size **Yayın Anahtarınızı (Stream Key)** sorar ve otomatik kaydeder.

## 2. Yayını Başlatma

Kurulum bittikten sonra veya sunucuyu her açtığınızda yayını başlatmak için:

```bash
./yayin_baslat.sh
```

**Not:** Bu komut yayını `screen` içinde arka planda başlatır. Sunucu bağlantınız kopsa bile yayın devam eder.

## 3. Yayını Takip Etme ve Kontrol

- **Arka plandaki yayına (terminaline) girmek için:**
  ```bash
  screen -r yayin_botu
  ```

- **Oturumdan Ayrılma (Arka planda bırakma):**
  Terminalin içine girdikten sonra `CTRL + A` yapıp ardından `D` tuşuna basın.

- **Yayını Tamamen Durdurma:**
  Oturuma girin (`screen -r yayin_botu`) ve `CTRL + C` tuşlarına basarak işlemleri durdurun. Ardından `exit` yazarak oturumu kapatabilirsiniz.

---
> [!IMPORTANT]
> Eğer `vps_yayin_baslat.py` içindeki ayarları manuel değiştirmek isterseniz `STREAM_KEY` alanını güncellemeyi unutmayın!

