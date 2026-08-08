import time
import os
import random
import threading
from flask import Flask, jsonify, send_from_directory
import atexit
import pytchat

app = Flask(__name__, static_folder='static')
app.config["JSON_AS_ASCII"] = False

# --- CONFIGURATION ---
YOUTUBE_VIDEO_ID = os.environ.get("YOUTUBE_VIDEO_ID", "")   # YouTube Video/Yayın ID (API key gerekmez)
STANDARD_DURATION = 180     # Standard mode duration (3 minutes)
SEMIFINAL_DURATION = 120    # Semifinals duration (2 minutes)
FINAL_DURATION = 180        # Final duration (3 minutes)
DEFAULT_DURATION = STANDARD_DURATION
APP_MODE = os.environ.get("APP_MODE", "standard") # standard or tournament

CELEBRATION_DURATION = 180  # şimdilik kullanılmıyor

# --- STATE ---
state_lock = threading.RLock()

def initialize_tournament():
    """
    Rastgele eşleşmelerle turnuva yapısını oluşturur.
    """
    teams = ["Fenerbahçe", "Galatasaray", "Trabzonspor", "Beşiktaş"]
    random.shuffle(teams)
    
    return {
        "stage": "SF1", # SF1, SF2, FINAL, COMPLETED
        "matches": {
            "SF1": {"teams": [teams[0], teams[1]], "winner": None, "scores": {teams[0]: 0, teams[1]: 0}},
            "SF2": {"teams": [teams[2], teams[3]], "winner": None, "scores": {teams[2]: 0, teams[3]: 0}},
            "FINAL": {"teams": [None, None], "winner": None, "scores": {}}
        },
        "champion": None
    }

voting_state = {
    "scores": {
        "Fenerbahçe": 0,
        "Galatasaray": 0,
        "Beşiktaş": 0,
        "Trabzonspor": 0
    },
    "win_counts": {
        "Fenerbahçe": 0,
        "Galatasaray": 0,
        "Beşiktaş": 0,
        "Trabzonspor": 0
    },
    "tournament_win_counts": {
        "Fenerbahçe": 0,
        "Galatasaray": 0,
        "Trabzonspor": 0,
        "Beşiktaş": 0
    },
    "start_time": time.time(),
    "is_frozen": False,
    "winner": None,
    "last_winner": None,
    "current_music_team": None,
    "time_left": DEFAULT_DURATION,
    "user_votes": {},       # {username: count}
    "user_donations": {},   # {username: total_amount}
    "latest_event": None,
    "round_mvp": None,
    "round_duration": DEFAULT_DURATION,
    "members": set(),
    "liked_users": set(),
    "user_message_counts": {},
    "user_team_preference": {}, # {username: team}
    "commentary_message": "Maç başladı! Tribünlerin sesi yükseliyor!",
    "last_leader": None,
    "is_celebrating": False,
    "celebration_start_time": 0,
    "mode": APP_MODE,
    "last_tournament_winner": None,
    "tournament": initialize_tournament(),
    "is_whistling": False,
    "whistle_start_time": 0,
    "lucky_2x_active": False,
    "user_likes_buffer": {}
}


# --- KEYWORD MAPPING ---
KEYWORDS = {
    # Fenerbahçe
    "fener": "Fenerbahçe",
    "fb": "Fenerbahçe",
    "fenerbahçe": "Fenerbahçe",
    "fenerbahce": "Fenerbahçe",
    "kanarya": "Fenerbahçe",
    "sarı lacivert": "Fenerbahçe",
    "sari lacivert": "Fenerbahçe",
    
    # Galatasaray
    "gs": "Galatasaray",
    "galata": "Galatasaray",
    "galatasaray": "Galatasaray",
    "cimbom": "Galatasaray",
    "cinbom": "Galatasaray",
    "aslan": "Galatasaray",
    "sarı kırmızı": "Galatasaray",
    "sari kirmizi": "Galatasaray",
    
    # Beşiktaş
    "bjk": "Beşiktaş",
    "beşiktaş": "Beşiktaş",
    "besiktas": "Beşiktaş",
    "kartal": "Beşiktaş",
    "karakartal": "Beşiktaş",
    "kara kartal": "Beşiktaş",
    "siyah beyaz": "Beşiktaş",
    
    # Trabzonspor
    "ts": "Trabzonspor",
    "trabzon": "Trabzonspor",
    "trabzonspor": "Trabzonspor",
    "fırtına": "Trabzonspor",
    "firtina": "Trabzonspor",
    "kaplan": "Trabzonspor",
    "bordo mavi": "Trabzonspor",
    "hamsi": "Trabzonspor",
}


