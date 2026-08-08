#!/bin/bash

# Renkli çıktılar
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

SESSION_NAME="yayin_botu"

# Screen oturumunu kontrol et
if screen -list | grep -q "$SESSION_NAME"; then
    echo -e "${RED}[!] Zaten çalışan bir '$SESSION_NAME' oturumu var.${NC}"
    echo -e "${YELLOW}[*] Bağlanmak için:${NC} screen -r $SESSION_NAME"
    exit 1
fi

echo -e "${YELLOW}[*] Yayın botu başlatılıyor...${NC}"

# TIKTOK_USERNAME Sor
read -p "$(echo -e ${YELLOW}"[*] TikTok Kullanıcı Adını girin (Örn: @kullaniciadi): "${NC})" TIKTOK_USERNAME
if [ -z "$TIKTOK_USERNAME" ]; then
    echo -e "${RED}[!] Kullanıcı Adı boş bırakılamaz!${NC}"
    exit 1
fi

# MOD Sor
echo -e "${YELLOW}[*] Yayın Modu Seçin:${NC}"
echo -e "  1) Standart Mod (4 Takım Liste)"
echo -e "  2) Turnuva Modu (Bracket)"
read -p "$(echo -e ${YELLOW}"Seçiminiz (1-2): "${NC})" MOD_CHOICE

if [ "$MOD_CHOICE" == "2" ]; then
    APP_MODE="tournament"
    echo -e "${GREEN}[+] Turnuva Modu Seçildi.${NC}"
else
    APP_MODE="standard"
    echo -e "${GREEN}[+] Standart Mod Seçildi.${NC}"
fi

# Virtual Environment kontrolü ve Bağımlılık Kontrolü
if [ -d "venv" ]; then
    PYTHON_CMD="./venv/bin/python3"
    PIP_CMD="./venv/bin/pip"
else
    PYTHON_CMD="python3"
    PIP_CMD="pip3"
fi

# Gunicorn yüklü mü kontrol et, değilse yükle
if ! $PYTHON_CMD -c "import gunicorn" &> /dev/null; then
    echo -e "${YELLOW}[*] Gunicorn bulunamadı, yükleniyor...${NC}"
    $PIP_CMD install gunicorn
fi

# Screen içinde Flask (Gunicorn) ve Yayını Başlat
screen -dmS "$SESSION_NAME" bash -c "export TIKTOK_USERNAME=$TIKTOK_USERNAME; export APP_MODE=$APP_MODE; export DISPLAY=:99; $PYTHON_CMD -m gunicorn --worker-class gthread --threads 4 -w 1 -b 0.0.0.0:5000 app:app & sleep 5; $PYTHON_CMD vps_yayin_baslat.py; exec bash"


echo -e "${GREEN}[+] Yayın '$SESSION_NAME' adıyla arka planda başlatıldı.${NC}"
echo -e "${YELLOW}[*] Panel ekranına bakmak için:${NC} screen -r $SESSION_NAME"
echo -e "${YELLOW}[*] Panelden çıkmak için:${NC} CTRL + A ve sonra D tuşlarına basın."
