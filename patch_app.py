import os
import re

with open("app.py", "r", encoding="utf-8") as f:
    content = f.read()

# Replace Imports and Env
content = re.sub(
    r'import time.*?# --- STATE ---',
    '''import time
import os
import random
import threading
import asyncio
from flask import Flask, jsonify, send_from_directory
import atexit
import requests
from TikTokLive import TikTokLiveClient
from TikTokLive.events import ConnectEvent, CommentEvent, GiftEvent, LikeEvent, SubscribeEvent

app = Flask(__name__, static_folder='static')
app.config["JSON_AS_ASCII"] = False

# --- CONFIGURATION ---
TIKTOK_USERNAME = os.environ.get("TIKTOK_USERNAME", "@kullaniciadi")   # Canlı yayın kullanıcı adı
STANDARD_DURATION = 180     # Standard mode duration (3 minutes)
SEMIFINAL_DURATION = 120    # Semifinals duration (2 minutes)
FINAL_DURATION = 180        # Final duration (3 minutes)
DEFAULT_DURATION = STANDARD_DURATION
APP_MODE = os.environ.get("APP_MODE", "standard") # standard or tournament

CELEBRATION_DURATION = 180  # şimdilik kullanılmıyor

# --- STATE ---''',
    content,
    flags=re.DOTALL
)

# Add user_team_preference to voting_state
content = content.replace(
    '"user_message_counts": {}, # {username: count}',
    '"user_message_counts": {}, # {username: count}\n    "user_team_preference": {}, # {username: team}'
)
content = content.replace(
    '"user_message_counts": {},',
    '"user_message_counts": {},\n            "user_team_preference": {},'
)

# Replace chat_listener with game_loop and start_tiktok_client
new_logic = '''
def game_loop():
    global voting_state
    print(f"[*] Game loop başlatılıyor...")

    loop_counter = 0

    while True:
        loop_counter += 1

        # --- TIMER / SÜRE HESABI ---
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

def start_tiktok_client():
    client = TikTokLiveClient(unique_id=TIKTOK_USERNAME)

    @client.on(ConnectEvent)
    async def on_connect(event: ConnectEvent):
        print(f"[*] TikTok Live Connected to Room ID: {client.room_id}")

    @client.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        msg = event.comment.lower().strip()
        author = event.user.nickname

        with state_lock:
            if voting_state["is_frozen"]:
                return

            voting_state["user_message_counts"][author] = voting_state.get("user_message_counts", {}).get(author, 0) + 1

            for kw, team in KEYWORDS.items():
                if kw in msg:
                    if team not in voting_state["scores"]:
                        continue
                    
                    voting_state.setdefault("user_team_preference", {})[author] = team

                    base_vote = 1
                    if author in voting_state["members"]:
                        base_vote = 5
                    
                    final_points = base_vote * voting_state.get("multiplier", 1)
                    
                    if voting_state["mode"] == "tournament":
                        stage = voting_state["tournament"]["stage"]
                        active_teams = voting_state["tournament"]["matches"][stage]["teams"]
                        if team not in active_teams:
                            continue
                        voting_state["tournament"]["matches"][stage]["scores"][team] += final_points
                    
                    voting_state["scores"][team] += final_points
                    voting_state["user_votes"][author] = voting_state.get("user_votes", {}).get(author, 0) + final_points
                    break

    @client.on(LikeEvent)
    async def on_like(event: LikeEvent):
        author = event.user.nickname
        likes = event.likeCount
        with state_lock:
            if voting_state["is_frozen"]:
                return
            team = voting_state.get("user_team_preference", {}).get(author)
            if team:
                points = likes # 1 Like = 1 Puan
                
                if voting_state["mode"] == "tournament":
                    stage = voting_state["tournament"]["stage"]
                    active_teams = voting_state["tournament"]["matches"][stage]["teams"]
                    if team in active_teams:
                        voting_state["tournament"]["matches"][stage]["scores"][team] += points
                        voting_state["scores"][team] += points
                else:
                    voting_state["scores"][team] += points
                
                voting_state.setdefault("user_votes", {})[author] = voting_state.get("user_votes", {}).get(author, 0) + points

    @client.on(SubscribeEvent)
    async def on_subscribe(event: SubscribeEvent):
        author = event.user.nickname
        with state_lock:
            voting_state["members"].add(author)
            voting_state["latest_event"] = {"type": "member", "name": author, "time": time.time()}
            team = voting_state.get("user_team_preference", {}).get(author)
            if team:
                bonus = 100
                if voting_state["mode"] == "tournament":
                    stage = voting_state["tournament"]["stage"]
                    active_teams = voting_state["tournament"]["matches"][stage]["teams"]
                    if team in active_teams:
                        voting_state["tournament"]["matches"][stage]["scores"][team] += bonus
                        voting_state["scores"][team] += bonus
                else:
                    voting_state["scores"][team] += bonus
                print(f"[*] New Subscriber Bonus (+100) for {team} from {author}")

    @client.on(GiftEvent)
    async def on_gift(event: GiftEvent):
        author = event.user.nickname
        
        # TikTokLive v6 updates: gift info usually has diamond_count
        try:
            amount = event.gift.info.diamond_count * event.gift.count
        except:
            amount = 10 * event.gift.count # Fallback if diamond_count not found
            
        if amount <= 0:
            return

        with state_lock:
            if voting_state["is_frozen"]:
                return

            team = voting_state.get("user_team_preference", {}).get(author)
            if not team:
                return # Takimi yoksa puani ekleyemeyiz

            gift_points = amount # 1 Coin = 1 Puan
            try:
                chest_name = event.gift.info.name
            except:
                chest_name = "Hediye"

            if voting_state["mode"] == "tournament":
                stage = voting_state["tournament"]["stage"]
                active_teams = voting_state["tournament"]["matches"][stage]["teams"]
                if team in active_teams:
                    voting_state["tournament"]["matches"][stage]["scores"][team] += gift_points
                    voting_state["scores"][team] += gift_points
            else:
                voting_state["scores"][team] += gift_points

            voting_state.setdefault("user_votes", {})[author] = voting_state.get("user_votes", {}).get(author, 0) + gift_points
            voting_state.setdefault("user_donations", {})[author] = voting_state.get("user_donations", {}).get(author, 0) + amount
            
            voting_state["latest_event"] = {
                "type": "superchat",
                "author": author,
                "team": team,
                "points": gift_points,
                "chest_name": chest_name,
                "time": time.time()
            }
            print(f"[*] {author} gönderdi: {chest_name} (+{gift_points} Puan {team})")

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    client.run()
'''

content = re.sub(r'def chat_listener\(\):.*?# --- ROUTES ---', new_logic + '\\n\\n# --- ROUTES ---', content, flags=re.DOTALL)

# Update the thread execution
main_block = '''if __name__ == "__main__":
    game_thread = threading.Thread(target=game_loop, daemon=True)
    game_thread.start()

    tiktok_thread = threading.Thread(target=start_tiktok_client, daemon=True)
    tiktok_thread.start()

    print("[*] Flask development server başlatılıyor...")
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)'''

content = re.sub(r'if __name__ == "__main__":.*', main_block, content, flags=re.DOTALL)

with open("app.py", "w", encoding="utf-8") as f:
    f.write(content)