# --- MUSIC CONTROL ---

def play_team_music(team_name: str):
    with state_lock:
        voting_state["current_music_team"] = team_name
    print(f"[*] Music state updated to: {team_name}")


def stop_music():
    with state_lock:
        voting_state["current_music_team"] = None
    print("[*] Music state cleared (stopped).")


atexit.register(stop_music)


def update_leader_music():
    global voting_state

    with state_lock:
        current_music = voting_state.get("current_music_team")
        
        if voting_state.get("is_frozen") or voting_state.get("is_celebrating"):
            return
        
        if voting_state.get("is_whistling"):
            if current_music is not None:
                voting_state["current_music_team"] = None
                print("[*] Whistle active, stopping music.")
            return
        
        scores = voting_state.get("scores", {})
        target_music = "bosken"

        if any(scores.values()):
            max_score = max(scores.values())
            leaders = [team for team, val in scores.items() if val == max_score]
            
            if len(leaders) == 1:
                target_music = leaders[0]
            else:
                target_music = "bosken"
        
        if current_music != target_music:
            voting_state["current_music_team"] = target_music
            if target_music == "bosken":
                print("[*] Playing bosken.mp3 (Tie or No votes)")
            else:
                print(f"[*] Playing leader music: {target_music}")


def auto_restart_voting():
    global voting_state

    with state_lock:
        winner = voting_state["winner"]
        
        if voting_state["mode"] == "tournament":
            stage = voting_state["tournament"]["stage"]
            if winner:
                voting_state["tournament"]["matches"][stage]["winner"] = winner
                if stage == "SF1":
                    voting_state["tournament"]["stage"] = "SF2"
                    voting_state["tournament"]["matches"]["FINAL"]["teams"][0] = winner
                elif stage == "SF2":
                    voting_state["tournament"]["stage"] = "FINAL"
                    voting_state["tournament"]["matches"]["FINAL"]["teams"][1] = winner
                    teams = voting_state["tournament"]["matches"]["FINAL"]["teams"]
                    voting_state["tournament"]["matches"]["FINAL"]["scores"] = {t: 0 for t in teams}
                elif stage == "FINAL":
                    voting_state["tournament"]["stage"] = "COMPLETED"
                    voting_state["tournament"]["champion"] = winner
                    voting_state["last_tournament_winner"] = winner
                    if winner in voting_state["tournament_win_counts"]:
                        voting_state["tournament_win_counts"][winner] += 1
            else:
                print(f"[*] No winner in {stage}, retrying stage...")
        else:
            if winner:
                voting_state["win_counts"][winner] += 1
                voting_state["last_winner"] = winner

    print(f"[*] auto_restart_voting: Stopping music. Winner was: {winner}")
    stop_music()

    with state_lock:
        if voting_state["mode"] == "tournament" and voting_state["tournament"]["stage"] == "COMPLETED":
            voting_state["tournament"] = initialize_tournament()
            print("[*] Tournament reset completely after win.")

        voting_state["scores"] = {t: 0 for t in voting_state["scores"]}
        voting_state["start_time"] = time.time()
        voting_state["is_frozen"] = False
        voting_state["winner"] = None
        
        if voting_state["mode"] == "tournament":
            stage = voting_state["tournament"]["stage"]
            duration = FINAL_DURATION if stage == "FINAL" else SEMIFINAL_DURATION
            voting_state["round_duration"] = duration
        else:
            voting_state["round_duration"] = STANDARD_DURATION
            
        voting_state["time_left"] = voting_state["round_duration"]
        voting_state["user_votes"] = {}
        voting_state["user_donations"] = {}
        voting_state["user_message_counts"] = {}
        voting_state["round_mvp"] = None
        voting_state["current_music_team"] = None
        voting_state["multiplier"] = 1
        
        voting_state["lucky_2x_active"] = random.random() < 0.3
        print(f"[*] Yeni tur bonus durumu: Şanslı 2x -> {'AKTİF' if voting_state['lucky_2x_active'] else 'Pasif'}")
        
        if voting_state["mode"] == "tournament":
            stage = voting_state["tournament"]["stage"]
            if stage == "COMPLETED":
                voting_state["commentary_message"] = f"Turnuva bitti! Şampiyon {voting_state['tournament']['champion']}!"
            else:
                teams = voting_state["tournament"]["matches"][stage]["teams"]
                voting_state["commentary_message"] = f"Yeni maç başladı: {teams[0]} vs {teams[1]}!"
        else:
            voting_state["commentary_message"] = "Yeni tur başladı! Başarılar!"
            
        voting_state["last_leader"] = None
        voting_state["is_celebrating"] = False
        voting_state["celebration_start_time"] = 0
        
        if voting_state["mode"] != "tournament" or voting_state["tournament"]["stage"] != "COMPLETED":
            voting_state["is_whistling"] = True
            voting_state["whistle_start_time"] = time.time()

    print("[*] Round restarted immediately. New round started.")


