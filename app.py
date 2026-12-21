"""Boljup Streamlit application; tool output is rendered, not generated."""
import streamlit as st
from agents.orchestrator import answer

st.set_page_config(page_title="Boljup", page_icon="🌐", layout="wide")
st.markdown("""<style>
.block-container{max-width:1100px;padding-top:2.5rem}
[data-testid="stChatMessage"]{border:1px solid rgba(120,130,145,.16);border-radius:16px;padding:1rem;margin-bottom:1rem}
[data-testid="stMetric"]{background:rgba(120,130,145,.07);border-radius:12px;padding:12px}
</style>""", unsafe_allow_html=True)

if "history" not in st.session_state:
    st.session_state.history = []
    st.session_state.memory = {}

st.title("Boljup")
st.caption("Weather & news intelligence · MCP · Local AI routing")

with st.sidebar:
    st.header("Boljup")
    st.caption("Supervisor → Weather / News → MCP servers")
    st.divider()
    use_model = st.toggle("Local Qwen3 routing", value=True,
                         help="Uses local Ollama to plan queries; falls back to rules if unavailable.")
    st.caption("No API keys · Read-only tools · Live public sources")
    st.subheader("Try a question")
    st.markdown("- What's the weather in Astana?\n- And tomorrow?\n- Latest AI news\n- And about Python?\n- Weather in London and AI news")
    st.divider()
    if st.button("Clear conversation", use_container_width=True):
        st.session_state.history = []
        st.session_state.memory = {}
        st.rerun()

WMO = {
    0:("Clear","Ясно"),1:("Mostly clear","Преимущественно ясно"),
    2:("Partly cloudy","Переменная облачность"),3:("Overcast","Пасмурно"),
    45:("Fog","Туман"),48:("Freezing fog","Туман с изморозью"),
    51:("Light drizzle","Слабая морось"),53:("Drizzle","Морось"),55:("Dense drizzle","Сильная морось"),
    56:("Freezing drizzle","Ледяная морось"),57:("Freezing drizzle","Ледяная морось"),
    61:("Light rain","Слабый дождь"),63:("Rain","Дождь"),65:("Heavy rain","Сильный дождь"),
    66:("Freezing rain","Ледяной дождь"),67:("Freezing rain","Ледяной дождь"),
    71:("Light snow","Слабый снег"),73:("Snow","Снег"),75:("Heavy snow","Сильный снег"),
    77:("Snow grains","Снежные зёрна"),80:("Rain showers","Ливневый дождь"),
    81:("Rain showers","Ливневый дождь"),82:("Heavy showers","Сильный ливень"),
    85:("Snow showers","Снежные заряды"),86:("Heavy snow showers","Сильные снежные заряды"),
    95:("Thunderstorm","Гроза"),96:("Thunderstorm with hail","Гроза с градом"),
    99:("Thunderstorm with hail","Гроза с градом")
}
ERRORS = {
    "city_not_found":("No matching city was found. Check its spelling or add a country.",
                      "Город не найден. Проверьте название или укажите страну."),
    "upstream_timeout":("The data source did not respond in time.","Источник данных не ответил вовремя."),
    "upstream_unavailable":("The external data source is temporarily unavailable.","Внешний источник временно недоступен."),
    "mcp_unavailable":("The MCP server could not be reached.","Не удалось подключиться к MCP-серверу."),
    "tool_timeout":("The MCP call exceeded its time limit.","Превышен таймаут вызова MCP."),
    "invalid_response":("The source returned an incomplete or invalid response.","Источник вернул неполные или некорректные данные."),
    "invalid_request":("The requested scope is not supported.","Запрос выходит за поддерживаемые параметры."),
    "tool_error":("The MCP tool reported a failure.","MCP-инструмент сообщил об ошибке."),
    "tool_not_found":("The expected MCP tool was not advertised.","Нужный MCP-инструмент не найден.")
}


