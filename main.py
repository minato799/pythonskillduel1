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
from kivy.graphics import Color, Line, RoundedRectangle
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

# ==================== 字体与路径配置 ====================
APP_DIR = os.path.dirname(os.path.abspath(__file__))
FONT_PATH = os.path.join(APP_DIR, "font.ttf")
if os.path.exists(FONT_PATH):
    LabelBase.register(name="Roboto", fn_regular=FONT_PATH, fn_bold=FONT_PATH)

def get_storage_dir():
    try:
        app = App.get_running_app()
        if app and getattr(app, "user_data_dir", None):
            os.makedirs(app.user_data_dir, exist_ok=True)
            return app.user_data_dir
    except Exception:
        pass
    return APP_DIR

# ==================== 游戏常量与配置 ====================
DEFAULT_PORT = 5555
MAX_ROUNDS = 12
MAX_HP = 25
MAX_MP = 12
START_HP = 20
START_MP = 1
START_SKILLS = 4
MAX_SKILLS = 9
MAX_ROOM_CLIENTS = 10
MAX_EQUIPPED_EMOTES = 10

C_BG = (0.067, 0.071, 0.082, 1)
C_PANEL = (0.094, 0.102, 0.122, 1)
C_ELEV = (0.129, 0.141, 0.169, 1)
C_CARD = (0.141, 0.153, 0.184, 1)
C_CARD_ACT = (0.180, 0.196, 0.235, 1)
C_BORDER = (0.294, 0.333, 0.388, 1)
C_TEXT = (0.953, 0.957, 0.965, 1)
C_SUB = (0.612, 0.639, 0.686, 1)
C_HP = (0.204, 0.827, 0.600, 1)
C_MP = (0.376, 0.647, 0.980, 1)
C_WARN = (0.984, 0.749, 0.141, 1)
C_DANGER = (0.973, 0.443, 0.443, 1)
C_INTEL = (0.655, 0.545, 0.980, 1)

BOT_PERSONAS = [
    ("林默", "Leo"), ("陈屿", "Ethan"), ("苏晴", "Chloe"), ("顾北", "Noah"),
    ("陆离", "Lucas"), ("沈星", "Maya"), ("江川", "Liam"), ("周燃", "Zoe"),
]

SKILL_DB = {
    "攻击": {"name": ("攻击", "Attack"), "tag": ("常规", "Normal"), "desc": ("造成等同当前\nMP 的伤害", "Damage equal\nto current MP"), "rgba": (0.576, 0.773, 0.992, 1)},
    "重击": {"name": ("重击", "Heavy"), "tag": ("-2 MP", "-2 MP"), "desc": ("造成 MP + 3\n点爆发伤害", "Deal MP + 3\nburst damage"), "rgba": (0.988, 0.647, 0.647, 1)},
    "冲击": {"name": ("冲击", "Shock"), "tag": ("常规", "Normal"), "desc": ("固定造成\n5 点伤害", "Deal fixed\n5 damage"), "rgba": (0.988, 0.827, 0.302, 1)},
    "计划": {"name": ("计划", "Plan"), "tag": ("蓄能", "Charge"), "desc": ("MP +3\n(上限 12)", "Gain +3 MP\n(Max 12)"), "rgba": (0.769, 0.710, 0.992, 1)},
    "治疗": {"name": ("治疗", "Heal"), "tag": ("回复", "Heal"), "desc": ("回复 MP÷2+2\n点生命值", "Restore\nMP÷2 + 2 HP"), "rgba": (0.431, 0.906, 0.718, 1)},
    "爆破": {"name": ("爆破", "Blast"), "tag": ("换血/重铸", "Drain/Reforge"), "desc": ("换血(留敌5HP)\n敌≤5或己≥20重铸", "Drain (min 5 HP)\nReforge ≤5/≥20"), "rgba": (0.992, 0.729, 0.455, 1)},
    "掠夺": {"name": ("掠夺", "Steal"), "tag": ("干扰", "Disrupt"), "desc": ("偷取对手\n1 点 MP", "Steal 1 MP\nfrom opponent"), "rgba": (0.404, 0.910, 0.976, 1)},
    "补给": {"name": ("补给", "Supply"), "tag": ("免费", "Free"), "desc": ("抽 2 张其他技能\n(不耗出招次数)", "Draw 2 skills\n(Free action)"), "rgba": (0.976, 0.659, 0.831, 1)},
    "侦察": {"name": ("侦察", "Scout"), "tag": ("免费", "Free"), "desc": ("2伤+窥2牌\n全明牌时抽1牌", "2 dmg + peek 2\nDraw 1 if all seen"), "rgba": (0.647, 0.706, 0.988, 1)},
}
SKILL_NAMES = list(SKILL_DB.keys())

EMOTES = [
    ("哈喽", "Hello there"), ("祝好运，玩开心", "Good luck, have fun"),
    ("打得不错！", "Well played!"), ("漂亮！", "Brilliant!"),
    ("哎哟", "Oops"), ("好痛！", "Ouch!"),
    ("你在打什么主意？", "What are you planning?"), ("该你了", "Your turn"),
    ("我们绝不投降！", "We will never surrender!"), ("GG！", "GG!"),
]
EMOTE_ZH_TO_EN = dict(EMOTES)
EMOTE_EN_TO_ZH = {en: zh for zh, en in EMOTES}

I18N = {
    "title": ("随 机 技 能 对 决", "RANDOM SKILL DUEL"),
    "nick": ("玩家昵称", "Nickname"),
    "diff": ("训练强度", "Bot Level"),
    "easy": ("轻松", "Easy"),
    "normal": ("标准", "Normal"),
    "hard": ("高手", "Hard"),
    "ai": ("训练模式", "Training Mode"),
    "p2": ("本地双人", "Local 2P"),
    "host": ("创建房间", "Host Room"),
    "join": ("加入房间", "Join Room"),
    "sheet": ("技能简表", "Skill Sheet"),
    "menu": ("菜单", "Menu"),
    "surrender": ("投降", "Surrender"),
    "log": ("战报", "Log"),
    "emote": ("表情", "Emote"),
    "end_turn": ("结束回合 (+1 MP)", "End Turn (+1 MP)"),
    "hint_act": ("点击或上滑出牌 · 长按预览手牌", "Tap/Swipe up to cast · Hold to peek"),
    "hint_wait": ("等待对手行动 · 长按预览手牌", "Opponent's turn · Hold to peek"),
    "hint_spec": ("观战模式 · 长按预览手牌", "Spectator · Hold to peek"),
    "no_cards": ("当前无可用手牌", "No cards in hand"),
    "again": ("再来一局", "Play Again"),
    "pass": ("请交给【{name}】\n点击查看手牌", "Pass to [{name}]\nTap to view hand"),
}

