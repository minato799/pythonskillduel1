import json
import math
import os
import queue
import random
import socket
import struct
import threading
import time
import wave

from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import Color, Line, PopMatrix, PushMatrix, Rotate, RoundedRectangle, Scale
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

# ==================== 跨平台字体与存储路径配置 ====================
APP_DIR = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()
FONT_CANDIDATES = [
    os.path.join(APP_DIR, "font.ttf"),
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
]
for _fp in FONT_CANDIDATES:
    if os.path.exists(_fp):
        LabelBase.register(name="Roboto", fn_regular=_fp, fn_bold=_fp)
        break


def get_storage_dir():
    app = App.get_running_app()
    if app and getattr(app, "user_data_dir", None):
        os.makedirs(app.user_data_dir, exist_ok=True)
        return app.user_data_dir
    return APP_DIR


# ==================== 全局常量与规则配置 ====================
DEFAULT_PORT = 5555
DEFAULT_CHAT_PORT = DEFAULT_PORT + 1
MAX_ROUNDS = 12
MAX_HP = 25
MAX_MP = 12
START_HP = 20
START_MP = 1
START_SKILLS = 4
MAX_SKILLS = 9
MAX_ROOM_CLIENTS = 10
MAX_EQUIPPED_EMOTES = 10

BOT_PERSONAS = [
    ("里奥", "Leo"), ("伊凡", "Ethan"), ("查理", "Chloe"), ("诺亚", "Noah"),
    ("卢卡", "Lucas"), ("玛雅", "Maya"), ("里昂", "Liam"), ("佐娅", "Zoe"),
    ("伊文", "Evan"), ("米娅", "Mia"), ("欧文", "Owen"), ("诺娅", "Nora"),
]

C_BG_MAIN = (0.067, 0.071, 0.082, 1)
C_BG_PANEL = (0.094, 0.102, 0.122, 1)
C_BG_ELEV = (0.129, 0.141, 0.169, 1)
C_BG_CARD = (0.141, 0.153, 0.184, 1)
C_BG_CARD_ACT = (0.180, 0.196, 0.235, 1)
C_BG_CARD_SEL = (0.175, 0.145, 0.095, 1)
C_BORDER_SUB = (0.176, 0.192, 0.224, 1)
C_BORDER_STR = (0.294, 0.333, 0.388, 1)
C_TEXT = (0.953, 0.957, 0.965, 1)
C_SUB = (0.612, 0.639, 0.686, 1)
C_DIM = (0.420, 0.447, 0.502, 1)
C_HP = (0.204, 0.827, 0.600, 1)
C_MP = (0.376, 0.647, 0.980, 1)
C_WARN = (0.984, 0.749, 0.141, 1)
C_DANGER = (0.973, 0.443, 0.443, 1)
C_INTEL = (0.655, 0.545, 0.980, 1)


def hex_rgba(h, a=1.0):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0, a)


SKILL_DB = {
    "⚔️ 攻击": {"name": ("[攻击]", "[Attack]"), "tag": ("常规", "Normal"), "desc": ("造成等同当前\nMP 的伤害", "Deal damage\nequal to MP"), "color": "#93C5FD"},
    "💥 重击": {"name": ("[重击]", "[Heavy]"), "tag": ("-2 MP", "-2 MP"), "desc": ("造成 MP + 3\n点爆发伤害", "Deal MP + 3\nburst damage"), "color": "#FCA5A5"},
    "⚡ 冲击": {"name": ("[冲击]", "[Shock]"), "tag": ("常规", "Normal"), "desc": ("固定造成\n5 点伤害", "Deal a fixed\n5 damage"), "color": "#FCD34D"},
    "📜 计划": {"name": ("[计划]", "[Plan]"), "tag": ("蓄能", "Charge"), "desc": ("MP +3\n(上限 12)", "Gain +3 MP\n(Max 12)"), "color": "#C4B5FD"},
    "💚 治疗": {"name": ("[治疗]", "[Heal]"), "tag": ("回复", "Heal"), "desc": ("回复 MP÷2+2\n点生命值", "Restore\nMP÷2 + 2 HP"), "color": "#6EE7B7"},
    "💣 爆破": {"name": ("[爆破]", "[Blast]"), "tag": ("换血/重铸", "Drain/Reforge"), "desc": ("换血(留敌5HP)\n敌≤5或己≥20重铸", "Drain (min 5 HP)\nReforge if ≤5/≥20"), "color": "#FDBA74"},
    "🌀 掠夺": {"name": ("[掠夺]", "[Steal]"), "tag": ("干扰", "Disrupt"), "desc": ("偷取对手\n1 点 MP", "Steal 1 MP\nfrom opponent"), "color": "#67E8F9"},
    "🎁 补给": {"name": ("[补给]", "[Supply]"), "tag": ("免费", "Free"), "desc": ("抽 2 张其他技能\n(不耗出招次数)", "Draw 2 other\nskills (Free)"), "color": "#F9A8D4"},
    "👁️ 侦察": {"name": ("[侦察]", "[Scout]"), "tag": ("免费", "Free"), "desc": ("2伤+窥2牌\n全明牌时抽1牌", "2 dmg + peek 2\nDraw 1 if revealed"), "color": "#A5B4FC"},
}
SKILL_NAMES = list(SKILL_DB.keys())

EMOTE_CATS = [
    ("1", ("开始", "Greet"), [("哈喽", "Hello there"), ("向你问好，我的朋友", "Greetings, my friend"), ("祝好运，玩开心", "Good luck, have fun")]),
    ("2", ("结束", "End"), [("感谢带来这场比赛", "Thanks for the game"), ("打得不错，我的朋友", "Well played, my friend"), ("GG！", "GG!")]),
    ("3", ("优秀", "Praise"), [("谢谢", "Thank you"), ("漂亮的卡组", "Nice deck"), ("感谢", "Appreciated")]),
    ("4", ("差劲", "Oops"), [("哎哟", "Oops"), ("那是个错误", "That was a mistake"), ("抱歉", "Sorry")]),
    ("5", ("欢呼", "Cheer"), [("漂亮！", "Brilliant!"), ("打得不错", "Well played"), ("那还挺酷", "That's pretty cool")]),
    ("6", ("嘲讽", "Taunt"), [("你在打什么注意？", "What are you planning?"), ("哇哈哈哈！", "Bwahahaha!"), ("你在开玩笑吗？", "Are you kidding me?")]),
    ("7", ("批评", "Hurry"), [("zzz", "zzz"), ("该你了", "Your turn"), ("轮到我了吗？", "Is it my turn yet?")]),
    ("8", ("宣告", "Declare"), [("好痛！", "Ouch!"), ("我们绝不投降！", "We will never surrender!"), ("该死！", "Curse it!")]),
    ("9", ("专属", "Special"), [
        ("看啊，看啊，这是谁来了？", "Look who has arrived!"), ("来日再会", "Until we meet again"),
        ("生有涯，艺无涯", "Life is short, art is long"), ("英勇献身的好日子", "A good day to die bravely"),
        ("你好，同志", "Greetings, comrade"), ("义重如山岳，死轻如鸿毛", "Duty is heavier than a mountain"),
        ("一场光荣的战斗", "A glorious battle"), ("沙漠之狐向您致敬", "The Desert Fox salutes you"),
        ("赴死之时", "The hour of fate"), ("人有失手，马有失蹄！", "Even masters stumble!"),
        ("统治吧！不列颠尼亚！", "Rule, Britannia!"), ("幸运之神，眷顾勇者！", "Fortune favors the bold!"),
    ]),
]
EMOTE_ZH_TO_EN = {zh: en for _, _, pairs in EMOTE_CATS for zh, en in pairs}
EMOTE_EN_TO_ZH = {en: zh for _, _, pairs in EMOTE_CATS for zh, en in pairs}
ALL_EMOTES_ZH = list(EMOTE_ZH_TO_EN.keys())