def render(a):
    p, ru = a["plan"], a["language"] == "ru"
    def tr(en, r): return r if ru else en
    def unit(v, suffix): return tr("Unavailable","Нет данных") if v is None else f"{v}{suffix}"
    if a["notice"] == "router_unavailable":
        st.info(tr("Local model unavailable or too slow. Used rule-based routing.",
                   "Локальная модель недоступна или не успела ответить. Использованы правила маршрутизации."))
    if a["notice"] == "unsupported_day":
        st.warning(tr("Weather supports current conditions, today and tomorrow.",
                      "Поддерживается текущая погода, сегодня и завтра."))
    elif p["intent"] == "other":
        st.info(tr("Ask about weather or recent news.","Спросите о погоде или свежих новостях."))
    if p["intent"] in ("weather","both") and not p["city"]:
        st.info(tr("Which city? You can reply with just its name.","Какой город? Можно написать только название."))
    for r in a["results"]:
        weather = r["service"] == "weather"
        st.subheader(tr("Weather","Погода") if weather else tr("Latest news","Свежие новости"))
        if "error" in r:
            msg = ERRORS.get(r["error"],("Unable to retrieve the data.","Не удалось получить данные."))[int(ru)]
            st.warning(msg)
            continue
        d = r["data"]
        if weather:
            st.write(f"**{d['city']}, {d['country']}** · {d['daily']['time']} · {d['timezone']}")
            c, day = d["current"], d["daily"]
            code = (c or day)["weather_code"]
            st.write(WMO.get(code,(tr("Unknown conditions","Нет описания условий"),)*2)[int(ru)])
            cols = st.columns(3)
            cols[0].metric(tr("Current","Сейчас") if c else tr("Maximum","Максимум"),
                           unit(c["temperature_2m"] if c else day["temperature_2m_max"]," °C"))
            cols[1].metric(tr("Daily minimum","Минимум за день"),unit(day["temperature_2m_min"]," °C"))
            cols[2].metric(tr("Max precipitation chance","Макс. вероятность осадков"),
                           unit(day["precipitation_probability_max"],"%"))
            if c:
                st.caption(tr("Model time","Время метеомодели")+f": {c['time']} · "+
                           tr("Feels like","Ощущается как")+f" {unit(c['apparent_temperature'],' °C')} · "+
                           tr("Wind","Ветер")+f" {unit(c['wind_speed_10m'],tr(' km/h',' км/ч'))}")
            if d.get("matching_locations",0)>1:
                st.caption(tr("Several exact matches; showing the first ranked location. Add a country to narrow it down.",
                              "Найдено несколько совпадений. Показан первый результат; уточните страну при необходимости."))
            st.link_button("Open-Meteo",d["source"])
        else:
            st.caption(f"Google News RSS · {d['topic'] or tr('Top headlines','Главные заголовки')} · "+
                       tr("Retrieved (UTC)","Получено (UTC)")+f": {d['fetched_at']}")
            if not d["articles"]:
                st.info(tr("No matching articles were returned. Try another topic.",
                           "Подходящих статей не найдено. Попробуйте другую тему."))
            for idx,item in enumerate(d["articles"]):
                with st.container(border=True):
                    st.text(item["title"])
                    st.caption(" · ".join(filter(None,[item["publisher"],item["published"][:19].replace("T"," ")+" UTC" if item["published"] else tr("Date unavailable","Дата неизвестна")])))
                    if item["summary"]:
                        st.caption(tr("RSS excerpt","Выдержка RSS"))
                        st.text(item["summary"])
                    st.link_button(tr("Open article","Открыть статью"),item["url"])
            st.caption(tr("Headlines and excerpts from the feed; full articles are not retrieved or verified.",
                          "Заголовки и выдержки из RSS; полные статьи не загружаются и не проверяются."))
    successes = sum("data" in r for r in a["results"])
    failed = sum("error" in r for r in a["results"])
    if successes and failed:
        st.info(tr("Partial response: available source shown above; failed data was not fabricated.",
                   "Частичный ответ: доступные данные показаны выше, недоступные не выдумывались."))
    st.caption(f"{a['router']} · {a['seconds']:.2f} s")
    with st.expander(tr("Agent execution trace","Журнал работы агентов")):
        st.json({"router":a["router"],"plan":p,"notice":a["notice"],"elapsed_seconds":a["seconds"],
                 "calls":[{k:v for k,v in r.items() if k!="data"} | {"status":"ok" if "data" in r else "error"} for r in a["results"]]})


if not st.session_state.history:
    st.info("Ask for live weather, recent headlines, or both. Follow up without repeating the whole question.")

for q,a in st.session_state.history:
    with st.chat_message("user"):
        st.text(q)
    with st.chat_message("assistant"):
        render(a)

if q := st.chat_input("Ask about the weather or news",max_chars=500):
    if not q.strip():
        st.stop()
    with st.chat_message("user"):
        st.text(q)
    with st.chat_message("assistant"):
        with st.status("Planning your request…", expanded=True) as status:
            def progress(e):
                stage = e["stage"]
                if stage == "planning":
                    status.write("Supervisor: parsing the question and session context.")
                elif stage == "planned":
                    status.write(f"Plan ready · {e['router']} · {e['plan']['intent']}")
                    status.update(label="Executing read-only MCP tools…")
                elif stage == "tool_start":
                    status.write(f"{e['service'].title()} MCP: fetching live data.")
                elif stage == "tool_retry":
                    status.write(f"{e['service'].title()} MCP: transient failure, retrying once.")
                elif stage == "tool_done":
                    status.write(f"{e['service'].title()} MCP: {e['status']} ({e['attempts']} attempt(s)).")
            a = answer(q.strip(),st.session_state.memory,progress,use_model)
            status.update(label="Processing finished",state="complete",expanded=False)
        render(a)
    st.session_state.history.append((q,a))
    st.session_state.history = st.session_state.history[-40:]
    st.session_state.memory = a["memory"]
