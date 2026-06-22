import streamlit as st
from datetime import datetime, timedelta
import pytz
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

JAPAN_TZ = pytz.timezone("Asia/Tokyo")

MEMBERS = {
    "髙木菜々子": "nanako19990305@gmail.com",
    "原田さくら":  "sakura120204@gmail.com",
    "久保田翼":   "rasberry0827@gmail.com",
    "中垣早智":   "gakky.3228@gmail.com",
}

DAY_JP = ["月", "火", "水", "木", "金", "土", "日"]


def get_service():
    """Streamlit secrets から OAuth 認証情報を読み込み Calendar サービスを返す。"""
    try:
        c = st.secrets["google_credentials"]
        creds = Credentials(
            token=c["token"],
            refresh_token=c["refresh_token"],
            token_uri=c["token_uri"],
            client_id=c["client_id"],
            client_secret=c["client_secret"],
            scopes=["https://www.googleapis.com/auth/calendar.readonly"],
        )
        if creds.expired and creds.refresh_token:
            creds.refresh(Request())
        return build("calendar", "v3", credentials=creds)
    except Exception as e:
        st.error(f"Google 認証エラー: {e}\n\n`setup_credentials.py` を実行して secrets を設定してください。")
        return None


def fetch_busy(service, time_min: datetime, time_max: datetime) -> list[tuple]:
    """全メンバーのバスタイム一覧を返す。"""
    body = {
        "timeMin": time_min.isoformat(),
        "timeMax": time_max.isoformat(),
        "timeZone": "Asia/Tokyo",
        "items": [{"id": email} for email in MEMBERS.values()],
    }
    result = service.freebusy().query(body=body).execute()
    busy = []
    for email in MEMBERS.values():
        for period in result["calendars"].get(email, {}).get("busy", []):
            s = datetime.fromisoformat(period["start"].replace("Z", "+00:00")).astimezone(JAPAN_TZ)
            e = datetime.fromisoformat(period["end"].replace("Z", "+00:00")).astimezone(JAPAN_TZ)
            busy.append((s, e))
    busy.sort(key=lambda x: x[0])
    return busy


def find_free_slots(
    preferred_weekdays: list[int],
    start_hour: int,
    end_hour: int,
    weeks_ahead: int = 3,
    duration_hours: int = 2,
    max_results: int = 10,
) -> list[tuple]:
    service = get_service()
    if not service:
        return []

    now = datetime.now(JAPAN_TZ)
    search_end = now + timedelta(weeks=weeks_ahead)
    busy = fetch_busy(service, now, search_end)

    free_slots = []
    current = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)

    while current < search_end and len(free_slots) < max_results:
        # 希望曜日外 → 翌日の開始時刻へ
        if current.weekday() not in preferred_weekdays:
            current = (current + timedelta(days=1)).replace(
                hour=start_hour, minute=0, second=0, microsecond=0
            )
            continue

        # 開始時刻より前 → 開始時刻へ
        if current.hour < start_hour:
            current = current.replace(hour=start_hour, minute=0, second=0, microsecond=0)
            continue

        # 終了時刻までに 2 時間入らない → 翌日へ
        if current.hour + duration_hours > end_hour:
            current = (current + timedelta(days=1)).replace(
                hour=start_hour, minute=0, second=0, microsecond=0
            )
            continue

        slot_end = current + timedelta(hours=duration_hours)

        # バスタイムとの衝突チェック
        conflict_end = None
        for bs, be in busy:
            if bs < slot_end and be > current:
                conflict_end = be
                break

        if conflict_end is None:
            free_slots.append((current, slot_end))
            current += timedelta(hours=1)
        else:
            # 衝突した予定の終了時刻の次の整時へジャンプ
            next_start = conflict_end.replace(minute=0, second=0, microsecond=0)
            if conflict_end.minute > 0:
                next_start += timedelta(hours=1)
            current = next_start

    return free_slots


# ─── UI ───────────────────────────────────────────────────────────────────────

st.set_page_config(page_title="空き時間ファインダー", page_icon="📅", layout="centered")
st.title("📅 空き時間ファインダー")
st.caption("全員の 2 時間空きをピックアップします：" + "　".join(MEMBERS.keys()))
st.divider()

with st.form("search_form"):
    st.markdown("#### 希望する曜日")
    day_cols = st.columns(7)
    selected_days = [
        i
        for i, (col, label) in enumerate(zip(day_cols, DAY_JP))
        if col.checkbox(label, value=(i < 5), key=f"d{i}")
    ]

    st.markdown("#### 希望する時間帯・検索期間")
    c1, c2, c3 = st.columns(3)
    start_h = c1.number_input("開始（時）", min_value=6, max_value=21, value=9, step=1)
    end_h   = c2.number_input("終了（時）", min_value=8, max_value=23, value=21, step=1)
    weeks   = c3.number_input("何週間先まで", min_value=1, max_value=8, value=3, step=1)

    submitted = st.form_submit_button(
        "🔍　空き時間を探す", type="primary", use_container_width=True
    )

if submitted:
    if not selected_days:
        st.warning("曜日を 1 つ以上選択してください。")
    elif int(end_h) - int(start_h) < 2:
        st.warning("終了時刻は開始時刻の 2 時間以上後にしてください。")
    else:
        with st.spinner("カレンダーを確認中…"):
            slots = find_free_slots(
                preferred_weekdays=selected_days,
                start_hour=int(start_h),
                end_hour=int(end_h),
                weeks_ahead=int(weeks),
            )

        if not slots:
            st.info("条件に合う空き時間が見つかりませんでした。週数を増やすか時間帯を広げてみてください。")
        else:
            st.success(f"✅  {len(slots)} 件の空き時間が見つかりました")
            st.markdown("---")
            for i, (s, e) in enumerate(slots):
                d = DAY_JP[s.weekday()]
                label = f"{s.strftime('%Y/%m/%d')}（{d}）{s.strftime('%H:%M')} 〜 {e.strftime('%H:%M')}"
                if i == 0:
                    st.success(f"🎯  **最短候補**　{label}")
                else:
                    st.write(f"📌　{label}")