I18N = {
    "menu_title": ("随 机 技 能 对 决", "RANDOM SKILL DUEL"),
    "sound_on": ("音效: 开", "SFX: On"),
    "sound_off": ("音效: 关", "SFX: Off"),
    "nickname_label": ("玩家昵称", "Nickname"),
    "ai_diff_label": ("训练强度", "Bot Level"),
    "diff_easy": ("轻松", "Easy"),
    "diff_normal": ("标准", "Normal"),
    "diff_hard": ("高手", "Hard"),
    "mode_header": ("对局模式", "Modes"),
    "mode_ai": ("训练模式", "Training Mode"),
    "mode_2p": ("本地双人", "Local 2P"),
    "mode_host": ("创建联机房间", "Host Room"),
    "mode_join": ("加入联机房间", "Join Room"),
    "mode_chat": ("独立聊天室", "Chat Room"),
    "skill_table_hdr": ("技能简表 (共9张)", "Skill Sheet (9 Cards)"),
    "emote_cfg_btn": ("战术表情 ({cur}/{max})", "Emotes ({cur}/{max})"),
    "back_menu": ("返回菜单", "Menu"),
    "surrender": ("投降", "Surrender"),
    "history_btn": ("战报", "Log"),
    "emote_btn": ("表情 ({cur})", "Emotes ({cur})"),
    "opp_mp": ("敌方 MP", "Foe MP"),
    "hp_duel": ("HP 对决", "HP DUEL"),
    "ready": ("准备就绪", "Ready"),
    "hand_hint_act": ("自由拖动至释放区或双击出牌", "Drag freely to Cast Zone or double-tap"),
    "hand_hint_spec": ("观战模式", "Spectator"),
    "hand_hint_wait": ("等待对手行动", "Opponent's turn"),
    "hand_hint_mull": ("点击选中要替换的起手牌（可不选）", "Tap cards to swap (optional)"),
    "mull_confirm": ("确认换牌 ({cnt} 张)", "Confirm ({cnt})"),
    "mull_wait_opp": ("已锁定起手，等待对手换牌...", "Locked in, waiting for opponent..."),
    "mull_banner": ("开局调度 · 选择要替换的起手牌", "Mulligan · Select cards to replace"),
    "mull_phase": ("开局换牌", "Mulligan"),
    "mull_badge": ("替换", "Swap"),
    "end_turn": ("结束回合 (+1 MP)", "End Turn (+1 MP)"),
    "mp_title": ("指挥点", "Mana"),
    "room_chat": ("房间聊天", "Room Chat"),
    "send": ("发送", "Send"),
    "no_cards": ("当前无可用手牌", "No cards in hand"),
    "exposed": ("已暴露", "Revealed"),
    "cast_badge": ("已释放", "Cast"),
    "round_fmt": ("第 {r}/{max_r} 回合{warn}{spec}", "R{r}/{max_r}{warn}{spec}"),
    "round_ot_fmt": ("加时+{ot}轮 (R{r}) · 扣 {dmg} HP{spec}", "OT +{ot} (R{r}) · -{dmg} HP{spec}"),
    "final_round": (" · 常规终局", " · Reg Final"),
    "near_end": (" · 临近加时", " · Near OT"),
    "spec_cnt": (" · 观战{cnt}", " · Spec {cnt}"),
    "turn_fmt": ("行动：{name}", "Turn: {name}"),
    "wait_start": ("等待开始", "Lobby"),
    "game_over": ("对局结束", "Ended"),
    "actions_fmt": ("出招：{left}/{max}", "Plays: {left}/{max}"),
    "lobby_prep": ("联机准备", "Lobby"),
    "switch_view": ("切换视角", "Switch View"),
    "pass_btn": ("请将设备交给【{name}】\n\n点击查看手牌", "Pass device to [{name}]\n\nTap to view hand"),
    "intel_spec": ("观战全览：共 {cnt} 张手牌", "Spectator: {cnt} cards"),
    "intel_normal": ("敌方情报：已破译 {rev} 张 · 暗牌 {hid} 张", "Foe Intel: {rev} revealed · {hid} hidden"),
    "opp_no_cards": ("敌方当前无手牌", "Opponent has no cards"),
    "play_again": ("再来一局", "Play Again"),
    "stats_fmt": ("训练: {aw}胜 {al}负 {ad}平  |  联机: {ow}胜 {ol}负 {od}平  |  IP: {ip}", "Bot: {aw}W {al}L {ad}D  |  Net: {ow}W {ol}L {od}D  |  IP: {ip}"),
    "surrender_q": ("确定要认输并结束本局吗？", "Surrender this match?"),
    "player_def": ("玩家", "Player"),
    "host_def": ("房主", "Host"),
    "guest_def": ("访客", "Guest"),
    "p1_def": ("玩家 1", "Player 1"),
    "p2_def": ("玩家 2", "Player 2"),
    "cast_slot_idle": ("拖入此处释放技能", "Drop card here to cast"),
    "cast_slot_hover": ("松手立即释放！", "Release to cast!"),
    "history_title": ("完整战报", "Battle Log"),
    "history_empty": ("暂无记录", "No records yet"),
    "dlg_host": ("创建房间", "Host Room"),
    "dlg_join": ("加入房间", "Join Room"),
    "dlg_chat": ("加入聊天室", "Join Chat"),
    "dlg_port": ("端口号：", "Port:"),
    "dlg_ip": ("房主 IP：", "Host IP:"),
    "dlg_err": ("连接失败", "Connection Error"),
    "dlg_disc": ("已断开连接", "Disconnected"),
    "dlg_closed": ("房主已关闭房间。", "Host closed the room."),
    "dlg_full": ("房间已满。", "Room is full."),
}


def tr(key, lang="zh", **kw):
    pair = I18N.get(key, (key, key))
    val = pair[1 if lang == "en" else 0]
    return val.format(**kw) if kw else val


def sk_name(sk_key, lang="zh"):
    meta = SKILL_DB.get(sk_key)
    return meta["name"][1 if lang == "en" else 0] if meta else sk_key


def emote_text(phrase_key, lang="zh"):
    return EMOTE_ZH_TO_EN.get(phrase_key, phrase_key) if lang == "en" else EMOTE_EN_TO_ZH.get(phrase_key, phrase_key)


# ==================== 柔和合成 WAV 音效 ====================
class SoundFX:
    _ready = False
    _sounds = {}

    @classmethod
    def init_sfx(cls):
        if cls._ready:
            return
        cls._ready = True
        try:
            d = os.path.join(get_storage_dir(), "duel_sfx")
            os.makedirs(d, exist_ok=True)
            specs = {
                "cast": [(320, 480, 0.08, 0.22)],
                "heavy": [(190, 95, 0.16, 0.32), (130, 75, 0.14, 0.28)],
                "heal": [(523, 523, 0.07, 0.20), (659, 659, 0.07, 0.20), (784, 784, 0.11, 0.22)],
                "buff": [(440, 660, 0.11, 0.20)],
                "turn": [(360, 360, 0.06, 0.16)],
                "win": [(523, 523, 0.09, 0.22), (659, 659, 0.09, 0.22), (784, 784, 0.09, 0.22), (1046, 1046, 0.18, 0.25)],
                "loss": [(392, 370, 0.12, 0.20), (330, 290, 0.22, 0.20)],
            }
            sr = 22050
            for name, notes in specs.items():
                path = os.path.join(d, f"{name}.wav")
                if not os.path.exists(path):
                    frames = bytearray()
                    for f0, f1, dur, amp in notes:
                        tot = int(sr * dur)
                        for i in range(tot):
                            t = i / sr
                            prog = i / max(1, tot)
                            env = math.sin(math.pi * min(1.0, prog * 6.0)) if prog < 0.16 else (1.0 - prog) ** 1.4
                            freq = f0 + (f1 - f0) * prog
                            val = math.sin(2 * math.pi * freq * t) * 0.75 + math.sin(4 * math.pi * freq * t) * 0.25
                            frames.extend(struct.pack("<h", int(max(-32767, min(32767, val * env * amp * 32767)))))
                    with wave.open(path, "wb") as wf:
                        wf.setnchannels(1)
                        wf.setsampwidth(2)
                        wf.setframerate(sr)
                        wf.writeframes(frames)
                snd = SoundLoader.load(path)
                if snd:
                    cls._sounds[name] = snd
        except Exception:
            pass

    @classmethod
    def play(cls, kind, enabled=True):
        if not enabled:
            return
        cls.init_sfx()
        snd = cls._sounds.get(kind)
        if snd:
            try:
                if snd.state == "play":
                    snd.stop()
                snd.play()
            except Exception:
                pass


# ==================== 本地档案持久化 ====================
def load_profile():
    path = os.path.join(get_storage_dir(), "duel_profile.json")
    data = {
        "nickname": "", "last_ip": "", "lang": "zh", "ai_diff": "normal", "sound": True,
        "equipped_emotes": ALL_EMOTES_ZH[:MAX_EQUIPPED_EMOTES],
        "stats": {"ai": {"win": 0, "loss": 0, "draw": 0}, "online": {"win": 0, "loss": 0, "draw": 0}},
    }
    try:
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                data.update({k: v for k, v in loaded.items() if k != "stats"})
                if isinstance(loaded.get("stats"), dict):
                    for m in ("ai", "online"):
                        if isinstance(loaded["stats"].get(m), dict):
                            data["stats"][m].update(loaded["stats"][m])
    except Exception:
        pass
    eq = [e for e in data.get("equipped_emotes", []) if e in EMOTE_ZH_TO_EN]
    data["equipped_emotes"] = eq[:MAX_EQUIPPED_EMOTES] if eq else ALL_EMOTES_ZH[:MAX_EQUIPPED_EMOTES]
    return data


def save_profile(data):
    path = os.path.join(get_storage_dir(), "duel_profile.json")
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