def tr(k, lang="zh", **kw):
    v = I18N.get(k, (k, k))[1 if lang == "en" else 0]
    return v.format(**kw) if kw else v

def sk_name(sk, lang="zh"):
    m = SKILL_DB.get(sk)
    return m["name"][1 if lang == "en" else 0] if m else sk

def emote_txt(p, lang="zh"):
    return EMOTE_ZH_TO_EN.get(p, p) if lang == "en" else EMOTE_EN_TO_ZH.get(p, p)

# ==================== 柔和 WAV 音效 ====================
class SoundFX:
    _sounds = {}
    _ready = False

    @classmethod
    def init_sfx(cls):
        if cls._ready:
            return
        cls._ready = True
        d = os.path.join(get_storage_dir(), "duel_sfx")
        os.makedirs(d, exist_ok=True)
        specs = {
            "cast": [(320, 480, 0.08, 0.25)],
            "heavy": [(190, 95, 0.16, 0.35), (130, 75, 0.14, 0.30)],
            "heal": [(523, 523, 0.07, 0.22), (659, 659, 0.07, 0.22), (784, 784, 0.11, 0.25)],
            "buff": [(440, 660, 0.11, 0.22)],
            "turn": [(360, 360, 0.06, 0.18)],
            "win": [(523, 523, 0.09, 0.25), (659, 659, 0.09, 0.25), (784, 784, 0.09, 0.25), (1046, 1046, 0.18, 0.28)],
            "loss": [(392, 370, 0.12, 0.22), (330, 290, 0.22, 0.22)],
        }
        sr = 22050
        for name, notes in specs.items():
            path = os.path.join(d, f"{name}.wav")
            if not os.path.exists(path):
                frames = bytearray()
                for fs, fe, dur, amp in notes:
                    tot = int(sr * dur)
                    for i in range(tot):
                        t, prog = i / sr, i / max(1, tot)
                        env = math.sin(math.pi * min(1.0, prog * 6.0)) if prog < 0.16 else (1.0 - prog) ** 1.4
                        freq = fs + (fe - fs) * prog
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

    @classmethod
    def play(cls, name, enabled=True):
        if not enabled:
            return
        cls.init_sfx()
        s = cls._sounds.get(name)
        if s:
            try:
                s.stop()
                s.play()
            except Exception:
                pass

# ==================== 核心规则与状态机 ====================
def get_local_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"

