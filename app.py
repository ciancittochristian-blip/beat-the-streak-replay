
import pandas as pd
import streamlit as st
from pathlib import Path

st.set_page_config(page_title="Beat the Streak Replay", page_icon="⚾", layout="centered")

DATA_DIR = Path(__file__).parent / "data"

@st.cache_data
def load_season_file(file_path: str) -> pd.DataFrame:
    df = pd.read_csv(file_path, low_memory=False)
    df["date"] = pd.to_datetime(df["date"])
    return df

def format_stat(value, decimals=3):
    return "--" if pd.isna(value) else f"{float(value):.{decimals}f}"

def reset_pick():
    st.session_state.picked_player = None
    st.session_state.pick_result = None
    st.session_state.reveal_others = False

for key, value in {
    "current_streak": 0,
    "longest_streak": 0,
    "games": 0,
    "hits": 0,
    "misses": 0,
    "picked_player": None,
    "pick_result": None,
    "reveal_others": False,
    "selection_key": None,
}.items():
    if key not in st.session_state:
        st.session_state[key] = value

st.title("⚾ Beat the Streak Replay")

season_files = {
    f.stem.replace("_pregame", ""): f
    for f in sorted(DATA_DIR.glob("*_pregame.csv"))
}

if not season_files:
    st.error("Add files such as `2022_pregame.csv` to the `data` folder.")
    st.stop()

season = st.selectbox("Season", list(season_files.keys()))
df = load_season_file(str(season_files[season]))

dates = sorted(df["date"].dropna().unique())
selected_date = st.selectbox(
    "Date",
    dates,
    format_func=lambda d: pd.Timestamp(d).strftime("%B %d, %Y"),
)

today = df[df["date"] == pd.Timestamp(selected_date)].copy()
games = today[["gid", "team", "opp", "site", "vishome"]].drop_duplicates()
games = games[games["vishome"] == "h"].sort_values("gid").reset_index(drop=True)

game_index = st.selectbox(
    "Game",
    range(len(games)),
    format_func=lambda i: f"{games.iloc[i]['opp']} @ {games.iloc[i]['team']}",
)

selected_game = games.iloc[game_index]
away_team = selected_game["opp"]
home_team = selected_game["team"]

offense_team = st.radio("Offense to view", [away_team, home_team], horizontal=True)

selection_key = (season, str(selected_date), selected_game["gid"], offense_team)
if st.session_state.selection_key != selection_key:
    st.session_state.selection_key = selection_key
    reset_pick()

game_rows = df[
    (df["gid"] == selected_game["gid"])
    & (df["team"] == offense_team)
].copy()

game_rows["b_lp"] = pd.to_numeric(game_rows["b_lp"], errors="coerce")
game_rows["b_seq"] = pd.to_numeric(game_rows["b_seq"], errors="coerce")

hitters = (
    game_rows[game_rows["b_seq"] == 1]
    .sort_values("b_lp")
    .head(3)
    .reset_index(drop=True)
)

if len(hitters) < 3:
    st.warning("Fewer than three starting hitters were found.")
    st.stop()

pitcher = hitters.iloc[0]

st.subheader(f"{away_team} @ {home_team}")
st.caption(f"Ballpark: {selected_game['site']} · Offense: {offense_team}")
st.markdown(
    f"**Opposing starter:** {pitcher['pitcher_name']} ({pitcher['pitcher_hand']})  \n"
    f"ERA: {format_stat(pitcher['pitcher_era_before'], 2)} · "
    f"BAA: {format_stat(pitcher['pitcher_baa_before'])}"
)

st.divider()
st.subheader("Top 3 hitters")

for index, hitter in hitters.iterrows():
    with st.container(border=True):
        st.markdown(f"### {index + 1}. {hitter['player_name']}")
        c1, c2 = st.columns(2)
        with c1:
            st.metric("Season BA", format_stat(hitter["season_ba_before"]))
            st.metric("Last 7-Day BA", format_stat(hitter["last_7_day_ba_before"]))
        with c2:
            st.metric("Season Hit %", format_stat(hitter["season_hit_pct_before"]))
            streak = hitter["hit_streak_before"]
            st.metric("Hit Streak", "0" if pd.isna(streak) else int(streak))

        if st.button(
            f"Pick {hitter['player_name']}",
            key=f"pick_{selection_key}_{index}",
            use_container_width=True,
            disabled=st.session_state.picked_player is not None,
        ):
            hits = int(hitter["b_h"])
            at_bats = int(hitter["b_ab"])
            st.session_state.games += 1
            if hits > 0:
                st.session_state.hits += 1
                st.session_state.current_streak += 1
                st.session_state.longest_streak = max(
                    st.session_state.longest_streak,
                    st.session_state.current_streak,
                )
                outcome = "HIT"
            else:
                st.session_state.misses += 1
                st.session_state.current_streak = 0
                outcome = "MISS"
            st.session_state.picked_player = hitter["player_name"]
            st.session_state.pick_result = {
                "hits": hits,
                "at_bats": at_bats,
                "outcome": outcome,
            }
            st.rerun()

if st.session_state.pick_result:
    result = st.session_state.pick_result
    st.divider()
    st.subheader("Your pick")
    st.write(f"**{st.session_state.picked_player}**")
    st.write(f"{result['hits']}-for-{result['at_bats']} — **{result['outcome']}**")

    if not st.session_state.reveal_others:
        if st.button("Reveal the other two hitters", use_container_width=True):
            st.session_state.reveal_others = True
            st.rerun()
    else:
        st.subheader("Other hitters")
        for _, hitter in hitters.iterrows():
            if hitter["player_name"] == st.session_state.picked_player:
                continue
            hits = int(hitter["b_h"])
            at_bats = int(hitter["b_ab"])
            outcome = "HIT" if hits > 0 else "MISS"
            st.write(f"**{hitter['player_name']}** — {hits}-for-{at_bats} — {outcome}")

    if st.button("Clear result", use_container_width=True):
        reset_pick()
        st.rerun()

st.divider()
st.subheader("Replay stats")

games_picked = st.session_state.games
hit_pct = (st.session_state.hits / games_picked * 100) if games_picked else 0.0

c1, c2 = st.columns(2)
with c1:
    st.metric("Current streak", st.session_state.current_streak)
    st.metric("Games picked", games_picked)
    st.metric("Hits", st.session_state.hits)
with c2:
    st.metric("Longest streak", st.session_state.longest_streak)
    st.metric("Hit percentage", f"{hit_pct:.1f}%")
    st.metric("Misses", st.session_state.misses)

if st.button("Reset replay stats", use_container_width=True):
    for key in ["current_streak", "longest_streak", "games", "hits", "misses"]:
        st.session_state[key] = 0
    reset_pick()
    st.rerun()
