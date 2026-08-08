import subprocess
import time
import os
import signal
import sys

# --- AYARLAR ---
STREAM_URL = "rtmp://a.rtmp.youtube.com/live2"
STREAM_KEY = "BURAYA_YAYIN_ANAHTARINI_YAZ"  # YouTube Studio > Yayın > Stream key
APP_URL = "http://localhost:5000"
RESOLUTION = "1080x1920" # Portre mod

processes = []

def signal_handler(sig, frame):
    print("\n[*] Yayın durduruluyor, işlemler kapatılıyor...")
    for p in processes:
        try:
            p.terminate()
        except:
            pass
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

def run_headless_stream():
    print(f"[*] [{time.ctime()}] Headless yayın başlatılıyor...")
    
    try:
        # 0. Ses Sistemi Yapılandırması (Definitif Çözüm)
        print("[*] Ses sistemi (PulseAudio & ALSA Bridge) yapılandırılıyor...")
        subprocess.run(["pulseaudio", "-k"], stderr=subprocess.DEVNULL)
        subprocess.run(["rm", "-rf", "/root/.config/pulse/*"], stderr=subprocess.DEVNULL)
        subprocess.run(["rm", "-rf", "/var/run/pulse/*"], stderr=subprocess.DEVNULL)
        
        # ALSA'yı Pulse'a Zorla Yönlendir
        with open("/etc/asound.conf", "w") as f:
            f.write('pcm.!default { type pulse }\nctl.!default { type pulse }')
        
        time.sleep(2)
        
        # PulseAudio Sistem Modu
        os.environ["PULSE_SERVER"] = "unix:/var/run/pulse/native"
        subprocess.Popen(["pulseaudio", "--daemonize", "--system", "--disallow-exit", "--log-target=syslog"], 
                         stderr=subprocess.DEVNULL)
        time.sleep(5)

        # Sanal Hoparlör
        subprocess.run(["pactl", "load-module", "module-null-sink", "sink_name=yayin_sink"], stderr=subprocess.DEVNULL)
        subprocess.run(["pactl", "set-default-sink", "yayin_sink"], stderr=subprocess.DEVNULL)
        
        # 1. Sanal Ekran (Xvfb)
        print("[*] Xvfb başlatılıyor...")
        xvfb_proc = subprocess.Popen(["Xvfb", ":99", "-screen", "0", f"{RESOLUTION}x24", "-ac"])
        processes.append(xvfb_proc)
        os.environ["DISPLAY"] = ":99"
        time.sleep(3)

        # 2. Tarayıcı (Google Chrome - Snap Değil!)
        print("[*] Tarayıcı başlatılıyor...")
        # Önce tam yolu dene, sonra aliasları
        browser_commands = [
            "/usr/bin/google-chrome-stable", 
            "/usr/bin/google-chrome", 
            "google-chrome-stable",
            "google-chrome",
            "chromium-browser" # En son çare
        ]
        browser_proc = None
        
        # Kesin ortam değişkenleri
        env = os.environ.copy()
        env["PULSE_SERVER"] = "unix:/var/run/pulse/native"
        env["DISPLAY"] = ":99"

        common_flags = [
            "--kiosk",
            "--no-sandbox",
            "--disable-gpu",
            "--disable-software-rasterizer",
            "--disable-dev-shm-usage",
            "--no-first-run",
            "--window-size=1080,1920",
            "--autoplay-policy=no-user-gesture-required",
            "--disable-translate",
            "--disable-features=Translate,TranslateUI",
            "--lang=tr",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-infobars",
            "--user-data-dir=/tmp/vps-chrome-profile",
            APP_URL
        ]

        for cmd in browser_commands:
            try:
                print(f"[*] {cmd} deneniyor...")
                # Hata ayıklama için çıktıları yakala
                browser_proc = subprocess.Popen(
                    [cmd] + common_flags, 
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                
                # Başlaması için bekle
                time.sleep(7)
                
                if browser_proc.poll() is None:
                    print(f"[+] {cmd} başarıyla başlatıldı.")
                    processes.append(browser_proc)
                    break
                else:
                    stdout, stderr = browser_proc.communicate()
                    print(f"[!] {cmd} çöktü veya başlamadı.")
                    if stderr: print(f"Hata Çıktısı:\n{stderr}")
            except Exception as e:
                print(f"[!] {cmd} çalıştırılırken hata oluştu: {e}")
                continue

        if not browser_proc:
            raise Exception("Tarayıcı başlatılamadı! Lütfen google-chrome-stable kurulu olduğundan emin olun.")
        
        time.sleep(10)
        
        # 3. FFmpeg Yayını (Retry Mekanizmalı)
        print("[*] FFmpeg yayına başlıyor...")
        ffmpeg_cmd = [
            "ffmpeg",
            "-f", "x11grab", "-draw_mouse", "0", "-r", "30", "-s", RESOLUTION, "-i", ":99.0",
            "-f", "pulse", "-i", "yayin_sink.monitor", 
            "-c:v", "libx264", "-preset", "ultrafast", 
            "-tune", "zerolatency", # Latency optimization
            "-b:v", "6800k", "-maxrate", "6800k", "-bufsize", "13600k",
            "-pix_fmt", "yuv420p", "-g", "60",
            "-c:a", "aac", "-b:a", "128k", "-ar", "44100",
            "-f", "flv", f"{STREAM_URL}/{STREAM_KEY}"
        ]

        # Retry loop for FFmpeg
        while True:
            print(f"[*] FFmpeg çalıştırılıyor (Zaman: {time.ctime()})...")
            # Log output to identify errors
            with open("ffmpeg_error.log", "a") as log_file:
                log_file.write(f"\n--- Stream Start: {time.ctime()} ---\n")
                process = subprocess.Popen(ffmpeg_cmd, env=env, stdout=log_file, stderr=log_file)
                processes.append(process)
                
                # Check status periodically
                while process.poll() is None:
                    time.sleep(5)
                
                print(f"[!] FFmpeg durdu! Hata kodu: {process.returncode}. 5 saniye sonra tekrar denenecek...")
                log_file.write(f"\n--- Stream Stopped: {time.ctime()} (Exit Code: {process.returncode}) ---\n")
            
            time.sleep(5)



        
    except Exception as e:
        print(f"[!] HATA: {e}")
    finally:
        signal_handler(None, None)



if __name__ == "__main__":
    run_headless_stream()