def get_max_actions(r):
    return min(2, (r - 1) // 3 + 1)

def draw_skill(exclude=None):
    pool = [s for s in SKILL_NAMES if s != exclude] if exclude else SKILL_NAMES
    return random.choice(pool)

def can_demo_reforge(my_hp, opp_hp):
    return (opp_hp <= 5) or (my_hp >= 20)

def get_live_preview(sk, my_mp, my_hp=START_HP, opp_hp=START_HP, has_unk=True, lang="zh"):
    en = (lang == "en")
    if sk == "攻击": return f"{my_mp} DMG" if en else f"{my_mp} 伤"
    if sk == "重击": return f"{my_mp + 3} DMG" if en else f"{my_mp + 3} 伤"
    if sk == "冲击": return "5 DMG" if en else "5 伤"
    if sk == "计划": return f"+{min(3, MAX_MP - my_mp)} MP"
    if sk == "治疗": return f"+{(my_mp // 2) + 2} HP"
    if sk == "爆破":
        if can_demo_reforge(my_hp, opp_hp):
            return "Reforge" if en else "免费重铸"
        v = max(1, my_mp // 2)
        return f"{v}DMG/+{v}HP" if en else f"{v}伤/+{v}血"
    if sk == "掠夺": return "Steal 1 MP" if en else "偷 1 MP"
    if sk == "补给": return "+2 Skills" if en else "+2 技能"
    if sk == "侦察": return ("2DMG+Peek2" if has_unk else "2DMG+Draw1") if en else ("2伤+窥2牌" if has_unk else "2伤+抽1牌")
    return ""

def apply_skill_effect(sk, me, opp, lang="zh"):
    if sk == "攻击":
        opp["hp"] -= me["mp"]
        return True, "", "", "cast"
    if sk == "重击":
        opp["hp"] -= me["mp"] + 3
        me["mp"] = max(0, me["mp"] - 2)
        return True, "", "", "heavy"
    if sk == "冲击":
        opp["hp"] -= 5
        return True, "", "", "heavy"
    if sk == "计划":
        me["mp"] += min(3, MAX_MP - me["mp"])
        return True, "", "", "buff"
    if sk == "治疗":
        me["hp"] += min((me["mp"] // 2) + 2, MAX_HP - me["hp"])
        return True, "", "", "heal"
    if sk == "爆破":
        if can_demo_reforge(me["hp"], opp["hp"]):
            ns = draw_skill(exclude="爆破")
            if len(me["skills"]) < MAX_SKILLS:
                me["skills"].append(ns)
                me["known"].append(False)
                me["new_flags"].append(True)
            d = sk_name(ns, lang)
            return False, (f"Reforged: [{d}]" if lang == "en" else f"爆破重铸：【{d}】"), ("reforged [Blast]" if lang == "en" else "触发【爆破】重铸"), "buff"
        dmg = max(1, me["mp"] // 2)
        opp["hp"] = max(5, opp["hp"] - dmg)
        me["hp"] += min(dmg, MAX_HP - me["hp"])
        return True, "", "", "heal"
    if sk == "掠夺":
        st = min(1, opp["mp"])
        opp["mp"] -= st
        me["mp"] += min(st, MAX_MP - me["mp"])
        return True, "", "", "buff"
    if sk == "补给":
        g = []
        for _ in range(2):
            if len(me["skills"]) >= MAX_SKILLS:
                break
            s = draw_skill(exclude="补给")
            me["skills"].append(s)
            me["known"].append(False)
            me["new_flags"].append(True)
            g.append(sk_name(s, lang))
        priv = (f"Drew: {', '.join(g)}" if g else "Hand full") if lang == "en" else (f"补给：{'、'.join(g)}" if g else "手牌已满")
        return False, priv, "", "buff"
    if sk == "侦察":
        opp["hp"] -= 2
        unk = [i for i, k in enumerate(opp["known"]) if not k]
        if unk:
            for idx in random.sample(unk, min(2, len(unk))):
                opp["known"][idx] = True
            return False, "", "", "cast"
        if len(me["skills"]) < MAX_SKILLS:
            s = draw_skill(exclude="侦察")
            me["skills"].append(s)
            me["known"].append(False)
            me["new_flags"].append(True)
            d = sk_name(s, lang)
            return False, (f"Scout bonus: [{d}]" if lang == "en" else f"侦察摸牌：【{d}】"), ("triggered Scout draw" if lang == "en" else "侦察触发额外摸牌"), "buff"
        return False, "", "", "cast"
    return True, "", "", "cast"

class GameState:
    def __init__(self, p1="玩家 1", p2="玩家 2", lang="zh"):
        self.names = [p1, p2]
        self.lang = lang
        self.reset()

    def reset(self):
        deck0, deck1 = SKILL_NAMES * 2, SKILL_NAMES * 2
        random.shuffle(deck0)
        random.shuffle(deck1)
        self.players = [
            {"hp": START_HP, "mp": START_MP, "skills": deck0[:START_SKILLS], "known": [False] * START_SKILLS, "new_flags": [False] * START_SKILLS},
            {"hp": START_HP, "mp": START_MP, "skills": deck1[:START_SKILLS], "known": [False] * START_SKILLS, "new_flags": [False] * START_SKILLS},
        ]
        self.first_player = random.choice([0, 1])
        self.active_player = self.first_player
        self.turns_played = 0
        self.actions_left = 1
        self.surrender_by = None
        self.last_draw = ""
        self.last_action_log = ""
        self.last_emote_banner = ""
        self.last_played_card = None
        self.play_seq = 0
        self.history_logs = []
        self.phase = "combat"
        self.begin_turn(first=True)

    @property
    def round_num(self):
        return (self.turns_played // 2) + 1

    @property
    def max_actions(self):
        return get_max_actions(self.round_num)

    def _log(self, t):
        self.history_logs.append(t)
        if len(self.history_logs) > 80:
            self.history_logs = self.history_logs[-80:]

    def begin_turn(self, first=False):
        p = self.active_player
        self.actions_left = self.max_actions
        self.players[p]["new_flags"] = [False] * len(self.players[p]["skills"])
        if first:
            fn = self.names[self.first_player]
            self.last_draw = "First skips Turn 1 draw" if self.lang == "en" else "先手首回合少抽 1 张"
            self.last_action_log = f"{fn} goes first" if self.lang == "en" else f"{fn} 先攻"
            self._log(f"[R1] {self.last_action_log}")
            return
        if len(self.players[p]["skills"]) < MAX_SKILLS:
            d = draw_skill()
            self.players[p]["skills"].append(d)
            self.players[p]["known"].append(False)
            self.players[p]["new_flags"].append(True)
            dn = sk_name(d, self.lang)
            self.last_draw = f"Drew: {dn}" if self.lang == "en" else f"抽牌：{dn}"
        else:
            self.last_draw = f"Hand Full ({MAX_SKILLS})" if self.lang == "en" else f"手牌已满 ({MAX_SKILLS})"

    def apply_skill(self, idx):
        p = self.active_player
        me, enemy = self.players[p], self.players[1 - p]
        if not (0 <= idx < len(me["skills"])):
            return
        me["new_flags"] = [False] * len(me["skills"])
        chosen = me["skills"].pop(idx)
        me["known"].pop(idx)
        me["new_flags"].pop(idx)
        pn = self.names[p]
        mp_b = me["mp"]
        consume, priv, pub, sfx = apply_skill_effect(chosen, me, enemy, self.lang)
        self.play_seq += 1
        self.last_played_card = {"skill": chosen, "by_name": pn, "mp": mp_b, "sfx": sfx, "seq": self.play_seq}
        disp = sk_name(chosen, self.lang)
        self.last_action_log = f"{pn} {pub}" if pub else (f"{pn} cast [{disp}]" if self.lang == "en" else f"{pn} 打出【{disp}】")
        self._log(f"[R{self.round_num}] {self.last_action_log}")
        if priv:
            self.last_draw = priv
        if consume:
            self.actions_left -= 1
        if me["hp"] <= 0 or enemy["hp"] <= 0:
            self.phase = "ended"
        elif self.actions_left <= 0 or not me["skills"]:
            self.end_turn()

    def end_turn(self):
        p = self.active_player
        self.players[p]["new_flags"] = [False] * len(self.players[p]["skills"])
        self.players[p]["mp"] = min(MAX_MP, self.players[p]["mp"] + 1)
        self.turns_played += 1
        if self.players[0]["hp"] <= 0 or self.players[1]["hp"] <= 0 or self.turns_played >= MAX_ROUNDS * 2:
            self.phase = "ended"
            return
        self.active_player = 1 - p
        self.begin_turn(first=False)

    def surrender(self, p):
        self.surrender_by = p
        self.players[p]["hp"] = 0
        self.phase = "ended"

    def get_winner_info(self):
        en = (self.lang == "en")
        if self.surrender_by in (0, 1):
            w = 1 - self.surrender_by
            return w, (f"{self.names[self.surrender_by]} surrendered · {self.names[w]} Wins!" if en else f"{self.names[self.surrender_by]} 投降 · {self.names[w]} 获胜")
        hp0, hp1 = self.players[0]["hp"], self.players[1]["hp"]
        mp0, mp1 = self.players[0]["mp"], self.players[1]["mp"]
        if hp0 != hp1:
            w = 0 if hp0 > hp1 else 1
            return w, (f"{self.names[w]} Wins!" if en else f"{self.names[w]} 获胜")
        if mp0 != mp1:
            w = 0 if mp0 > mp1 else 1
            return w, (f"HP Tied · {self.names[w]} wins by MP" if en else f"血量相同 · {self.names[w]} 凭更高 MP 获胜")
        return None, ("Draw" if en else "平局")

    def to_snapshot(self, role, spec_cnt=0):
        def m_sk(r):
            pd = self.players[r]
            return list(pd["skills"]) if (role in (r, 2)) else [sk if pd["known"][i] else "???" for i, sk in enumerate(pd["skills"])]

        def m_new(r):
            pd = self.players[r]
            return list(pd["new_flags"]) if (role in (r, 2)) else [False] * len(pd["skills"])

        w_idx, w_txt = self.get_winner_info() if self.phase == "ended" else (None, "")
        return {
            "phase": self.phase, "round_num": self.round_num, "active_player": self.active_player,
            "actions_left": self.actions_left, "max_actions": self.max_actions,
            "hp": [self.players[0]["hp"], self.players[1]["hp"]], "mp": [self.players[0]["mp"], self.players[1]["mp"]],
            "names": list(self.names), "skills": [m_sk(0), m_sk(1)],
            "known": [list(self.players[0]["known"]), list(self.players[1]["known"])],
            "new_flags": [m_new(0), m_new(1)], "winner_idx": w_idx, "winner_text": w_txt,
            "last_draw": self.last_draw if role in (self.active_player, 2) else "",
            "last_action_log": self.last_action_log, "last_emote_banner": self.last_emote_banner,
            "last_played_card": dict(self.last_played_card) if self.last_played_card else None,
            "history_logs": list(self.history_logs), "viewer_role": role, "spectators_count": spec_cnt,
        }

def ai_choose_next_skill(ai_skills, ai_hp, ai_mp, p_hp, p_mp, acts_left, r_num, max_acts, unk_cnt=0, diff="normal"):
    if not ai_skills or acts_left <= 0:
        return None
    if diff == "easy" and random.random() < 0.45:
        return random.randrange(len(ai_skills))

    def sim(sk, ah, am, ph, pm):
        if sk == "攻击": ph -= am
        elif sk == "重击": ph -= am + 3; am = max(0, am - 2)
        elif sk == "冲击": ph -= 5
        elif sk == "计划": am += min(3, MAX_MP - am)
        elif sk == "治疗": ah += min((am // 2) + 2, MAX_HP - ah)
        elif sk == "爆破" and not can_demo_reforge(ah, ph):
            d = max(1, am // 2); ph, ah = max(5, ph - d), ah + min(d, MAX_HP - ah)
        elif sk == "掠夺":
            st = min(1, pm); pm, am = pm - st, am + min(st, MAX_MP - am)
        elif sk == "侦察": ph -= 2
        return ah, am, ph, pm

    def eval_s(ah, am, ph, pm, spent):
        if ph <= 0:
            return 10000.0 - spent
        hp_w = 3.2 if ah <= 9 else (2.3 if ah <= 15 else 1.6)
        mp_w = 3.5 if (r_num >= MAX_ROUNDS - 1 and ah == ph) else max(0.3, min(1.8, (MAX_ROUNDS - r_num) * 0.25))
        return ah * hp_w - ph * (2.6 if ph <= 10 else 2.0) + (am - pm * 0.7) * mp_w - spent * 3.0

    best_s, best_i, lethal = eval_s(ai_hp, ai_mp, p_hp, p_mp, 0), None, False
    def dfs(rem, ah, am, ph, pm, acts, spent, first):
        nonlocal best_s, best_i, lethal
        if spent > 0:
            if ph <= 0: lethal = True
            sc = eval_s(ah, am, ph, pm, spent)
            if sc > best_s: best_s, best_i = sc, first
        if acts == 0 or ph <= 0: return
        seen = set()
        for i in rem:
            sk = ai_skills[i]
            if sk in ("补给", "侦察") or sk in seen or (sk == "爆破" and can_demo_reforge(ah, ph)): continue
            seen.add(sk)
            nah, nam, nph, npm = sim(sk, ah, am, ph, pm)
            dfs([x for x in rem if x != i], nah, nam, nph, npm, acts - 1, spent + 1, i if first is None else first)

    dfs(list(range(len(ai_skills))), ai_hp, ai_mp, p_hp, p_mp, acts_left, 0, None)
    if not lethal:
        if "侦察" in ai_skills and (p_hp <= 2 or unk_cnt > 0 or len(ai_skills) <= 4): return ai_skills.index("侦察")
        if "补给" in ai_skills and len(ai_skills) <= MAX_SKILLS - 2: return ai_skills.index("补给")
        if "爆破" in ai_skills and can_demo_reforge(ai_hp, p_hp) and len(ai_skills) <= 5: return ai_skills.index("爆破")
    return best_i

# ==================== 联机通信封装 ====================
class JsonSocketPeer:
    def __init__(self, conn, on_msg, on_close):
        self.conn, self.on_msg, self.on_close, self.alive = conn, on_msg, on_close, True
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        try:
            for line in self.conn.makefile("r", encoding="utf-8"):
                if not line: break
                if len(line) <= 4096:
                    self.on_msg(json.loads(line))
        except Exception:
            pass
        if self.alive:
            self.alive = False
            self.on_close()

    def send(self, obj):
        if not self.alive: return
        try:
            self.conn.sendall((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
        except Exception:
            if self.alive:
                self.alive = False
                self.on_close()

    def close(self):
        self.alive = False
        try:
            self.conn.close()
        except Exception:
            pass

# ==================== Kivy 触控手牌组件 ====================
class TouchCardWidget(FloatLayout):
    def __init__(self, idx, sk, mp, active, is_new, is_known, ctx, lang, on_play, on_peek, **kw):
        super().__init__(size_hint=(None, None), size=(dp(106), dp(146)), **kw)
        self.idx, self.sk, self.active, self.on_play, self.on_peek = idx, sk, active, on_play, on_peek
        self._touch_start = None
        self._peek_ev = None
        self._peeking = False
        self._base_y = 0

        meta = SKILL_DB.get(sk, {"name": (sk, sk), "tag": ("", ""), "desc": ("", ""), "rgba": (1, 1, 1, 1)})
        li = 1 if lang == "en" else 0
        tint = meta["rgba"]

        with self.canvas.before:
            Color(*(C_CARD if active else (0.09, 0.10, 0.12, 1)))
            self._bg = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(8)])
            Color(*(tint if is_new else (C_BORDER if active else (0.18, 0.20, 0.24, 1))))
            self._bd = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, dp(8)), width=dp(1.3))
        self.bind(pos=self._upd_gfx, size=self._upd_gfx)

        top_tag = "NEW" if is_new else ("已暴露" if is_known else meta["tag"][li])
        top_col = C_WARN if is_new else (C_INTEL if is_known else tint)
        lbl_tag = Label(text=top_tag, font_size=dp(10), bold=True, color=top_col, size_hint=(1, None), height=dp(20), pos_hint={"x": 0, "top": 0.98})
        lbl_nm = Label(text=meta["name"][li], font_size=dp(15), bold=True, color=C_TEXT if active else C_SUB, size_hint=(1, None), height=dp(26), pos_hint={"x": 0, "top": 0.82})
        lbl_ds = Label(text=meta["desc"][li], font_size=dp(10), color=C_SUB if active else (0.45, 0.48, 0.52, 1), halign="center", valign="middle", size_hint=(0.9, None), height=dp(46), pos_hint={"center_x": 0.5, "top": 0.62})
        lbl_ds.bind(size=lambda w, s: setattr(w, "text_size", s))

        prev = get_live_preview(sk, mp, ctx["my_hp"], ctx["opp_hp"], ctx["has_unk"], lang)
        lbl_pv = Label(text=prev, font_size=dp(11), bold=True, color=tint if active else C_SUB, size_hint=(1, None), height=dp(22), pos_hint={"x": 0, "y": 0.04})

        for w in (lbl_tag, lbl_nm, lbl_ds, lbl_pv):
            self.add_widget(w)

    def _upd_gfx(self, *_):
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._bd.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(8))

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            touch.grab(self)
            self._touch_start = touch.pos
            self._base_y = self.y
            self._peeking = False
            self._peek_ev = Clock.schedule_once(self._start_peek, 0.22)
            return True
        return super().on_touch_down(touch)

    def _start_peek(self, _):
        self._peeking = True
        self.y = self._base_y + dp(28)
        if self.on_peek:
            self.on_peek(self, True)

    def on_touch_move(self, touch):
        if touch.grab_current is self and self._touch_start:
            dy = touch.y - self._touch_start[1]
            if dy > dp(12):
                if self._peek_ev:
                    self._peek_ev.cancel()
                self.y = self._base_y + min(dp(60), dy)
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if touch.grab_current is self:
            touch.ungrab(self)
            if self._peek_ev:
                self._peek_ev.cancel()
            dy = (touch.y - self._touch_start[1]) if self._touch_start else 0
            self.y = self._base_y
            if self._peeking and self.on_peek:
                self.on_peek(self, False)
            if self.active and (dy > dp(36) or (not self._peeking and abs(dy) <= dp(12) and self.collide_point(*touch.pos))):
                self.on_play(self.idx)
            self._touch_start = None
            self._peeking = False
            return True
        return super().on_touch_up(touch)

# ==================== 主应用 ====================
def styled_btn(text, bg=C_ELEV, fg=C_TEXT, size=14, bold=True, **kw):
    b = Button(text=text, font_size=dp(size), bold=bold, color=fg, background_normal="", background_color=bg, **kw)
    return b

class DuelAndroidApp(App):
    def build(self):
        self.lang = "zh"
        self.diff = "normal"
        self.sound_on = True
        self.nick = ""
        self.mode = None
        self.game = None
        self.ev_q = queue.Queue()
        self.srv_sock = None
        self.client_peer = None
        self.sessions = {}
        self.seats = [0, None]
        self.next_cid = 1
        self.pass_pending = False
        self.last_turn = -1
        self.last_seq = 0

        self.root_box = BoxLayout(orientation="vertical")
        with self.root_box.canvas.before:
            Color(*C_BG)
            self._bg = RoundedRectangle(pos=self.root_box.pos, size=self.root_box.size)
        self.root_box.bind(pos=lambda w, p: setattr(self._bg, "pos", p), size=lambda w, s: setattr(self._bg, "size", s))
        SoundFX.init_sfx()
        self.show_menu()
        return self.root_box

    def cleanup_net(self):
        for s in list(self.sessions.values()):
            s.close()
        self.sessions.clear()
        if self.srv_sock:
            try: self.srv_sock.close()
            except Exception: pass
            self.srv_sock = None
        if self.client_peer:
            self.client_peer.close()
            self.client_peer = None

    # -------------------- 主菜单 --------------------
    def show_menu(self, *_):
        self.cleanup_net()
        self.mode = None
        self.root_box.clear_widgets()
        wrap = BoxLayout(orientation="horizontal", padding=dp(16), spacing=dp(16))

        left = BoxLayout(orientation="vertical", size_hint_x=0.36, spacing=dp(8))
        top_r = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))
        b_lang = styled_btn("中文 / EN", C_CARD_ACT, C_MP, 12)
        b_lang.bind(on_release=lambda *_: (setattr(self, "lang", "en" if self.lang == "zh" else "zh"), self.show_menu()))
        b_sfx = styled_btn("SFX ON" if self.sound_on else "MUTED", C_CARD_ACT, C_HP if self.sound_on else C_SUB, 12)
        b_sfx.bind(on_release=lambda *_: (setattr(self, "sound_on", not self.sound_on), self.show_menu()))
        top_r.add_widget(b_lang)
        top_r.add_widget(b_sfx)
        left.add_widget(top_r)

        left.add_widget(Label(text=tr("title", self.lang), font_size=dp(20), bold=True, color=C_TEXT, size_hint_y=None, height=dp(36)))
        self.nick_inp = TextInput(text=self.nick, hint_text=tr("nick", self.lang), multiline=False, font_size=dp(14), size_hint_y=None, height=dp(38), background_color=C_ELEV, foreground_color=C_TEXT)
        self.nick_inp.bind(text=lambda _, v: setattr(self, "nick", v.strip()[:16]))
        left.add_widget(self.nick_inp)

        d_row = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(4))
        for dk in ("easy", "normal", "hard"):
            act = (self.diff == dk)
            btn = styled_btn(tr(dk, self.lang), C_WARN if act else C_ELEV, C_BG if act else C_SUB, 12)
            btn.bind(on_release=lambda _, d=dk: (setattr(self, "diff", d), self.show_menu()))
            d_row.add_widget(btn)
        left.add_widget(d_row)

        for mk, fn in [("ai", self.start_ai), ("p2", self.start_2p), ("host", self.start_host_dlg), ("join", self.start_join_dlg)]:
            btn = styled_btn(tr(mk, self.lang), C_ELEV, C_TEXT, 14)
            btn.bind(on_release=fn)
            left.add_widget(btn)

        left.add_widget(Label(text=f"IP: {get_local_ip()}", font_size=dp(11), color=C_HP, size_hint_y=None, height=dp(22)))
        wrap.add_widget(left)

        right = BoxLayout(orientation="vertical", size_hint_x=0.64, spacing=dp(6))
        right.add_widget(Label(text=tr("sheet", self.lang), font_size=dp(15), bold=True, color=C_SUB, size_hint_y=None, height=dp(26)))
        grid = GridLayout(cols=3, spacing=dp(6))
        li = 1 if self.lang == "en" else 0
        for meta in SKILL_DB.values():
            box = BoxLayout(orientation="vertical", padding=dp(8))
            with box.canvas.before:
                Color(*C_PANEL)
                r = RoundedRectangle(pos=box.pos, size=box.size, radius=[dp(6)])
            box.bind(pos=lambda w, p, rect=r: setattr(rect, "pos", p), size=lambda w, s, rect=r: setattr(rect, "size", s))
            box.add_widget(Label(text=f"{meta['name'][li]}  [{meta['tag'][li]}]", font_size=dp(13), bold=True, color=meta["rgba"], size_hint_y=None, height=dp(22)))
            dl = Label(text=meta["desc"][li].replace("\n", " "), font_size=dp(11), color=C_SUB, halign="center", valign="middle")
            dl.bind(size=lambda w, s: setattr(w, "text_size", s))
            box.add_widget(dl)
            grid.add_widget(box)
        right.add_widget(grid)
        wrap.add_widget(right)
        self.root_box.add_widget(wrap)

    # -------------------- 战场 UI --------------------
    def build_arena(self):
        self.root_box.clear_widgets()
        self.last_seq = 0
        main = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))

        top = BoxLayout(size_hint_y=None, height=dp(36), spacing=dp(6))
        self.lbl_round = Label(text="", font_size=dp(13), bold=True, color=C_TEXT)
        self.lbl_turn = Label(text="", font_size=dp(13), bold=True, color=C_SUB)
        self.lbl_acts = Label(text="", font_size=dp(13), bold=True, color=C_HP)
        top.add_widget(self.lbl_round)
        top.add_widget(self.lbl_turn)
        top.add_widget(self.lbl_acts)

        for tk_key, bg, fg, fn in [("emote", C_ELEV, C_WARN, self.open_emote_popup), ("log", C_ELEV, C_MP, self.open_log_popup), ("surrender", C_ELEV, C_DANGER, self.on_surrender), ("menu", C_ELEV, C_SUB, self.show_menu)]:
            b = styled_btn(tr(tk_key, self.lang), bg, fg, 12, size_hint_x=None, width=dp(68))
            b.bind(on_release=fn)
            top.add_widget(b)
        main.add_widget(top)

        opp_bar = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(8))
        self.lbl_intel = Label(text="", font_size=dp(12), bold=True, color=C_INTEL, halign="left")
        self.lbl_intel.bind(size=lambda w, s: setattr(w, "text_size", s))
        self.lbl_opp_mp = Label(text="1/12 MP", font_size=dp(13), bold=True, color=C_WARN, size_hint_x=None, width=dp(90))
        opp_bar.add_widget(self.lbl_intel)
        opp_bar.add_widget(self.lbl_opp_mp)
        main.add_widget(opp_bar)

        mid = BoxLayout(size_hint_y=None, height=dp(84), spacing=dp(10))
        self.lbl_opp_hp = Label(text="", font_size=dp(15), bold=True, color=C_HP)
        center_info = BoxLayout(orientation="vertical")
        self.lbl_emote = Label(text="", font_size=dp(12), bold=True, color=C_WARN, size_hint_y=None, height=dp(20))
        self.lbl_log = Label(text="", font_size=dp(14), bold=True, color=C_TEXT)
        self.lbl_draw = Label(text="", font_size=dp(12), color=C_MP, size_hint_y=None, height=dp(20))
        center_info.add_widget(self.lbl_emote)
        center_info.add_widget(self.lbl_log)
        center_info.add_widget(self.lbl_draw)
        self.lbl_my_hp = Label(text="", font_size=dp(15), bold=True, color=C_HP)
        mid.add_widget(self.lbl_opp_hp)
        mid.add_widget(center_info)
        mid.add_widget(self.lbl_my_hp)
        main.add_widget(mid)

        act_bar = BoxLayout(size_hint_y=None, height=dp(34), spacing=dp(8))
        self.lbl_my_mp = Label(text="MP: 1/12", font_size=dp(14), bold=True, color=C_MP, size_hint_x=None, width=dp(100))
        self.lbl_hint = Label(text=tr("hint_act", self.lang), font_size=dp(12), color=C_SUB)
        self.btn_end = styled_btn(tr("end_turn", self.lang), C_TEXT, C_BG, 12, size_hint_x=None, width=dp(150))
        self.btn_end.bind(on_release=self.on_end_turn)
        act_bar.add_widget(self.lbl_my_mp)
        act_bar.add_widget(self.lbl_hint)
        act_bar.add_widget(self.btn_end)
        main.add_widget(act_bar)

        self.hand_box = FloatLayout()
        main.add_widget(self.hand_box)
        self.root_box.add_widget(main)

    def render_snap(self, snap):
        self.latest_snap = snap
        ph, role, act, rn = snap["phase"], snap["viewer_role"], snap["active_player"], snap["round_num"]
        self.lbl_round.text = f"R {rn}/{MAX_ROUNDS}"
        self.lbl_turn.text = snap["names"][act] if ph == "combat" else ph.upper()
        self.lbl_acts.text = f"{snap['actions_left']}/{snap['max_actions']}" if ph == "combat" else ""

        mi = 1 if role == 1 else 0
        oi = 1 - mi
        my_sk, opp_sk = snap["skills"][mi], snap["skills"][oi]
        my_kn, opp_kn = snap["known"][mi], snap["known"][oi]
        my_hp, opp_hp = snap["hp"][mi], snap["hp"][oi]
        my_mp, opp_mp = snap["mp"][mi], snap["mp"][oi]

        rev = [sk_name(s, self.lang) for i, s in enumerate(opp_sk) if s != "???" and (role == 2 or (i < len(opp_kn) and opp_kn[i]))]
        self.lbl_intel.text = f"Foe ({len(opp_sk)}): {', '.join(rev) if rev else '?'}"
        self.lbl_opp_mp.text = f"{opp_mp}/{MAX_MP} MP"
        self.lbl_opp_hp.text = f"{snap['names'][oi]}\n{max(0, opp_hp)}/{MAX_HP} HP"
        self.lbl_opp_hp.color = C_DANGER if opp_hp <= 5 else (C_WARN if opp_hp <= 13 else C_HP)
        self.lbl_my_hp.text = f"{snap['names'][mi]}\n{max(0, my_hp)}/{MAX_HP} HP"
        self.lbl_my_hp.color = C_DANGER if my_hp <= 5 else (C_WARN if my_hp <= 13 else C_HP)
        self.lbl_my_mp.text = f"MP: {my_mp}/{MAX_MP}"

        self.lbl_emote.text = snap.get("last_emote_banner", "")
        self.lbl_log.text = snap.get("last_action_log", "")
        self.lbl_draw.text = snap.get("last_draw", "")

        played = snap.get("last_played_card")
        if played and played.get("seq", 0) > self.last_seq:
            self.last_seq = played["seq"]
            SoundFX.play(played.get("sfx", "cast"), self.sound_on)

        self.hand_box.clear_widgets()
        if ph == "lobby":
            self.btn_end.disabled = True
            box = BoxLayout(orientation="vertical", padding=dp(20), spacing=dp(10))
            box.add_widget(Label(text=f"{snap['names'][0]} VS {snap['names'][1]}  (IP: {get_local_ip()})", font_size=dp(16), bold=True))
            if self.mode == "host" and snap["names"][1] != "(等待加入)":
                bs = styled_btn("START", C_HP, C_BG, 16, size_hint=(None, None), size=(dp(180), dp(46)), pos_hint={"center_x": 0.5})
                bs.bind(on_release=self.on_restart)
                box.add_widget(bs)
            self.hand_box.add_widget(box)
            return

        if ph == "ended":
            self.btn_end.disabled = True
            box = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(10))
            box.add_widget(Label(text=snap.get("winner_text", ""), font_size=dp(18), bold=True, color=C_WARN))
            if self.mode in ("ai", "p2", "host"):
                ba = styled_btn(tr("again", self.lang), C_TEXT, C_BG, 15, size_hint=(None, None), size=(dp(180), dp(44)), pos_hint={"center_x": 0.5})
                ba.bind(on_release=self.on_restart)
                box.add_widget(ba)
            self.hand_box.add_widget(box)
            return

        if self.mode == "p2" and self.pass_pending:
            self.btn_end.disabled = True
            bp = styled_btn(tr("pass", self.lang, name=snap["names"][act]), C_ELEV, C_TEXT, 16, size_hint=(0.6, 0.7), pos_hint={"center_x": 0.5, "center_y": 0.5})
            bp.bind(on_release=lambda *_: (setattr(self, "pass_pending", False), self.render_snap(self.game.to_snapshot(self.game.active_player))))
            self.hand_box.add_widget(bp)
            return

        can_act = (role in (0, 1)) and (ph == "combat") and (act == role)
        self.btn_end.disabled = not can_act
        self.lbl_hint.text = tr("hint_act" if can_act else ("hint_spec" if role == 2 else "hint_wait"), self.lang)

        if not my_sk:
            self.hand_box.add_widget(Label(text=tr("no_cards", self.lang), font_size=dp(14), color=C_SUB))
            return

        n = len(my_sk)
        cw = dp(106)
        avail_w = max(dp(400), self.root_box.width - dp(40))
        step = 0 if n == 1 else min(cw + dp(6), (avail_w - cw) / (n - 1))
        start_x = (avail_w - (cw + step * (n - 1))) / 2.0 + dp(10)
        ctx = {"my_hp": my_hp, "opp_hp": opp_hp, "has_unk": any(not k for k in opp_kn)}

        def on_peek(card_w, active_p):
            if active_p:
                self.hand_box.remove_widget(card_w)
                self.hand_box.add_widget(card_w)

        for i, sk in enumerate(my_sk):
            cw_obj = TouchCardWidget(i, sk, my_mp, can_act, snap["new_flags"][mi][i], my_kn[i], ctx, self.lang, self.on_play_card, on_peek)
            cw_obj.pos = (start_x + i * step, dp(8))
            self.hand_box.add_widget(cw_obj)

    # -------------------- 动作逻辑 --------------------
    def on_play_card(self, idx):
        if self.mode in ("ai", "p2"):
            self.game.apply_skill(idx)
            self._sync_local()
        elif self.mode == "host" and self._h_role() in (0, 1) and self.game.phase == "combat" and self.game.active_player == self._h_role():
            self.game.apply_skill(idx)
            self._host_broadcast()
        elif self.mode == "join" and self.client_peer:
            self.client_peer.send({"type": "action", "value": str(idx + 1)})

    def on_end_turn(self, *_):
        SoundFX.play("turn", self.sound_on)
        if self.mode in ("ai", "p2"):
            self.game.end_turn()
            self._sync_local()
        elif self.mode == "host" and self._h_role() in (0, 1) and self.game.phase == "combat" and self.game.active_player == self._h_role():
            self.game.end_turn()
            self._host_broadcast()
        elif self.mode == "join" and self.client_peer:
            self.client_peer.send({"type": "action", "value": "0"})

    def on_surrender(self, *_):
        if not self.game and self.mode != "join":
            return
        if self.mode == "ai":
            self.game.surrender(0); self._sync_local()
        elif self.mode == "p2":
            self.game.surrender(self.game.active_player); self._sync_local()
        elif self.mode == "host" and self._h_role() in (0, 1):
            self.game.surrender(self._h_role()); self._host_broadcast()
        elif self.mode == "join" and self.client_peer:
            self.client_peer.send({"type": "surrender"})

    def on_restart(self, *_):
        if self.mode == "ai":
            self.game.names[1] = random.choice(BOT_PERSONAS)[1 if self.lang == "en" else 0]
            self.game.lang = self.lang
            self.game.reset()
            self._sync_local()
        elif self.mode == "p2":
            self.game.lang = self.lang
            self.game.reset()
            self.last_turn = -1
            self._sync_local()
        elif self.mode == "host" and self.seats[0] is not None and self.seats[1] is not None:
            self.game.lang = self.lang
            self.game.reset()
            self._host_broadcast()

    def open_emote_popup(self, *_):
        grid = GridLayout(cols=2, spacing=dp(6), padding=dp(10))
        pop = Popup(title=tr("emote", self.lang), content=grid, size_hint=(0.7, 0.7))
        for zh_p, en_p in EMOTES:
            txt = en_p if self.lang == "en" else zh_p
            b = styled_btn(txt, C_ELEV, C_TEXT, 13)
            b.bind(on_release=lambda _, p=zh_p: (pop.dismiss(), self._send_emote(p)))
            grid.add_widget(b)
        pop.open()

    def _send_emote(self, pk):
        dp_txt = emote_txt(pk, self.lang)
        if self.mode == "ai":
            self.game.last_emote_banner = f"{self.game.names[0]}: “{dp_txt}”"
            if random.random() < 0.65:
                self.game.last_emote_banner += f" | {self.game.names[1]}: “{emote_txt(random.choice(EMOTES)[0], self.lang)}”"
            self.render_snap(self.game.to_snapshot(0))
        elif self.mode == "p2":
            p = self.game.active_player
            self.game.last_emote_banner = f"{self.game.names[p]}: “{dp_txt}”"
            self.render_snap(self.game.to_snapshot(p))
        elif self.mode == "host":
            self.game.last_emote_banner = f"{self.host_name}: “{dp_txt}”"
            self._host_broadcast()
        elif self.mode == "join" and self.client_peer:
            self.client_peer.send({"type": "emote", "phrase": pk})

    def open_log_popup(self, *_):
        logs = (self.latest_snap or {}).get("history_logs", [])
        sv = ScrollView()
        lbl = Label(text="\n".join(logs) if logs else "Empty", font_size=dp(13), size_hint_y=None, halign="left", valign="top")
        lbl.bind(texture_size=lambda w, s: setattr(w, "height", s[1]), width=lambda w, v: setattr(w, "text_size", (v, None)))
        sv.add_widget(lbl)
        Popup(title=tr("log", self.lang), content=sv, size_hint=(0.75, 0.75)).open()

    # -------------------- 模式启动 --------------------
    def start_ai(self, *_):
        self.cleanup_net()
        self.mode = "ai"
        bot = random.choice(BOT_PERSONAS)[1 if self.lang == "en" else 0]
        self.game = GameState(self.nick or ("玩家" if self.lang == "zh" else "Player"), bot, self.lang)
        if random.random() < 0.45:
            self.game.last_emote_banner = f"{bot}: “{emote_txt(EMOTES[0][0], self.lang)}”"
        self.build_arena()
        self._sync_local()

    def _sync_local(self):
        if self.mode == "ai":
            self.render_snap(self.game.to_snapshot(0))
            if self.game.phase == "combat" and self.game.active_player == 1:
                Clock.schedule_once(self._ai_step, 1.1)
        elif self.mode == "p2":
            if self.game.phase == "combat" and self.game.turns_played != self.last_turn:
                self.last_turn = self.game.turns_played
                self.pass_pending = True
            self.render_snap(self.game.to_snapshot(self.game.active_player))

    def _ai_step(self, _):
        if self.mode != "ai" or self.game.phase != "combat" or self.game.active_player != 1:
            return
        ai_p, hu_p = self.game.players[1], self.game.players[0]
        unk = sum(1 for k in hu_p["known"] if not k)
        idx = ai_choose_next_skill(ai_p["skills"], ai_p["hp"], ai_p["mp"], hu_p["hp"], hu_p["mp"], self.game.actions_left, self.game.round_num, self.game.max_actions, unk, self.diff)
        if idx is None:
            self.game.end_turn()
        else:
            self.game.apply_skill(idx)
            if random.random() < 0.25:
                self.game.last_emote_banner = f"{self.game.names[1]}: “{emote_txt(random.choice(EMOTES)[0], self.lang)}”"
        self._sync_local()

    def start_2p(self, *_):
        self.cleanup_net()
        self.mode = "p2"
        self.game = GameState("P1", "P2", self.lang)
        self.last_turn = -1
        self.build_arena()
        self._sync_local()

    # -------------------- 联机房主 / 加入 --------------------
    def start_host_dlg(self, *_):
        self.cleanup_net()
        self.ev_q = queue.Queue()
        self.host_name = self.nick or ("房主" if self.lang == "zh" else "Host")
        try:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("0.0.0.0", DEFAULT_PORT))
            srv.listen(MAX_ROOM_CLIENTS)
            self.srv_sock = srv
        except OSError as e:
            Popup(title="Error", content=Label(text=str(e)), size_hint=(0.6, 0.4)).open()
            return
        self.mode, self.seats, self.next_cid = "host", [0, None], 1
        self.game = GameState(self.host_name, "(等待加入)", self.lang)
        self.game.phase = "lobby"
        self.build_arena()

        def accept_loop():
            while self.srv_sock:
                try:
                    c, a = self.srv_sock.accept()
                    cid = self.next_cid
                    self.next_cid += 1
                    self.ev_q.put(("conn", cid, (c, a)))
                except Exception:
                    break

        threading.Thread(target=accept_loop, daemon=True).start()
        self._host_broadcast()
        Clock.schedule_interval(self._poll_host, 0.1)

    def _h_role(self, cid=0):
        return 0 if self.seats[0] == cid else (1 if self.seats[1] == cid else 2)

    def _host_broadcast(self):
        self.game.names[0] = self.host_name if self.seats[0] == 0 else (self.sessions[self.seats[0]].name if self.seats[0] in self.sessions else "(空位)")
        self.game.names[1] = self.host_name if self.seats[1] == 0 else (self.sessions[self.seats[1]].name if self.seats[1] in self.sessions else "(等待加入)")
        self.render_snap(self.game.to_snapshot(self._h_role(0)))
        for s in list(self.sessions.values()):
            s.send({"type": "state", "snapshot": self.game.to_snapshot(self._h_role(s.cid))})

    def _poll_host(self, _):
        if self.mode != "host":
            return False
        dirty = False
        while True:
            try:
                et, cid, pl = self.ev_q.get_nowait()
            except queue.Empty:
                break
            dirty = True
            if et == "conn":
                c, a = pl
                peer = JsonSocketPeer(c, lambda m, i=cid: self.ev_q.put(("net", i, m)), lambda i=cid: self.ev_q.put(("disc", i, None)))
                peer.cid, peer.name = cid, f"P#{cid}"
                self.sessions[cid] = peer
                if self.seats[1] is None and self.game.phase != "combat":
                    self.seats[1] = cid
            elif et == "disc":
                self.sessions.pop(cid, None)
                r = self._h_role(cid)
                if r in (0, 1):
                    self.seats[r] = None
                    if self.game.phase == "combat":
                        self.game.surrender(r)
            elif et == "net" and cid in self.sessions:
                s, r, mt = self.sessions[cid], self._h_role(cid), pl.get("type")
                if mt == "hello" and pl.get("nickname"):
                    s.name = str(pl["nickname"]).strip()[:16]
                elif mt == "emote" and pl.get("phrase"):
                    self.game.last_emote_banner = f"{s.name}: “{emote_txt(pl['phrase'], self.lang)}”"
                elif mt == "surrender" and r in (0, 1) and self.game.phase == "combat":
                    self.game.surrender(r)
                elif mt == "action" and r in (0, 1) and self.game.phase == "combat" and self.game.active_player == r:
                    v = str(pl.get("value", ""))
                    if v == "0":
                        self.game.end_turn()
                    elif v.isdigit() and 1 <= int(v) <= len(self.game.players[r]["skills"]):
                        self.game.apply_skill(int(v) - 1)
        if dirty:
            self._host_broadcast()
        return True

    def start_join_dlg(self, *_):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        inp = TextInput(hint_text="192.168.1.x", multiline=False, font_size=dp(15))
        btn = styled_btn("OK", C_HP, C_BG, 14)
        box.add_widget(inp)
        box.add_widget(btn)
        pop = Popup(title=tr("join", self.lang), content=box, size_hint=(0.6, 0.45))

        def do_conn(*_):
            ip = inp.text.strip()
            pop.dismiss()
            if not ip:
                return
            self.cleanup_net()
            self.ev_q = queue.Queue()
            try:
                sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                sock.settimeout(5.0)
                sock.connect((ip, DEFAULT_PORT))
                sock.settimeout(None)
            except OSError as e:
                Popup(title="Error", content=Label(text=str(e)), size_hint=(0.6, 0.4)).open()
                return
            self.mode = "join"
            self.build_arena()
            self.client_peer = JsonSocketPeer(sock, lambda m: self.ev_q.put(("net", m)), lambda: self.ev_q.put(("disc", None)))
            if self.nick:
                self.client_peer.send({"type": "hello", "nickname": self.nick})
            Clock.schedule_interval(self._poll_client, 0.1)

        btn.bind(on_release=do_conn)
        pop.open()

    def _poll_client(self, _):
        if self.mode != "join":
            return False
        while True:
            try:
                et, pl = self.ev_q.get_nowait()
            except queue.Empty:
                break
            if et == "disc":
                self.show_menu()
                return False
            if pl.get("type") == "state":
                self.render_snap(pl["snapshot"])
        return True


if __name__ == "__main__":
    DuelAndroidApp().run()