def game_loop():
    global voting_state
    print(f"[*] Game loop başlatılıyor...")

    loop_counter = 0

    while True:
        loop_counter += 1

        restart_now = False
        with state_lock:
            elapsed = time.time() - voting_state["start_time"]
            
            if voting_state.get("is_whistling"):
                if time.time() - voting_state["whistle_start_time"] >= 3:
                    voting_state["is_whistling"] = False
                    voting_state["start_time"] = time.time()
                    voting_state["time_left"] = voting_state["round_duration"]
                else:
                    voting_state["time_left"] = voting_state["round_duration"]
            else:
                voting_state["time_left"] = max(0, int(voting_state["round_duration"] - elapsed))
            
            if loop_counter % 10 == 0:
                print(f"[LOOP] time_left={voting_state['time_left']}, is_frozen={voting_state['is_frozen']}")

            time_left = voting_state["time_left"]
            
            if 0 < time_left <= 15 and not voting_state["is_frozen"]:
                voting_state["multiplier"] = 3
                if voting_state.get("commentary_message") != "🔥 SON ŞANS! OYLAR x3!":
                    voting_state["commentary_message"] = "🔥 SON ŞANS! OYLAR x3!"
            elif 15 < time_left <= 35 and not voting_state["is_frozen"]:
                voting_state["multiplier"] = 2
                if voting_state.get("commentary_message") != "⚡ HIZLI HÜCUM! OYLAR x2!":
                    voting_state["commentary_message"] = "⚡ HIZLI HÜCUM! OYLAR x2!"
            elif voting_state.get("lucky_2x_active", False) and elapsed <= 15 and not voting_state["is_frozen"]:
                voting_state["multiplier"] = 2
                if voting_state.get("commentary_message") != "🎁 ŞANSLI TUR! OYLAR x2!":
                    voting_state["commentary_message"] = "🎁 ŞANSLI TUR! OYLAR x2!"
            else:
                if not voting_state["is_frozen"]:
                    voting_state["multiplier"] = 1
                    current_msg = voting_state.get("commentary_message")
                    if current_msg in ["🎁 ŞANSLI TUR! OYLAR x2!", "⚡ HIZLI HÜCUM! OYLAR x2!", "🔥 SON ŞANS! OYLAR x3!"]:
                        voting_state["commentary_message"] = "Heyecan dorukta! Kıyasıya mücadele sürüyor!"

            if voting_state["time_left"] <= 0 and not voting_state["is_frozen"] and not voting_state["is_celebrating"]:
                voting_state["is_frozen"] = True
                voting_state["is_celebrating"] = True
                voting_state["celebration_start_time"] = time.time()
                voting_state["multiplier"] = 1

                scores = voting_state["scores"]
                if any(scores.values()):
                    max_score = max(scores.values())
                    winners = [t for t, v in scores.items() if v == max_score]
                    voting_state["winner"] = winners[0] if winners else None
                else:
                    voting_state["winner"] = None

                if voting_state["user_votes"]:
                    mvp_name, mvp_count = max(voting_state["user_votes"].items(), key=lambda x: x[1])
                    voting_state["round_mvp"] = {"name": mvp_name, "count": mvp_count}

                if voting_state['winner']:
                    voting_state["commentary_message"] = f"Tur bitti! {voting_state['winner']} kazandı!"
                else:
                    voting_state["commentary_message"] = "Tur bitti! Kazanan çıkmadı."

            if voting_state["is_celebrating"]:
                if time.time() - voting_state["celebration_start_time"] >= 5:
                    restart_now = True

            scores = voting_state["scores"]
            if any(scores.values()):
                max_score = max(scores.values())
                leaders = [team for team, val in scores.items() if val == max_score]
                if len(leaders) == 1:
                    new_leader = leaders[0]
                    if new_leader != voting_state.get("last_leader"):
                        voting_state["last_leader"] = new_leader
                        voting_state["commentary_message"] = f"{new_leader} öne geçti! Tribünler ayakta!"
                elif len(leaders) > 1 and voting_state.get("last_leader") is not None:
                    voting_state["last_leader"] = None
                    voting_state["commentary_message"] = "Kıran kırana bir mücadele! Skorlar eşitlendi!"

        if restart_now:
            auto_restart_voting()

        update_leader_music()
        time.sleep(0.1)


