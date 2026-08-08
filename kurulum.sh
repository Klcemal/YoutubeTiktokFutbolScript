#!/bin/bash

# Renkli çıktılar
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${YELLOW}[*] YouTube Yayın Botu Kurulumu Başlatılıyor...${NC}"

# 1. Sistem Güncelleme
echo -e "${YELLOW}[*] Sistem paketleri güncelleniyor...${NC}"
sudo apt update -y

# 2. Gerekli Sistem Paketlerini Kurma
echo -e "${YELLOW}[*] Gerekli sistem paketleri kuruluyor...${NC}"
sudo apt update
sudo apt install wget gnupg python3 python3-pip python3-venv screen xvfb ffmpeg pulseaudio dbus-x11 libnss3 libatk1.0-0 libatk-bridge2.0-0 libcups2 libdrm2 libxkbcommon0 libxcomposite1 libxdamage1 libxrandr2 libgbm1 libasound2 alsa-utils fonts-noto-color-emoji -y


# 2.1 Chromium Snap'i Temizle (Ses sorunlarını önlemek için şart!)
echo -e "${YELLOW}[*] Snap Chromium kaldırılıyor (Ses uyumluluğu için)...${NC}"
sudo snap remove chromium 2>/dev/null
sudo apt purge chromium-browser* -y 2>/dev/null

# 2.2 Gerçek Google Chrome Kur (Resmi Repo)
echo -e "${YELLOW}[*] Google Chrome kuruluyor...${NC}"
wget -q -O - https://dl.google.com/linux/linux_signing_key.pub | sudo gpg --dearmor -o /usr/share/keyrings/google-chrome.gpg
echo "deb [arch=amd64 signed-by=/usr/share/keyrings/google-chrome.gpg] http://dl.google.com/linux/chrome/deb/ stable main" | sudo tee /etc/apt/sources.list.d/google-chrome.list
sudo apt update
sudo apt install google-chrome-stable -y
sudo apt install -f -y # Eksik bağımlılıkları tamamla

# 2.3 Ses Sistemi Köprüsü (ALSA to Pulse)
echo -e "${YELLOW}[*] Ses köprüsü yapılandırılıyor...${NC}"
sudo tee /etc/asound.conf <<EOF
pcm.!default { type pulse }
ctl.!default { type pulse }
EOF

# 2.4 PulseAudio Root Ayarları
if [ "$(id -u)" -eq 0 ]; then
    echo -e "${YELLOW}[*] Root kullanıcısı için PulseAudio yetkileri ayarlanıyor...${NC}"
    sudo sed -i 's/; system-instance = no/system-instance = yes/g' /etc/pulse/daemon.conf
    sudo sed -i 's/; allow-exit = yes/allow-exit = no/g' /etc/pulse/daemon.conf
    
    # Grupları oluştur ve kullanıcıyı ekle
    sudo groupadd -g 124 pulse-access 2>/dev/null
    sudo usermod -aG pulse-access root 2>/dev/null
    
    # DBUS Fix
    export $(dbus-launch)
    grep -q "dbus-launch" ~/.bashrc || echo 'export $(dbus-launch)' >> ~/.bashrc
fi





# 3. Python Sanal Ortam Oluşturma
echo -e "${YELLOW}[*] Python sanal ortamı oluşturuluyor...${NC}"
python3 -m venv venv
source venv/bin/activate

# 4. Bağımlılıkları Kurma
echo -e "${YELLOW}[*] Python kütüphaneleri kuruluyor...${NC}"
pip install --upgrade pip
if [ -f "requirements.txt" ]; then
    pip install -r requirements.txt
else
    pip install flask pytchat
fi

# 5. Yayın Anahtarı Yapılandırması
echo -e "${YELLOW}[*] Yapılandırma...${NC}"
read -p "YouTube Yayın Anahtarınızı (Stream Key) girin: " STREAM_KEY

if [ ! -z "$STREAM_KEY" ]; then
    # vps_yayin_baslat.py içindeki anahtarı değiştir
    sed -i "s/STREAM_KEY = \"BURAYA_YAYIN_ANAHTARINI_YAZ\"/STREAM_KEY = \"$STREAM_KEY\"/g" vps_yayin_baslat.py
    echo -e "${GREEN}[+] Yayın anahtarı kaydedildi.${NC}"
else
    echo -e "${RED}[!] Yayın anahtarı girilmedi. Lütfen daha sonra vps_yayin_baslat.py dosyasını el ile düzenleyin.${NC}"
fi

# 6. Dosya İzinleri
chmod +x yayin_baslat.sh 2>/dev/null

echo -e "\n${GREEN}[SUCCESS] Kurulum tamamlandı!${NC}"
echo -e "${YELLOW}[*] Yayını başlatmak için:${NC} ./yayin_baslat.sh"