# ==================== 联机网络管理器 ====================
class NetManager:
    def __init__(self, on_msg, on_disconnect):
        self.on_msg = on_msg
        self.on_disconnect = on_disconnect
        self.sock = None
        self.server_sock = None
        self.clients = []
        self.lock = threading.Lock()
        self.running = False
        self.is_host = False

    def host(self, port):
        self.close()
        self.is_host = True
        self.running = True
        self.server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_sock.bind(("0.0.0.0", port))
        self.server_sock.listen(MAX_ROOM_CLIENTS)
        threading.Thread(target=self._accept_loop, daemon=True).start()

    def _accept_loop(self):
        cid_counter = 1
        while self.running and self.server_sock:
            try:
                conn, addr = self.server_sock.accept()
                with self.lock:
                    if len(self.clients) >= MAX_ROOM_CLIENTS:
                        try:
                            conn.sendall((json.dumps({"type": "full"}) + "\n").encode("utf-8"))
                            conn.close()
                        except Exception:
                            pass
                        continue
                    cid = f"c{cid_counter}"
                    cid_counter += 1
                    self.clients.append((cid, conn))
                self.on_msg({"type": "_connected", "cid": cid, "addr": addr[0]})
                threading.Thread(target=self._recv_loop, args=(conn, cid), daemon=True).start()
            except Exception:
                break

    def connect(self, ip, port):
        self.close()
        self.is_host = False
        self.running = True
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(5.0)
        s.connect((ip, port))
        s.settimeout(None)
        self.sock = s
        threading.Thread(target=self._recv_loop, args=(s, None), daemon=True).start()

    def _recv_loop(self, conn, cid):
        buf = ""
        try:
            while self.running:
                data = conn.recv(4096)
                if not data:
                    break
                buf += data.decode("utf-8", errors="ignore")
                while "\n" in buf:
                    line, buf = buf.split("\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        msg = json.loads(line)
                        if cid:
                            msg["_cid"] = cid
                        self.on_msg(msg)
                    except Exception:
                        pass
        except Exception:
            pass
        finally:
            if self.is_host and cid:
                with self.lock:
                    self.clients = [(c, s) for c, s in self.clients if c != cid]
                self.on_msg({"type": "_client_left", "cid": cid})
            elif not self.is_host and self.running:
                self.running = False
                self.on_disconnect()

    def send(self, obj, target_cid=None):
        raw = (json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")
        if self.is_host:
            with self.lock:
                targets = list(self.clients)
            for cid, conn in targets:
                if target_cid is not None and cid != target_cid:
                    continue
                try:
                    conn.sendall(raw)
                except Exception:
                    pass
        elif self.sock:
            try:
                self.sock.sendall(raw)
            except Exception:
                pass

    def close(self):
        self.running = False
        for s in (self.sock, self.server_sock):
            if s:
                try:
                    s.close()
                except Exception:
                    pass
        self.sock = None
        self.server_sock = None
        with self.lock:
            for _, c in self.clients:
                try:
                    c.close()
                except Exception:
                    pass
            self.clients.clear()


# ==================== 核心卡牌对决引擎 ====================
class DuelEngine:
    def __init__(self, lang="zh"):
        self.lang = lang
        self.p1 = {}
        self.p2 = {}
        self.turn = 1
        self.round = 1
        self.actions_left = 1
        self.used_skills_this_turn = set()
        self.game_over = False
        self.winner = 0
        self.mulligan_active = False
        self.mulligan_done = {1: False, 2: False}
        self.mulligan_selected = {1: set(), 2: set()}
        self.logs = []
        self.last_sfx = None

    def _msg(self, zh, en):
        return en if self.lang == "en" else zh

    def log(self, text):
        self.logs.append(text)
        if len(self.logs) > 160:
            self.logs = self.logs[-160:]

    def get_p(self, idx):
        return self.p1 if idx == 1 else self.p2

    def max_actions_for_round(self):
        return 2 if self.round >= 6 else 1

    def draw_random_skills(self, p, count, exclude=None):
        exclude = set(exclude or [])
        avail = [s for s in SKILL_NAMES if s not in p["skills"] and s not in exclude]
        random.shuffle(avail)
        drawn = avail[:max(0, min(count, MAX_SKILLS - len(p["skills"])))]
        p["skills"].extend(drawn)
        return drawn

    def start_new(self, name1, name2):
        self.p1 = {"name": name1, "hp": START_HP, "mp": START_MP, "skills": [], "known": set()}
        self.p2 = {"name": name2, "hp": START_HP, "mp": START_MP, "skills": [], "known": set()}
        self.draw_random_skills(self.p1, START_SKILLS)
        self.draw_random_skills(self.p2, START_SKILLS)
        self.turn = random.choice([1, 2])
        self.round = 1
        self.actions_left = 1
        self.used_skills_this_turn = set()
        self.game_over = False
        self.winner = 0
        self.mulligan_active = True
        self.mulligan_done = {1: False, 2: False}
        self.mulligan_selected = {1: set(), 2: set()}
        self.logs = []
        self.last_sfx = "turn"
        first = self.get_p(self.turn)["name"]
        self.log(self._msg(
            f"对局开始！经硬币判定，由【{first}】先手。双方进入开局换牌阶段。",
            f"Match started! Coin toss favors [{first}]. Mulligan phase begins."
        ))

    def toggle_mulligan_card(self, p_idx, sk):
        if not self.mulligan_active or self.mulligan_done.get(p_idx):
            return
        p = self.get_p(p_idx)
        if sk not in p["skills"]:
            return
        sel = self.mulligan_selected[p_idx]
        if sk in sel:
            sel.remove(sk)
        else:
            sel.add(sk)

    def confirm_mulligan(self, p_idx, chosen_list=None):
        if not self.mulligan_active or self.mulligan_done.get(p_idx):
            return
        p = self.get_p(p_idx)
        to_swap = list(chosen_list) if chosen_list is not None else list(self.mulligan_selected[p_idx])
        valid_swap = [s for s in to_swap if s in p["skills"]]
        if valid_swap:
            p["skills"] = [s for s in p["skills"] if s not in valid_swap]
            self.draw_random_skills(p, len(valid_swap), exclude=valid_swap)
            self.log(self._msg(
                f"【{p['name']}】更换了 {len(valid_swap)} 张起手牌。",
                f"[{p['name']}] mulliganed {len(valid_swap)} card(s)."
            ))
        else:
            self.log(self._msg(f"【{p['name']}】保留了全部起手牌。", f"[{p['name']}] kept all starting cards."))
        self.mulligan_done[p_idx] = True
        self.mulligan_selected[p_idx].clear()
        if self.mulligan_done[1] and self.mulligan_done[2]:
            self.mulligan_active = False
            first = self.get_p(self.turn)["name"]
            self.log(self._msg(
                f"双方起手确认完毕！第 1 回合正式开始，由【{first}】行动。",
                f"Mulligan complete! Round 1 starts with [{first}]."
            ))

    def can_use(self, p_idx, skill):
        if self.game_over or self.mulligan_active or self.turn != p_idx:
            return False, ""
        p = self.get_p(p_idx)
        if skill not in p["skills"]:
            return False, self._msg("未持有该技能", "Skill not in hand")
        if skill in self.used_skills_this_turn:
            return False, self._msg("本回合已用过同名技能", "Already cast this turn")
        if skill == "💥 重击" and p["mp"] < 2:
            return False, self._msg("需要至少 2 MP", "Requires at least 2 MP")
        if skill == "🎁 补给" and len(p["skills"]) >= MAX_SKILLS:
            return False, self._msg("手牌已达上限", "Hand is full")
        return True, ""

    def _check_victory(self):
        if self.game_over:
            return True
        if self.p1["hp"] <= 0 and self.p2["hp"] <= 0:
            self.game_over = True
            self.winner = 3
        elif self.p2["hp"] <= 0:
            self.game_over = True
            self.winner = 1
        elif self.p1["hp"] <= 0:
            self.game_over = True
            self.winner = 2
        if self.game_over:
            self.last_sfx = "win"
            if self.winner == 3:
                self.log(self._msg("双方同归于尽，本局平局！", "Double KO! Match ends in a draw."))
            else:
                wname = self.get_p(self.winner)["name"]
                self.log(self._msg(f"对局结束！【{wname}】获得最终胜利！", f"Match Over! [{wname}] wins!"))
        return self.game_over

    def use_skill(self, p_idx, skill):
        ok, reason = self.can_use(p_idx, skill)
        if not ok:
            return False, reason
        me = self.get_p(p_idx)
        opp = self.get_p(3 - p_idx)
        me["skills"].remove(skill)
        me["known"].discard(skill)
        self.used_skills_this_turn.add(skill)
        sname = sk_name(skill, self.lang)
        free_action = False

        if skill == "⚔️ 攻击":
            dmg = me["mp"]
            opp["hp"] = max(0, opp["hp"] - dmg)
            self.last_sfx = "cast"
            self.log(self._msg(f"【{me['name']}】释放 {sname}，造成 {dmg} 点伤害！", f"[{me['name']}] cast {sname} for {dmg} dmg!"))
        elif skill == "💥 重击":
            me["mp"] -= 2
            dmg = me["mp"] + 3
            opp["hp"] = max(0, opp["hp"] - dmg)
            self.last_sfx = "heavy"
            self.log(self._msg(f"【{me['name']}】消耗 2 MP 释放 {sname}，造成 {dmg} 点爆发伤害！", f"[{me['name']}] spent 2 MP on {sname} for {dmg} burst dmg!"))
        elif skill == "⚡ 冲击":
            opp["hp"] = max(0, opp["hp"] - 5)
            self.last_sfx = "cast"
            self.log(self._msg(f"【{me['name']}】释放 {sname}，造成 5 点固定伤害！", f"[{me['name']}] cast {sname} for 5 fixed dmg!"))
        elif skill == "📜 计划":
            gain = min(MAX_MP - me["mp"], 3)
            me["mp"] += gain
            self.last_sfx = "buff"
            self.log(self._msg(f"【{me['name']}】释放 {sname}，MP +{gain}（当前 {me['mp']}）。", f"[{me['name']}] cast {sname}, MP +{gain} (now {me['mp']})."))
        elif skill == "💚 治疗":
            heal = min(MAX_HP - me["hp"], (me["mp"] // 2) + 2)
            me["hp"] += heal
            self.last_sfx = "heal"
            self.log(self._msg(f"【{me['name']}】释放 {sname}，回复 {heal} 点生命值。", f"[{me['name']}] cast {sname}, restored {heal} HP."))
        elif skill == "💣 爆破":
            self.last_sfx = "heavy"
            if opp["hp"] <= 5 or me["hp"] >= 20:
                cnt = len(me["skills"])
                me["skills"].clear()
                me["known"].clear()
                self.draw_random_skills(me, max(2, cnt))
                self.log(self._msg(f"【{me['name']}】触发 {sname} 重铸，刷新了全部手牌！", f"[{me['name']}] triggered {sname} Reforge and refreshed hand!"))
            else:
                drain = min(4, opp["hp"] - 5)
                opp["hp"] -= drain
                me["hp"] = min(MAX_HP, me["hp"] + drain)
                self.log(self._msg(f"【{me['name']}】释放 {sname}，汲取了对手 {drain} 点生命值！", f"[{me['name']}] cast {sname}, drained {drain} HP!"))
        elif skill == "🌀 掠夺":
            stolen = min(1, opp["mp"])
            opp["mp"] -= stolen
            me["mp"] = min(MAX_MP, me["mp"] + stolen)
            self.last_sfx = "buff"
            self.log(self._msg(f"【{me['name']}】释放 {sname}，偷取了 {stolen} 点 MP！", f"[{me['name']}] cast {sname}, stole {stolen} MP!"))
        elif skill == "🎁 补给":
            free_action = True
            drawn = self.draw_random_skills(me, 2, exclude={skill})
            self.last_sfx = "buff"
            self.log(self._msg(f"【{me['name']}】释放 {sname}（免费），抽到了 {len(drawn)} 张新技能。", f"[{me['name']}] cast {sname} (Free), drew {len(drawn)} skill(s)."))
        elif skill == "👁️ 侦察":
            free_action = True
            opp["hp"] = max(0, opp["hp"] - 2)
            hidden = [s for s in opp["skills"] if s not in opp["known"]]
            self.last_sfx = "cast"
            if hidden:
                peeked = random.sample(hidden, min(2, len(hidden)))
                opp["known"].update(peeked)
                names = "、".join(sk_name(s, self.lang) for s in peeked)
                self.log(self._msg(f"【{me['name']}】释放 {sname}（免费），造成 2 伤并看破：{names}！", f"[{me['name']}] cast {sname} (Free), 2 dmg & revealed: {names}!"))
            else:
                drawn = self.draw_random_skills(me, 1, exclude={skill})
                self.log(self._msg(f"【{me['name']}】释放 {sname}（免费），对方已无暗牌，转为抽取 {len(drawn)} 张牌！", f"[{me['name']}] cast {sname} (Free), all revealed so drew {len(drawn)} card!"))

        if self._check_victory():
            return True, ""

        if not free_action:
            self.actions_left -= 1
            if self.actions_left <= 0:
                self.end_turn(p_idx, auto=True)
        return True, ""

    def end_turn(self, p_idx, auto=False):
        if self.game_over or self.mulligan_active or self.turn != p_idx:
            return
        me = self.get_p(p_idx)
        if not auto:
            gain = min(MAX_MP - me["mp"], 1)
            me["mp"] += gain
            self.last_sfx = "turn"
            self.log(self._msg(f"【{me['name']}】结束回合，MP +{gain}。", f"[{me['name']}] ended turn, MP +{gain}."))

        self.turn = 3 - p_idx
        self.round += 1
        self.used_skills_this_turn.clear()
        self.actions_left = self.max_actions_for_round()

        nxt = self.get_p(self.turn)
        if len(nxt["skills"]) < MAX_SKILLS:
            self.draw_random_skills(nxt, 1)

        if self.round > MAX_ROUNDS:
            ot_dmg = 2 ** (self.round - MAX_ROUNDS - 1)
            self.p1["hp"] = max(0, self.p1["hp"] - ot_dmg)
            self.p2["hp"] = max(0, self.p2["hp"] - ot_dmg)
            self.last_sfx = "heavy"
            self.log(self._msg(
                f"⚡ 加时绝杀（第 {self.round} 回合）！双方各受到 {ot_dmg} 点环境灼烧伤害！",
                f"⚡ Sudden Death (Round {self.round})! Both players take {ot_dmg} burn damage!"
            ))
            if self._check_victory():
                return

        self.log(self._msg(
            f"--- 第 {self.round} 回合，轮到【{nxt['name']}】行动（可用 {self.actions_left} 次出招）---",
            f"--- Round {self.round}, [{nxt['name']}]'s turn ({self.actions_left} play(s)) ---"
        ))

    def to_dict(self):
        return {
            "p1": {**self.p1, "known": list(self.p1["known"])},
            "p2": {**self.p2, "known": list(self.p2["known"])},
            "turn": self.turn,
            "round": self.round,
            "actions_left": self.actions_left,
            "used": list(self.used_skills_this_turn),
            "game_over": self.game_over,
            "winner": self.winner,
            "mulligan_active": self.mulligan_active,
            "mulligan_done": {str(k): v for k, v in self.mulligan_done.items()},
            "logs": self.logs[-40:],
        }

    def from_dict(self, d):
        for idx, k in ((1, "p1"), (2, "p2")):
            src = d[k]
            dst = self.p1 if idx == 1 else self.p2
            dst.update({"name": src["name"], "hp": src["hp"], "mp": src["mp"], "skills": list(src["skills"]), "known": set(src.get("known", []))})
        self.turn = d["turn"]
        self.round = d["round"]
        self.actions_left = d["actions_left"]
        self.used_skills_this_turn = set(d.get("used", []))
        self.game_over = d["game_over"]
        self.winner = d["winner"]
        self.mulligan_active = d.get("mulligan_active", False)
        md = d.get("mulligan_done", {})
        self.mulligan_done = {1: bool(md.get("1", False)), 2: bool(md.get("2", False))}
        self.logs = list(d.get("logs", []))


# ==================== 矩形背景与边框辅助 ====================
class CardBox(BoxLayout):
    def __init__(self, bg=C_BG_PANEL, border=C_BORDER_SUB, radius=8, line_w=1.2, **kw):
        super().__init__(**kw)
        self._bg = bg
        self._border = border
        self._radius = dp(radius)
        self._line_w = line_w
        with self.canvas.before:
            self._c_bg = Color(*self._bg)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self._radius])
            self._c_bd = Color(*self._border)
            self._line = Line(rounded_rectangle=[self.x, self.y, self.width, self.height, self._radius], width=self._line_w)
        self.bind(pos=self._sync, size=self._sync)

    def set_colors(self, bg=None, border=None):
        if bg is not None:
            self._bg = bg
            self._c_bg.rgba = bg
        if border is not None:
            self._border = border
            self._c_bd.rgba = border

    def _sync(self, *_):
        self._rect.pos = self.pos
        self._rect.size = self.size
        self._line.rounded_rectangle = [self.x, self.y, self.width, self.height, self._radius]


# ==================== 支持扇形旋转与全屏自由拖动的卡牌组件 ====================
class DraggableCard(CardBox):
    def __init__(self, sk_key, lang, can_cast, is_mulligan, is_mull_sel, is_exposed,
                 on_tap, on_drag_start, on_drag_move, on_drag_end, **kw):
        meta = SKILL_DB[sk_key]
        accent = hex_rgba(meta["color"])
        if is_mulligan:
            bg = C_BG_CARD_SEL if is_mull_sel else C_BG_CARD_ACT
            bd = C_WARN if is_mull_sel else C_BORDER_STR
        else:
            bg = C_BG_CARD_ACT if can_cast else C_BG_CARD
            bd = accent if can_cast else C_BORDER_SUB
        super().__init__(
            orientation="vertical",
            padding=dp(6),
            spacing=dp(3),
            bg=bg,
            border=bd,
            radius=8,
            line_w=1.6 if (can_cast or is_mull_sel) else 1.0,
            size_hint=(None, None),
            **kw,
        )

        self.sk_key = sk_key
        self.can_cast = can_cast
        self.is_mulligan = is_mulligan
        self.on_tap = on_tap
        self.on_drag_start = on_drag_start
        self.on_drag_move = on_drag_move
        self.on_drag_end = on_drag_end

        self._base_pos = (0, 0)
        self._base_angle = 0.0
        self._hovered = False
        self._touch_uid = None
        self._start_pos = (0, 0)
        self._offset = (0, 0)
        self._dragging = False
        self._last_tap_t = 0.0

        # 扇形旋转与悬停放大矩阵
        with self.canvas.before:
            PushMatrix()
            self._rot = Rotate(angle=0, origin=self.center)
            self._scl = Scale(x=1.0, y=1.0, origin=self.center)
        with self.canvas.after:
            PopMatrix()
        self.bind(pos=self._update_xform, size=self._update_xform)

        top_row = BoxLayout(size_hint_y=None, height=dp(20))
        lbl_name = Label(
            text=sk_name(sk_key, lang),
            font_size=dp(12),
            bold=True,
            color=accent if (can_cast or is_mulligan) else C_SUB,
            halign="left",
            valign="middle",
        )
        lbl_name.bind(size=lbl_name.setter("text_size"))
        badge_txt = tr("mull_badge", lang) if is_mull_sel else (tr("exposed", lang) if is_exposed else meta["tag"][1 if lang == "en" else 0])
        badge_col = C_WARN if is_mull_sel else (C_INTEL if is_exposed else C_DIM)
        lbl_tag = Label(text=badge_txt, font_size=dp(9), color=badge_col, halign="right", valign="middle", size_hint_x=0.45)
        lbl_tag.bind(size=lbl_tag.setter("text_size"))
        top_row.add_widget(lbl_name)
        top_row.add_widget(lbl_tag)

        lbl_desc = Label(
            text=meta["desc"][1 if lang == "en" else 0],
            font_size=dp(10),
            color=C_TEXT if (can_cast or is_mulligan) else C_DIM,
            halign="left",
            valign="top",
        )
        lbl_desc.bind(size=lbl_desc.setter("text_size"))

        self.add_widget(top_row)
        self.add_widget(lbl_desc)

    def _update_xform(self, *_):
        self._rot.origin = self.center
        self._scl.origin = self.center

    def set_fan_pose(self, pos, angle):
        self._base_pos = pos
        self._base_angle = angle
        if self._hovered:
            self.pos = (pos[0], pos[1] + dp(18))
            self._rot.angle = 0.0
            self._scl.x = 1.12
            self._scl.y = 1.12
        else:
            self.pos = pos
            self._rot.angle = angle
            self._scl.x = 1.0
            self._scl.y = 1.0

    def set_hovered(self, flag):
        if self._hovered == flag:
            return
        self._hovered = flag
        self.set_fan_pose(self._base_pos, self._base_angle)

    def on_touch_down(self, touch):
        if not self.collide_point(*touch.pos):
            return super().on_touch_down(touch)
        touch.grab(self)
        self._touch_uid = touch.uid
        self._start_pos = touch.pos
        wx, wy = self.to_window(*self.pos)
        self._offset = (touch.x - wx, touch.y - wy)
        self._dragging = False
        self.set_hovered(True)
        if self.parent and hasattr(self.parent, "bring_to_front"):
            self.parent.bring_to_front(self)
        return True

    def on_touch_move(self, touch):
        if touch.grab_current is not self or touch.uid != self._touch_uid:
            return super().on_touch_move(touch)
        dx = touch.x - self._start_pos[0]
        dy = touch.y - self._start_pos[1]
        if not self._dragging and math.hypot(dx, dy) > dp(10) and self.can_cast and not self.is_mulligan:
            self._dragging = True
            self.visible = False
            self.opacity = 0.0
            if self.parent and hasattr(self.parent, "relayout_fan"):
                self.parent.relayout_fan()
            self.on_drag_start(self.sk_key, self.size, (touch.x - self._offset[0], touch.y - self._offset[1]))
        if self._dragging:
            self.on_drag_move((touch.x - self._offset[0], touch.y - self._offset[1]), touch.pos)
        return True

    def on_touch_up(self, touch):
        if touch.grab_current is not self or touch.uid != self._touch_uid:
            return super().on_touch_up(touch)
        touch.ungrab(self)
        self._touch_uid = None
        self.set_hovered(False)
        if self._dragging:
            self._dragging = False
            self.opacity = 1.0
            if self.parent and hasattr(self.parent, "relayout_fan"):
                self.parent.relayout_fan()
            self.on_drag_end(self.sk_key, touch.pos)
        else:
            now = time.time()
            if self.is_mulligan:
                self.on_tap(self.sk_key, single=True)
            elif now - self._last_tap_t < 0.35:
                self.on_tap(self.sk_key, single=False)
            self._last_tap_t = now
        return True


class FanHandArea(FloatLayout):
    """弧形扇面手牌容器：自动计算扇角、拱高、边缘重叠与拖出后实时聚拢"""
    def __init__(self, **kw):
        super().__init__(**kw)
        self._cards = []
        self.bind(pos=self.relayout_fan, size=self.relayout_fan)

    def add_card(self, card):
        self._cards.append(card)
        self.add_widget(card)
        self.relayout_fan()

    def bring_to_front(self, card):
        if card in self.children:
            self.remove_widget(card)
            self.add_widget(card)

    def relayout_fan(self, *_):
        active = [c for c in self._cards if c.opacity > 0.1]
        n = len(active)
        if n == 0 or self.width <= 0 or self.height <= 0:
            return

        card_h = min(dp(116), max(dp(84), self.height - dp(14)))
        card_w = min(dp(106), max(dp(74), card_h * 0.86))

        # 扇形总张角与水平步进（牌多时自动适度重叠）
        max_spread_deg = min(28.0, max(0.0, (n - 1) * 5.2))
        avail_w = max(card_w, self.width - dp(24))
        step_x = min(card_w * 0.82, (avail_w - card_w) / max(1, n - 1)) if n > 1 else 0.0
        total_w = card_w + step_x * (n - 1)
        start_x = self.x + (self.width - total_w) * 0.5
        base_y = self.y + dp(4)

        mid = (n - 1) / 2.0
        for i, c in enumerate(active):
            c.size = (card_w, card_h)
            norm = (i - mid) / max(1.0, mid) if n > 1 else 0.0  # -1.0 ~ +1.0
            angle = -norm * (max_spread_deg * 0.5)  # 左侧逆时针正角，右侧顺时针负角
            arch_y = (1.0 - norm * norm) * dp(12) if n > 1 else dp(6)
            cx = start_x + i * step_x
            cy = base_y + arch_y
            c.set_fan_pose((cx, cy), angle)


# ==================== 主界面与完整交互逻辑 ====================
class DuelRoot(FloatLayout):
    def __init__(self, **kw):
        super().__init__(**kw)
        with self.canvas.before:
            Color(*C_BG_MAIN)
            self._bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[0])
        self.bind(pos=self._sync_bg, size=self._sync_bg)

        self.profile = load_profile()
        self.lang = self.profile.get("lang", "zh")
        self.ai_diff = self.profile.get("ai_diff", "normal")
        self.sound_on = bool(self.profile.get("sound", True))

        self.engine = DuelEngine(self.lang)
        self.mode = "menu"
        self.my_seat = 1
        self.local_view = 1
        self.pass_locked = False
        self.bot_name = ""
        self.bot_event = None
        self.net_queue = queue.Queue()
        self.net = NetManager(self._on_net_msg, self._on_net_disc)
        self.clients_info = {}
        self.guest_seat = None

        self.ghost_card = None
        self.cast_zone_box = None
        self.cast_zone_lbl = None

        self.main_box = BoxLayout(orientation="vertical")
        self.add_widget(self.main_box)

        Clock.schedule_interval(self._poll_net, 0.05)
        self.show_menu()

    def _sync_bg(self, *_):
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size

    def _play_engine_sfx(self):
        if self.engine.last_sfx:
            SoundFX.play(self.engine.last_sfx, self.sound_on)
            self.engine.last_sfx = None

    def _clear_ghost(self):
        if self.ghost_card and self.ghost_card.parent:
            self.remove_widget(self.ghost_card)
        self.ghost_card = None

    # -------------------- 菜单界面 --------------------
    def show_menu(self):
        self._clear_ghost()
        if self.bot_event:
            self.bot_event.cancel()
            self.bot_event = None
        self.net.close()
        self.mode = "menu"
        self.main_box.clear_widgets()

        root = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(10))

        # 顶栏：标题 + 语言/音效开关
        top = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        title = Label(text=tr("menu_title", self.lang), font_size=dp(22), bold=True, color=C_TEXT, halign="left", valign="middle")
        title.bind(size=title.setter("text_size"))
        btn_lang = Button(text="EN / 中文", size_hint_x=None, width=dp(96), background_color=C_BG_ELEV, color=C_TEXT)
        btn_lang.bind(on_release=lambda *_: self._toggle_lang())
        btn_sfx = Button(text=tr("sound_on" if self.sound_on else "sound_off", self.lang), size_hint_x=None, width=dp(96), background_color=C_BG_ELEV, color=C_HP if self.sound_on else C_SUB)
        btn_sfx.bind(on_release=lambda *_: self._toggle_sfx())
        top.add_widget(title)
        top.add_widget(btn_lang)
        top.add_widget(btn_sfx)
        root.add_widget(top)

        # 中部：左列设置与模式 + 右列技能简表
        mid = BoxLayout(spacing=dp(12))

        left = CardBox(orientation="vertical", padding=dp(12), spacing=dp(8), size_hint_x=0.46)
        nick_row = BoxLayout(size_hint_y=None, height=dp(38), spacing=dp(8))
        nick_row.add_widget(Label(text=tr("nickname_label", self.lang), size_hint_x=0.35, color=C_SUB, font_size=dp(13)))
        self.inp_nick = TextInput(text=self.profile.get("nickname", ""), hint_text=tr("player_def", self.lang), multiline=False, font_size=dp(14), background_color=C_BG_ELEV, foreground_color=C_TEXT)
        nick_row.add_widget(self.inp_nick)
        left.add_widget(nick_row)

        diff_row = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))
        diff_row.add_widget(Label(text=tr("ai_diff_label", self.lang), size_hint_x=0.35, color=C_SUB, font_size=dp(13)))
        for dk in ("easy", "normal", "hard"):
            active = self.ai_diff == dk
            b = Button(text=tr(f"diff_{dk}", self.lang), font_size=dp(12), background_color=C_MP if active else C_BG_ELEV, color=C_TEXT)
            b.bind(on_release=lambda _, k=dk: self._set_diff(k))
            diff_row.add_widget(b)
        left.add_widget(diff_row)

        modes = [
            ("mode_ai", C_HP, self._start_ai),
            ("mode_2p", C_MP, self._start_2p),
            ("mode_host", C_WARN, self._open_host_dlg),
            ("mode_join", C_INTEL, self._open_join_dlg),
        ]
        for mk, col, cb in modes:
            btn = Button(text=tr(mk, self.lang), font_size=dp(15), bold=True, background_color=col, color=C_BG_MAIN)
            btn.bind(on_release=lambda _, f=cb: f())
            left.add_widget(btn)

        right = CardBox(orientation="vertical", padding=dp(10), spacing=dp(6), size_hint_x=0.54)
        hdr = Label(text=tr("skill_table_hdr", self.lang), size_hint_y=None, height=dp(26), font_size=dp(14), bold=True, color=C_TEXT, halign="left")
        hdr.bind(size=hdr.setter("text_size"))
        right.add_widget(hdr)

        grid = GridLayout(cols=3, spacing=dp(6))
        for sk in SKILL_NAMES:
            meta = SKILL_DB[sk]
            box = CardBox(orientation="vertical", padding=dp(5), bg=C_BG_ELEV, border=hex_rgba(meta["color"], 0.6), radius=6)
            l1 = Label(text=sk_name(sk, self.lang), font_size=dp(12), bold=True, color=hex_rgba(meta["color"]), size_hint_y=None, height=dp(20))
            l2 = Label(text=meta["desc"][1 if self.lang == "en" else 0], font_size=dp(10), color=C_SUB)
            box.add_widget(l1)
            box.add_widget(l2)
            grid.add_widget(box)
        right.add_widget(grid)

        mid.add_widget(left)
        mid.add_widget(right)
        root.add_widget(mid)

        # 底部战绩栏
        st = self.profile["stats"]
        stats_lbl = Label(
            text=tr("stats_fmt", self.lang,
                    aw=st["ai"]["win"], al=st["ai"]["loss"], ad=st["ai"]["draw"],
                    ow=st["online"]["win"], ol=st["online"]["loss"], od=st["online"]["draw"],
                    ip=get_local_ip()),
            size_hint_y=None, height=dp(24), font_size=dp(12), color=C_SUB
        )
        root.add_widget(stats_lbl)
        self.main_box.add_widget(root)

    def _save_nick(self):
        if hasattr(self, "inp_nick"):
            self.profile["nickname"] = self.inp_nick.text.strip()
            save_profile(self.profile)

    def _toggle_lang(self):
        self._save_nick()
        self.lang = "en" if self.lang == "zh" else "zh"
        self.profile["lang"] = self.lang
        self.engine.lang = self.lang
        save_profile(self.profile)
        self.show_menu()

    def _toggle_sfx(self):
        self._save_nick()
        self.sound_on = not self.sound_on
        self.profile["sound"] = self.sound_on
        save_profile(self.profile)
        self.show_menu()

    def _set_diff(self, dk):
        self._save_nick()
        self.ai_diff = dk
        self.profile["ai_diff"] = dk
        save_profile(self.profile)
        self.show_menu()

    def _get_nick(self, fallback_key="player_def"):
        self._save_nick()
        return self.profile["nickname"] or tr(fallback_key, self.lang)

    # -------------------- 启动各类模式 --------------------
    def _start_ai(self):
        me_name = self._get_nick("player_def")
        zh_n, en_n = random.choice(BOT_PERSONAS)
        self.bot_name = en_n if self.lang == "en" else zh_n
        self.mode = "ai"
        self.my_seat = 1
        self.engine.lang = self.lang
        self.engine.start_new(me_name, self.bot_name)
        self._bot_mulligan()
        self._play_engine_sfx()
        self.render_arena()

    def _bot_mulligan(self):
        p2 = self.engine.get_p(2)
        keep_pref = {"📜 计划", "⚔️ 攻击", "🎁 补给", "👁️ 侦察"}
        if self.ai_diff == "easy":
            swap = random.sample(p2["skills"], random.randint(0, 2))
        else:
            swap = [s for s in p2["skills"] if s not in keep_pref][:2]
        self.engine.confirm_mulligan(2, swap)

    def _start_2p(self):
        self._save_nick()
        self.mode = "2p"
        self.my_seat = 1
        self.local_view = 1
        self.pass_locked = False
        self.engine.lang = self.lang
        self.engine.start_new(tr("p1_def", self.lang), tr("p2_def", self.lang))
        self._play_engine_sfx()
        self.render_arena()

    # -------------------- 联机弹窗与收发 --------------------
    def _open_host_dlg(self):
        my_name = self._get_nick("host_def")
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(Label(text=f"IP: {get_local_ip()}   {tr('dlg_port', self.lang)}", font_size=dp(14)))
        inp = TextInput(text=str(DEFAULT_PORT), multiline=False, font_size=dp(15))
        box.add_widget(inp)
        btn = Button(text=tr("dlg_host", self.lang), size_hint_y=None, height=dp(42), background_color=C_HP, color=C_BG_MAIN, bold=True)
        box.add_widget(btn)
        pop = Popup(title=tr("dlg_host", self.lang), content=box, size_hint=(0.55, 0.45))

        def go(*_):
            try:
                port = int(inp.text.strip())
                self.net.host(port)
                pop.dismiss()
                self.mode = "host"
                self.my_seat = 1
                self.clients_info.clear()
                self.guest_seat = None
                self.engine.lang = self.lang
                self.engine.start_new(my_name, tr("guest_def", self.lang))
                self.engine.log(f"房间已创建（端口 {port}），等待访客加入...")
                self.render_arena()
            except Exception as e:
                self._alert(tr("dlg_err", self.lang), str(e))

        btn.bind(on_release=go)
        pop.open()

    def _open_join_dlg(self):
        my_name = self._get_nick("guest_def")
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(8))
        inp_ip = TextInput(text=self.profile.get("last_ip", "127.0.0.1"), hint_text=tr("dlg_ip", self.lang), multiline=False, font_size=dp(15))
        inp_port = TextInput(text=str(DEFAULT_PORT), hint_text=tr("dlg_port", self.lang), multiline=False, font_size=dp(15))
        btn = Button(text=tr("dlg_join", self.lang), size_hint_y=None, height=dp(42), background_color=C_MP, color=C_BG_MAIN, bold=True)
        box.add_widget(inp_ip)
        box.add_widget(inp_port)
        box.add_widget(btn)
        pop = Popup(title=tr("dlg_join", self.lang), content=box, size_hint=(0.55, 0.52))

        def go(*_):
            ip = inp_ip.text.strip()
            try:
                port = int(inp_port.text.strip())
                self.net.connect(ip, port)
                self.profile["last_ip"] = ip
                save_profile(self.profile)
                pop.dismiss()
                self.mode = "guest"
                self.my_seat = 2
                self.net.send({"type": "hello", "name": my_name})
                self.render_arena()
            except Exception as e:
                self._alert(tr("dlg_err", self.lang), str(e))

        btn.bind(on_release=go)
        pop.open()

    def _alert(self, title, msg):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        box.add_widget(Label(text=msg, font_size=dp(14)))
        b = Button(text="OK", size_hint_y=None, height=dp(38))
        box.add_widget(b)
        p = Popup(title=title, content=box, size_hint=(0.5, 0.4))
        b.bind(on_release=p.dismiss)
        p.open()

    def _on_net_msg(self, msg):
        self.net_queue.put(msg)

    def _on_net_disc(self):
        self.net_queue.put({"type": "_disconnected"})

    def _poll_net(self, *_):
        while not self.net_queue.empty():
            msg = self.net_queue.get_nowait()
            t = msg.get("type")
            if t == "_disconnected":
                self._alert(tr("dlg_disc", self.lang), tr("dlg_closed", self.lang))
                self.show_menu()
                return
            if self.mode == "host":
                self._handle_host_msg(msg)
            elif self.mode == "guest":
                self._handle_guest_msg(msg)

    def _broadcast_state(self):
        if self.mode == "host":
            self.net.send({"type": "state", "state": self.engine.to_dict()})

    def _handle_host_msg(self, msg):
        t = msg.get("type")
        cid = msg.get("_cid")
        if t == "hello":
            name = str(msg.get("name") or tr("guest_def", self.lang))[:16]
            if self.guest_seat is None:
                self.guest_seat = cid
                self.clients_info[cid] = {"name": name, "role": "player"}
                self.net.send({"type": "welcome", "role": "player"}, target_cid=cid)
                self.engine.start_new(self.engine.p1["name"], name)
                self._broadcast_state()
                self.render_arena()
            else:
                self.clients_info[cid] = {"name": name, "role": "spec"}
                self.net.send({"type": "welcome", "role": "spec"}, target_cid=cid)
                self._broadcast_state()
                self.render_arena()
        elif t == "_client_left":
            if cid == self.guest_seat:
                self.guest_seat = None
                self.engine.log("对手已离开房间。")
                self._broadcast_state()
                self.render_arena()
        elif t == "mulligan" and cid == self.guest_seat:
            self.engine.confirm_mulligan(2, msg.get("skills", []))
            self._play_engine_sfx()
            self._broadcast_state()
            self.render_arena()
        elif t == "cast" and cid == self.guest_seat:
            ok, _ = self.engine.use_skill(2, msg.get("skill"))
            if ok:
                self._record_online_result()
                self._play_engine_sfx()
                self._broadcast_state()
                self.render_arena()
        elif t == "end_turn" and cid == self.guest_seat:
            self.engine.end_turn(2)
            self._record_online_result()
            self._play_engine_sfx()
            self._broadcast_state()
            self.render_arena()
        elif t == "surrender" and cid == self.guest_seat:
            self.engine.game_over = True
            self.engine.winner = 1
            self.engine.log(f"【{self.engine.p2['name']}】选择投降！")
            self._record_online_result()
            self._broadcast_state()
            self.render_arena()
        elif t == "restart" and cid == self.guest_seat:
            self.engine.start_new(self.engine.p1["name"], self.engine.p2["name"])
            self._broadcast_state()
            self.render_arena()

    def _handle_guest_msg(self, msg):
        t = msg.get("type")
        if t == "welcome":
            self.my_seat = 2 if msg.get("role") == "player" else 0
            self.render_arena()
        elif t == "state":
            prev_over = self.engine.game_over
            self.engine.from_dict(msg["state"])
            if not prev_over and self.engine.game_over:
                self._record_online_result()
            self.render_arena()

    def _record_online_result(self):
        if not self.engine.game_over or self.my_seat not in (1, 2):
            return
        st = self.profile["stats"]["online"]
        if self.engine.winner == 3:
            st["draw"] += 1
        elif self.engine.winner == self.my_seat:
            st["win"] += 1
        else:
            st["loss"] += 1
        save_profile(self.profile)

    # -------------------- 战斗竞技场渲染 --------------------
    def render_arena(self):
        self._clear_ghost()
        self.main_box.clear_widgets()
        eng = self.engine

        if self.mode == "2p":
            self.my_seat = self.local_view

        me_idx = self.my_seat if self.my_seat in (1, 2) else 1
        opp_idx = 3 - me_idx
        me = eng.get_p(me_idx)
        opp = eng.get_p(opp_idx)
        is_spec = self.my_seat == 0

        root = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(8))

        # 1. 顶部状态栏
        top = CardBox(size_hint_y=None, height=dp(44), padding=[dp(10), dp(4)], spacing=dp(8))
        btn_back = Button(text=tr("back_menu", self.lang), size_hint_x=None, width=dp(88), background_color=C_BG_ELEV, color=C_SUB, font_size=dp(12))
        btn_back.bind(on_release=lambda *_: self.show_menu())
        top.add_widget(btn_back)

        if eng.mulligan_active:
            r_txt = tr("mull_phase", self.lang)
        elif eng.round > MAX_ROUNDS:
            ot = eng.round - MAX_ROUNDS
            r_txt = tr("round_ot_fmt", self.lang, ot=ot, r=eng.round, dmg=2 ** (ot - 1), spec="")
        else:
            warn = tr("final_round", self.lang) if eng.round == MAX_ROUNDS else (tr("near_end", self.lang) if eng.round >= 10 else "")
            r_txt = tr("round_fmt", self.lang, r=eng.round, max_r=MAX_ROUNDS, warn=warn, spec="")

        lbl_round = Label(text=r_txt, font_size=dp(14), bold=True, color=C_DANGER if eng.round > MAX_ROUNDS else C_TEXT)
        top.add_widget(lbl_round)

        turn_txt = tr("game_over", self.lang) if eng.game_over else (tr("mull_phase", self.lang) if eng.mulligan_active else tr("turn_fmt", self.lang, name=eng.get_p(eng.turn)["name"]))
        lbl_turn = Label(text=turn_txt, font_size=dp(13), color=C_HP if (not eng.mulligan_active and eng.turn == me_idx) else C_WARN)
        top.add_widget(lbl_turn)

        if not is_spec and not eng.game_over:
            btn_sur = Button(text=tr("surrender", self.lang), size_hint_x=None, width=dp(72), background_color=C_BG_ELEV, color=C_DANGER, font_size=dp(12))
            btn_sur.bind(on_release=lambda *_: self._do_surrender())
            top.add_widget(btn_sur)
        root.add_widget(top)

        # 2. 对手信息栏
        opp_bar = CardBox(size_hint_y=None, height=dp(58), padding=[dp(12), dp(6)], spacing=dp(10))
        opp_info = Label(
            text=f"[b]{opp['name']}[/b]    HP: {opp['hp']}/{MAX_HP}    MP: {opp['mp']}/{MAX_MP}",
            markup=True, font_size=dp(15), color=C_TEXT, halign="left", valign="middle"
        )
        opp_info.bind(size=opp_info.setter("text_size"))
        rev_names = [sk_name(s, self.lang) for s in opp["skills"] if (is_spec or s in opp["known"])]
        hid_cnt = len(opp["skills"]) - len(rev_names)
        intel_str = tr("intel_spec", self.lang, cnt=len(opp["skills"])) if is_spec else tr("intel_normal", self.lang, rev=len(rev_names), hid=hid_cnt)
        if rev_names:
            intel_str += f"  [{', '.join(rev_names)}]"
        opp_intel = Label(text=intel_str, font_size=dp(12), color=C_INTEL, halign="right", valign="middle")
        opp_intel.bind(size=opp_intel.setter("text_size"))
        opp_bar.add_widget(opp_info)
        opp_bar.add_widget(opp_intel)
        root.add_widget(opp_bar)

        # 3. 中央释放区 + 战报区
        mid = BoxLayout(spacing=dp(10), size_hint_y=0.34)
        self.cast_zone_box = CardBox(orientation="vertical", padding=dp(10), bg=C_BG_PANEL, border=C_BORDER_STR, radius=10, line_w=1.5, size_hint_x=0.45)
        self.cast_zone_lbl = Label(text=tr("cast_slot_idle", self.lang), font_size=dp(15), bold=True, color=C_SUB)
        self.cast_zone_box.add_widget(self.cast_zone_lbl)

        if eng.game_over:
            btn_again = Button(text=tr("play_again", self.lang), size_hint_y=None, height=dp(40), background_color=C_HP, color=C_BG_MAIN, bold=True)
            btn_again.bind(on_release=lambda *_: self._do_restart())
            self.cast_zone_box.add_widget(btn_again)
        elif eng.mulligan_active and not is_spec:
            if eng.mulligan_done.get(me_idx):
                self.cast_zone_lbl.text = tr("mull_wait_opp", self.lang)
            else:
                sel_cnt = len(eng.mulligan_selected[me_idx])
                self.cast_zone_lbl.text = tr("mull_banner", self.lang)
                btn_mull = Button(text=tr("mull_confirm", self.lang, cnt=sel_cnt), size_hint_y=None, height=dp(40), background_color=C_WARN, color=C_BG_MAIN, bold=True)
                btn_mull.bind(on_release=lambda *_: self._confirm_mulligan())
                self.cast_zone_box.add_widget(btn_mull)

        log_box = CardBox(orientation="vertical", padding=dp(8), size_hint_x=0.55)
        sv = ScrollView()
        log_txt = "\n".join(eng.logs[-12:]) if eng.logs else tr("history_empty", self.lang)
        lbl_log = Label(text=log_txt, font_size=dp(12), color=C_SUB, halign="left", valign="top", size_hint_y=None)
        lbl_log.bind(texture_size=lambda inst, val: setattr(inst, "height", max(val[1], dp(80))))
        lbl_log.bind(size=lbl_log.setter("text_size"))
        sv.add_widget(lbl_log)
        log_box.add_widget(sv)

        mid.add_widget(self.cast_zone_box)
        mid.add_widget(log_box)
        root.add_widget(mid)

        # 4. 己方状态与结束回合按钮
        me_bar = CardBox(size_hint_y=None, height=dp(52), padding=[dp(12), dp(6)], spacing=dp(10))
        me_info = Label(
            text=f"[b]{me['name']}[/b]    HP: [color=#34D399]{me['hp']}/{MAX_HP}[/color]    MP: [color=#60A5FA]{me['mp']}/{MAX_MP}[/color]    ({tr('actions_fmt', self.lang, left=eng.actions_left, max=eng.max_actions_for_round())})",
            markup=True, font_size=dp(14), color=C_TEXT, halign="left", valign="middle"
        )
        me_info.bind(size=me_info.setter("text_size"))
        me_bar.add_widget(me_info)

        can_act = (not is_spec) and (not eng.game_over) and (not eng.mulligan_active) and (eng.turn == me_idx)
        if can_act:
            btn_end = Button(text=tr("end_turn", self.lang), size_hint_x=None, width=dp(150), background_color=C_MP, color=C_BG_MAIN, bold=True, font_size=dp(13))
            btn_end.bind(on_release=lambda *_: self._do_end_turn())
            me_bar.add_widget(btn_end)
        root.add_widget(me_bar)

        # 5. 底部手牌区（支持自由拖动）
        hand_wrap = CardBox(orientation="vertical", padding=dp(8), spacing=dp(4))
        hint_key = "hand_hint_spec" if is_spec else ("hand_hint_mull" if eng.mulligan_active else ("hand_hint_act" if can_act else "hand_hint_wait"))
        lbl_hint = Label(text=tr(hint_key, self.lang), size_hint_y=None, height=dp(20), font_size=dp(12), color=C_WARN if eng.mulligan_active else C_SUB)
        hand_wrap.add_widget(lbl_hint)

        cards_row = BoxLayout(spacing=dp(6))
     if self.mode == "2p" and self.pass_locked:
         btn_pass = Button(text=tr("pass_btn", self.lang, name=me["name"]), font_size=dp(16), bold=True, background_color=C_BG_ELEV, color=C_WARN)
         btn_pass.bind(on_release=lambda *_: self._unlock_pass())
         cards_row.add_widget(btn_pass)
     elif not me["skills"]:
         cards_row.add_widget(Label(text=tr("no_cards", self.lang), color=C_DIM))
     else:
         is_mull = eng.mulligan_active and not is_spec and not eng.mulligan_done.get(me_idx)
         for sk in me["skills"]:
             ok, _ = eng.can_use(me_idx, sk)
             c = DraggableCard(
                 sk_key=sk,
                 lang=self.lang,
                 can_cast=(can_act and ok),
                 is_mulligan=is_mull,
                 is_mull_sel=(sk in eng.mulligan_selected.get(me_idx, set())),
                 is_exposed=(sk in me["known"]),
                 on_tap=self._on_card_tap,
                 on_drag_start=self._on_card_drag_start,
                 on_drag_move=self._on_card_drag_move,
                 on_drag_end=self._on_card_drag_end,
             )
             cards_row.add_widget(c)
     hand_wrap.add_widget(cards_row)
     root.add_widget(hand_wrap)

    # -------------------- 自由拖动与卡牌交互回调 --------------------
    def _on_card_drag_start(self, sk_key, card_size, win_pos):
        self._clear_ghost()
        meta = SKILL_DB[sk_key]
        accent = hex_rgba(meta["color"])
        ghost = CardBox(orientation="vertical", padding=dp(6), spacing=dp(3), bg=C_BG_CARD_ACT, border=accent, radius=8, line_w=2.0, size_hint=(None, None), size=card_size, pos=win_pos)
        l1 = Label(text=sk_name(sk_key, self.lang), font_size=dp(13), bold=True, color=accent, size_hint_y=None, height=dp(22))
        l2 = Label(text=meta["desc"][1 if self.lang == "en" else 0], font_size=dp(11), color=C_TEXT)
        ghost.add_widget(l1)
        ghost.add_widget(l2)
        self.ghost_card = ghost
        self.add_widget(ghost)

    def _on_card_drag_move(self, win_pos, finger_pos):
        if self.ghost_card:
            self.ghost_card.pos = win_pos
        if self.cast_zone_box and self.cast_zone_lbl:
            in_zone = self._is_in_cast_zone(finger_pos)
            self.cast_zone_box.set_colors(
                bg=C_BG_CARD_ACT if in_zone else C_BG_PANEL,
                border=C_HP if in_zone else C_BORDER_STR,
            )
            self.cast_zone_lbl.text = tr("cast_slot_hover" if in_zone else "cast_slot_idle", self.lang)
            self.cast_zone_lbl.color = C_HP if in_zone else C_SUB

    def _on_card_drag_end(self, sk_key, finger_pos):
        self._clear_ghost()
        in_zone = self._is_in_cast_zone(finger_pos)
        if self.cast_zone_box and self.cast_zone_lbl:
            self.cast_zone_box.set_colors(bg=C_BG_PANEL, border=C_BORDER_STR)
            self.cast_zone_lbl.text = tr("cast_slot_idle", self.lang)
            self.cast_zone_lbl.color = C_SUB
        if in_zone:
            self._cast_skill(sk_key)

    def _is_in_cast_zone(self, finger_pos):
        if not self.cast_zone_box:
            return False
        cx, cy = self.cast_zone_box.to_window(*self.cast_zone_box.pos)
        cw, ch = self.cast_zone_box.size
        margin = dp(24)
        return (cx - margin <= finger_pos[0] <= cx + cw + margin) and (cy - margin <= finger_pos[1] <= cy + ch + margin)

    def _on_card_tap(self, sk_key, single=True):
        me_idx = self.my_seat if self.my_seat in (1, 2) else 1
        if self.engine.mulligan_active:
            self.engine.toggle_mulligan_card(me_idx, sk_key)
            self.render_arena()
        elif not single:
            self._cast_skill(sk_key)

    def _confirm_mulligan(self):
        me_idx = self.my_seat if self.my_seat in (1, 2) else 1
        if self.mode == "guest":
            self.net.send({"type": "mulligan", "skills": list(self.engine.mulligan_selected[2])})
            self.engine.mulligan_done[2] = True
            self.render_arena()
            return
        self.engine.confirm_mulligan(me_idx)
        self._play_engine_sfx()
        if self.mode == "2p" and self.engine.mulligan_active:
            self.local_view = 3 - me_idx
            self.pass_locked = True
        elif self.mode == "2p" and not self.engine.mulligan_active:
            self.local_view = self.engine.turn
            self.pass_locked = True
        elif self.mode == "host":
            self._broadcast_state()
        self.render_arena()
        self._maybe_schedule_bot()

    def _cast_skill(self, sk_key):
        me_idx = self.my_seat if self.my_seat in (1, 2) else 1
        if self.mode == "guest":
            self.net.send({"type": "cast", "skill": sk_key})
            return
        prev_turn = self.engine.turn
        ok, _ = self.engine.use_skill(me_idx, sk_key)
        if not ok:
            return
        self._play_engine_sfx()
        if self.mode == "ai" and self.engine.game_over:
            self._record_ai_result()
        elif self.mode == "host":
            self._record_online_result()
            self._broadcast_state()
        elif self.mode == "2p" and not self.engine.game_over and self.engine.turn != prev_turn:
            self.local_view = self.engine.turn
            self.pass_locked = True
        self.render_arena()
        self._maybe_schedule_bot()

    def _do_end_turn(self):
        me_idx = self.my_seat if self.my_seat in (1, 2) else 1
        if self.mode == "guest":
            self.net.send({"type": "end_turn"})
            return
        self.engine.end_turn(me_idx)
        self._play_engine_sfx()
        if self.mode == "ai" and self.engine.game_over:
            self._record_ai_result()
        elif self.mode == "host":
            self._record_online_result()
            self._broadcast_state()
        elif self.mode == "2p" and not self.engine.game_over:
            self.local_view = self.engine.turn
            self.pass_locked = True
        self.render_arena()
        self._maybe_schedule_bot()

    def _unlock_pass(self):
        self.pass_locked = False
        self.render_arena()

    def _do_surrender(self):
        me_idx = self.my_seat if self.my_seat in (1, 2) else 1
        if self.mode == "guest":
            self.net.send({"type": "surrender"})
            return
        self.engine.game_over = True
        self.engine.winner = 3 - me_idx
        self.engine.log(f"【{self.engine.get_p(me_idx)['name']}】选择投降！")
        if self.mode == "ai":
            self._record_ai_result()
        elif self.mode == "host":
            self._record_online_result()
            self._broadcast_state()
        self.render_arena()

    def _do_restart(self):
        if self.mode == "ai":
            self._start_ai()
        elif self.mode == "2p":
            self._start_2p()
        elif self.mode == "host":
            self.engine.start_new(self.engine.p1["name"], self.engine.p2["name"])
            self._broadcast_state()
            self.render_arena()
        elif self.mode == "guest":
            self.net.send({"type": "restart"})

    def _record_ai_result(self):
        st = self.profile["stats"]["ai"]
        if self.engine.winner == 3:
            st["draw"] += 1
        elif self.engine.winner == 1:
            st["win"] += 1
        else:
            st["loss"] += 1
        save_profile(self.profile)

    # -------------------- AI 自动决策 --------------------
    def _maybe_schedule_bot(self):
        if self.mode != "ai" or self.engine.game_over or self.engine.mulligan_active or self.engine.turn != 2:
            return
        if self.bot_event:
            self.bot_event.cancel()
        self.bot_event = Clock.schedule_once(self._bot_step, 0.65)

    def _bot_step(self, *_):
        self.bot_event = None
        if self.mode != "ai" or self.engine.game_over or self.engine.turn != 2:
            return
        p2 = self.engine.get_p(2)
        p1 = self.engine.get_p(1)
        usable = [s for s in p2["skills"] if self.engine.can_use(2, s)[0]]
        if not usable:
            self.engine.end_turn(2)
            self._play_engine_sfx()
            if self.engine.game_over:
                self._record_ai_result()
            self.render_arena()
            return

        chosen = None
        if self.ai_diff == "easy":
            chosen = random.choice(usable)
        else:
            for s in usable:
                if s == "💥 重击" and p2["mp"] + 1 >= p1["hp"]:
                    chosen = s
                    break
                if s == "⚔️ 攻击" and p2["mp"] >= p1["hp"]:
                    chosen = s
                    break
                if s == "⚡ 冲击" and 5 >= p1["hp"]:
                    chosen = s
                    break
            if not chosen:
                for free_s in ("🎁 补给", "👁️ 侦察"):
                    if free_s in usable:
                        chosen = free_s
                        break
            if not chosen:
                if p2["hp"] <= 8 and "💚 治疗" in usable:
                    chosen = "💚 治疗"
                elif p2["mp"] <= 2 and "📜 计划" in usable:
                    chosen = "📜 计划"
                elif "💥 重击" in usable and p2["mp"] >= 4:
                    chosen = "💥 重击"
                else:
                    chosen = random.choice(usable)

        self.engine.use_skill(2, chosen)
        self._play_engine_sfx()
        if self.engine.game_over:
            self._record_ai_result()
        self.render_arena()
        self._maybe_schedule_bot()


class DuelAndroidApp(App):
    def build(self):
        Window.clearcolor = C_BG_MAIN
        SoundFX.init_sfx()
        return DuelRoot()


if __name__ == "__main__":
    DuelAndroidApp().run()