# --- YOUTUBE LIVE CHAT (pytchat - API key gerekmez) ---

def process_message(author: str, text: str):
    """Gelen mesajı işleyip oy hesaplar (TikTok ile aynı mantık)."""
    msg = text.replace('İ', 'i').replace('I', 'ı').lower().strip()

    with state_lock:
        if voting_state["is_frozen"]:
            return

        voting_state["user_message_counts"][author] = \
            voting_state.get("user_message_counts", {}).get(author, 0) + 1

        for kw, team in KEYWORDS.items():
            if kw in msg:
                if team not in voting_state["scores"]:
                    continue

                voting_state.setdefault("user_team_preference", {})[author] = team

                print(f"[YT] YORUM OYU: {author} - \"{text}\" -> {team}")

                base_vote = 1
                final_points = base_vote * voting_state.get("multiplier", 1)

                if voting_state["mode"] == "tournament":
                    stage = voting_state["tournament"]["stage"]
                    active_teams = voting_state["tournament"]["matches"][stage]["teams"]
                    if team not in active_teams:
                        continue
                    voting_state["tournament"]["matches"][stage]["scores"][team] += final_points

                voting_state["scores"][team] += final_points
                voting_state["user_votes"][author] = \
                    voting_state.get("user_votes", {}).get(author, 0) + final_points
                break


def start_youtube_client():
    """
    pytchat ile YouTube Live Chat'i okur.
    Sadece Video ID gerekli, API key gerekmez.
    """
    video_id = YOUTUBE_VIDEO_ID

    if not video_id:
        print("[YT] YOUTUBE_VIDEO_ID ayarlanmamış! Lütfen .bat dosyasından Video ID girin.")
        return

    print(f"[YT] pytchat başlatılıyor... Video ID: {video_id}")

    while True:
        try:
            chat = pytchat.create(video_id=video_id, interruptable=False)
            print("[YT] Chat bağlantısı kuruldu, mesajlar bekleniyor...")

            while chat.is_alive():
                for c in chat.get().sync_items():
                    author = c.author.name
                    text = c.message
                    amount_str = getattr(c, 'amountValue', None)  # Super Chat tutarı

                    # Önce mesajı işleyelim (Eğer mesajda takım yazdıysa, takımı sisteme kaydolur)
                    if text:
                        process_message(author, text)

                    if amount_str:
                        # Super Chat
                        try:
                            amount = float(str(amount_str).replace(',', '.').replace(' ', ''))
                        except:
                            amount = 0.0

                        print(f"[YT] SUPER CHAT: {author} -> {amount:.2f} ({text})")

                        with state_lock:
                            if not voting_state["is_frozen"]:
                                team = voting_state.get("user_team_preference", {}).get(author)
                                if team:
                                    gift_points = max(1, int(amount * 20))

                                    if voting_state["mode"] == "tournament":
                                        stage = voting_state["tournament"]["stage"]
                                        active_teams = voting_state["tournament"]["matches"][stage]["teams"]
                                        if team in active_teams:
                                            voting_state["tournament"]["matches"][stage]["scores"][team] += gift_points
                                            voting_state["scores"][team] += gift_points
                                    else:
                                        voting_state["scores"][team] += gift_points

                                    voting_state.setdefault("user_votes", {})[author] = \
                                        voting_state.get("user_votes", {}).get(author, 0) + gift_points
                                    voting_state.setdefault("user_donations", {})[author] = \
                                        voting_state.get("user_donations", {}).get(author, 0) + amount

                                    voting_state["latest_event"] = {
                                        "type": "superchat",
                                        "author": author,
                                        "team": team,
                                        "points": gift_points,
                                        "chest_name": "Super Chat",
                                        "time": time.time()
                                    }

                time.sleep(0.5)

            print("[YT] Chat bağlantısı kapandı. 10 saniye sonra yeniden bağlanılıyor...")
            time.sleep(10)

        except Exception as e:
            print(f"[YT] Hata: {e}")
            print("[YT] 10 saniye sonra yeniden denenecek...")
            time.sleep(10)


