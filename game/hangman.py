"""Candlelight Hangman, played by visitors through GitHub issues.

`python game/hangman.py render` redraws the board in README.md.
With no arguments it applies one move from ISSUE_TITLE / ISSUE_USER and writes
the answer for the player to REPLY_FILE (used by .github/workflows/hangman.yml).
"""
import base64
import json
import os
import random
import re
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "game" / "state.json"
README = ROOT / "README.md"
REPO = os.environ.get("GITHUB_REPOSITORY", "raveena029/raveena029")
START, END = "<!-- HANGMAN:START -->", "<!-- HANGMAN:END -->"
LIVES = 6
ISSUE_BODY = "Just+press+the+green+button+to+cast+your+letter.+No+need+to+change+anything."
WORDS = {
    "a spell": ["ALOHOMORA", "EXPELLIARMUS", "RIDDIKULUS", "OBLIVIATE", "PROTEGO", "STUPEFY"],
    "a creature": ["HIPPOGRIFF", "NIFFLER", "THESTRAL", "BASILISK", "DEMENTOR"],
    "a magical object": ["PORTKEY", "REMEMBRALL", "BLUDGER", "HORCRUX"],
    "somewhere to visit": ["HOGSMEADE", "OLLIVANDERS", "HONEYDUKES"],
    "from the Hogwarts menu": ["BUTTERBEER", "TREACLE", "PUMPKIN"],
}
HINTS = {word: hint for hint, words in WORDS.items() for word in words}


def encode(word):
    # Only stops the answer being spoiled by a casual glance at state.json.
    return base64.b64encode(word.encode()).decode()


def decode(token):
    return base64.b64decode(token).decode()


def new_round(state):
    previous = decode(state["word"]) if state.get("word") else None
    word = random.choice([w for w in HINTS if w != previous])
    state.update(word=encode(word), guessed=[], wrong=0, round=state.get("round", 0) + 1)


def load():
    if STATE.exists():
        return json.loads(STATE.read_text(encoding="utf-8"))
    state = {"won": 0, "lost": 0, "news": ""}
    new_round(state)
    return state


def profile_link(user):
    return f'<a href="https://github.com/{user}">@{user}</a>'


def apply(state, letter, user):
    """Plays one letter and returns the reply to post on the issue."""
    word = decode(state["word"])
    if letter in state["guessed"]:
        return f"🔁 **{letter}** has already been cast this round. Try another letter."
    state["guessed"].append(letter)

    if letter in word:
        if set(word) <= set(state["guessed"]):
            state["won"] += 1
            state["news"] = f"🏆 {profile_link(user)} finished <b>{word}</b>. A new round has begun."
            new_round(state)
            return f"🏆 Brilliant, @{user}! You completed **{word}**. Ten points to your house."
        state["news"] = f"✨ {profile_link(user)} cast <b>{letter}</b> and it landed."
        return f"✨ Nice casting, @{user}! **{letter}** is in the word."

    state["wrong"] += 1
    left = LIVES - state["wrong"]
    if left == 0:
        state["lost"] += 1
        state["news"] = f"🌑 The last candle went out. The word was <b>{word}</b>."
        new_round(state)
        return f"🌑 The last candle went out. The word was **{word}**. A new round has begun."
    state["news"] = f"🕯️ {profile_link(user)} cast <b>{letter}</b> and a candle went out."
    return f"🕯️ A candle goes out: there is no **{letter}**. {left} to go."


def picture(src, width, alt):
    # GitHub turns a bare <img> into a link to the image file. An <a> with no href
    # (plus <picture>) is not clickable and stops that.
    return f'<a name="art"><picture><img src="assets/{src}" width="{width}" alt="{alt}"></picture></a>'


def render(state):
    word = decode(state["word"])
    # Percentage widths keep the longest word on one line, even on a phone.
    tiles = "".join(
        picture(f"tile-{c.lower()}.svg", "7%", c) if c in state["guessed"]
        else picture("tile-blank.svg", "7%", "_")
        for c in word)
    keys = []
    for letter in string.ascii_uppercase:
        if letter in state["guessed"]:
            keys.append(f"<del>{letter}</del>")
        else:
            url = f"https://github.com/{REPO}/issues/new?title=spell%7C{letter}&body={ISSUE_BODY}"
            keys.append(f'<a href="{url}"><b>{letter}</b></a>')
    rows = "<br/><br/>".join("&nbsp;&nbsp;&nbsp;".join(keys[i:i + 13]) for i in (0, 13))
    left = LIVES - state["wrong"]
    candles = picture(f"candles-{state['wrong']}.svg", "100%", f"{left} of {LIVES} candles still lit")
    lines = [
        f'<p align="center">{candles}</p>',
        f'<p align="center">{tiles}</p>',
        f'<p align="center">Hint: it’s <b>{HINTS[word]}</b> · Round {state["round"]} · Won {state["won"]} · Lost {state["lost"]}</p>',
        f'<p align="center">{rows}</p>',
    ]
    if state["news"]:
        lines.append(f'<p align="center"><sub>{state["news"]}</sub></p>')
    return "\n".join(lines)


def save(state):
    STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    block = f"{START}\n{render(state)}\n{END}"
    text, count = re.subn(f"{START}.*?{END}", lambda _: block, README.read_text(encoding="utf-8"), flags=re.S)
    if count != 1:
        raise SystemExit("README.md must contain exactly one pair of hangman markers")
    README.write_text(text, encoding="utf-8", newline="\n")


def main():
    state = load()
    if sys.argv[1:] != ["render"]:
        # Both values come from whoever opened the issue, so validate before use.
        user = os.environ.get("ISSUE_USER", "")
        if not re.fullmatch(r"[A-Za-z0-9-]{1,39}", user):
            user = "ghost"
        move = re.fullmatch(r"spell\|([A-Za-z])", os.environ.get("ISSUE_TITLE", "").strip())
        if move:
            reply = apply(state, move[1].upper(), user)
        else:
            reply = "🤔 That isn’t a spell I know. Use one of the letter links on the profile."
        Path(os.environ["REPLY_FILE"]).write_text(reply + "\n", encoding="utf-8")
    save(state)


if __name__ == "__main__":
    main()