# --- ROUTES ---

@app.route("/")
def index():
    return send_from_directory("static", "index.html")


@app.route("/state")
def get_state():
    with state_lock:
        current_state = voting_state.copy()
        user_votes_items = list(voting_state["user_votes"].items())
        user_donations_items = list(voting_state.get("user_donations", {}).items())
        user_message_counts = voting_state.get("user_message_counts", {}).copy()

    sorted_users = sorted(user_votes_items, key=lambda x: x[1], reverse=True)
    top_voters = sorted_users[:3]

    sorted_donors = sorted(user_donations_items, key=lambda x: x[1], reverse=True)
    top_donors = sorted_donors[:3]

    current_state["top_voters"] = [
        {"name": name, "count": count} for name, count in top_voters
    ]
    current_state["top_donors"] = [
        {"name": name, "amount": amount} for name, amount in top_donors
    ]

    most_active = None
    if user_message_counts:
        top_user = max(user_message_counts.items(), key=lambda x: x[1])
        most_active = {"name": top_user[0], "count": top_user[1]}
    current_state["most_active_commenter"] = most_active

    current_state["current_multiplier"] = voting_state.get("multiplier", 1)

    if "members" in current_state and isinstance(current_state["members"], set):
        current_state["members"] = list(current_state["members"])
    
    if "liked_users" in current_state and isinstance(current_state["liked_users"], set):
        current_state["liked_users"] = list(current_state["liked_users"])

    return jsonify(current_state)


@app.route("/reset")
def reset():
    global voting_state

    stop_music()

    with state_lock:
        voting_state = {
            "scores": {
                "Fenerbahçe": 0,
                "Galatasaray": 0,
                "Beşiktaş": 0,
                "Trabzonspor": 0
            },
            "win_counts": {
                "Fenerbahçe": 0,
                "Galatasaray": 0,
                "Beşiktaş": 0,
                "Trabzonspor": 0
            },
            "tournament_win_counts": {
                "Fenerbahçe": 0,
                "Galatasaray": 0,
                "Trabzonspor": 0,
                "Beşiktaş": 0
            },
            "start_time": time.time(),
            "is_frozen": False,
            "winner": None,
            "last_winner": None,
            "current_music_team": None,
            "multiplier": 1,
            "time_left": DEFAULT_DURATION,
            "user_votes": {},
            "user_donations": {},
            "latest_event": None,
            "round_mvp": None,
            "round_duration": DEFAULT_DURATION,
            "members": set(),
            "liked_users": set(),
            "user_message_counts": {},
            "user_team_preference": {},
            "commentary_message": "Maç başladı! Tribünlerin sesi yükseliyor!",
            "last_leader": None,
            "is_celebrating": False,
            "celebration_start_time": 0,
            "mode": APP_MODE,
            "last_tournament_winner": None,
            "tournament": initialize_tournament(),
            "is_whistling": False,
            "whistle_start_time": 0,
            "lucky_2x_active": random.random() < 0.3,
            "user_likes_buffer": {}
        }

    print("[*] Voting reset edildi.")
    return jsonify({"status": "reset successful"})


# --- START ---
if __name__ == "__main__":
    game_thread = threading.Thread(target=game_loop, daemon=True)
    game_thread.start()

    yt_thread = threading.Thread(target=start_youtube_client, daemon=True)
    yt_thread.start()

    print("[*] Flask development server başlatılıyor (YouTube modu)...")
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)
