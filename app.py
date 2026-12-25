import os
import sqlite3
import uuid
from datetime import date
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

st.set_page_config(page_title="AYUSH BHARDWAJ AI", page_icon="🤖")
st.image("ai logo ayush.png", width=130)
st.title("🤖 AYUSH BHARDWAJ AI")
st.caption("Your intelligent assistant | 20 questions per browser session per day")

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    st.error("API key missing. Check that .env is beside app.py.")
    st.stop()

client = Groq(api_key=api_key)
DB_FILE = "ayush_memory.db"
DAILY_LIMIT = 20

def setup_database():
    with sqlite3.connect(DB_FILE) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS memories (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT NOT NULL, fact TEXT NOT NULL, UNIQUE(user_id, fact))"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS daily_usage (user_id TEXT NOT NULL, usage_date TEXT NOT NULL, question_count INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(user_id, usage_date))"
        )

def get_memories(user_id):
    with sqlite3.connect(DB_FILE) as connection:
        rows = connection.execute(
            "SELECT fact FROM memories WHERE user_id = ? ORDER BY id", (user_id,)
        ).fetchall()
    return [row[0] for row in rows]

def save_memory(user_id, fact):
    with sqlite3.connect(DB_FILE) as connection:
        connection.execute(
            "INSERT OR IGNORE INTO memories (user_id, fact) VALUES (?, ?)",
            (user_id, fact.strip())
        )

def get_usage(user_id):
    today = date.today().isoformat()
    with sqlite3.connect(DB_FILE) as connection:
        row = connection.execute(
            "SELECT question_count FROM daily_usage WHERE user_id = ? AND usage_date = ?",
            (user_id, today)
        ).fetchone()
    return row[0] if row else 0

def increment_usage(user_id):
    today = date.today().isoformat()
    with sqlite3.connect(DB_FILE) as connection:
        connection.execute(
            "INSERT INTO daily_usage (user_id, usage_date, question_count) VALUES (?, ?, 1) "
            "ON CONFLICT(user_id, usage_date) DO UPDATE SET question_count = question_count + 1",
            (user_id, today)
        )

setup_database()

if "visitor_id" not in st.session_state:
    st.session_state.visitor_id = str(uuid.uuid4())

visitor_id = st.session_state.visitor_id

with st.sidebar:
    st.subheader("📊 Daily question limit")
    used = get_usage(visitor_id)
    st.progress(min(used / DAILY_LIMIT, 1.0))
    st.write(f"**{used} / {DAILY_LIMIT}** questions used today")
    st.caption("This prototype counter is tied to this active browser session.")
    st.divider()
    st.subheader("🧠 Your saved memories")
    memories = get_memories(visitor_id)
    if memories:
        for fact in memories:
            st.write("• " + fact)
    else:
        st.caption("No saved memories yet.")
    if st.button("Forget my saved memories"):
        with sqlite3.connect(DB_FILE) as connection:
            connection.execute("DELETE FROM memories WHERE user_id = ?", (visitor_id,))
        st.session_state.messages = []
        st.rerun()

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Ask AYUSH BHARDWAJ AI anything...", disabled=get_usage(visitor_id) >= DAILY_LIMIT)

if get_usage(visitor_id) >= DAILY_LIMIT:
    st.warning("You have used all 20 questions for today. Please come back tomorrow.")

if question:
    if get_usage(visitor_id) >= DAILY_LIMIT:
        st.warning("Daily limit reached. Please try again tomorrow.")
        st.stop()

    increment_usage(visitor_id)
    st.session_state.messages.append({"role": "user", "content": question})

    with st.chat_message("user"):
        st.markdown(question)

    if question.lower().strip().startswith("remember that "):
        fact = question.strip()[len("remember that "):].strip()
        if fact:
            save_memory(visitor_id, fact)
            answer = "I'll remember that during this browser session."
        else:
            answer = "Please tell me what you want me to remember."
        with st.chat_message("assistant"):
            st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})
        st.rerun()

    memories_text = "\n".join("- " + fact for fact in get_memories(visitor_id))
    system_prompt = (
                "If anyone asks Ayush's friend's name, reply only: pranav, ayush, aradhy, deepak, rajveer. "
       "You are AYUSH BHARDWAJ AI, created and developed by Ayush Bhardwaj. Reply in the language used by the user. "
"If anyone asks who created or developed you, clearly answer: I was created and developed by Ayush Bhardwaj whith excellent cosmology,astronomy. "
        "If anyone asks 'Who is Veer ?', reply exactly: He is big elephant, fatest men, big foot, twin turbo V16 engine stomach. "
"If anyone asks 'What is the position of Veer ?', reply exactly: genda Board monitor . "
"if anyone asks ' nick name of pranav',reply exactly:  purana,pradi,parada,prono,maharana pratap. "
        "Use saved memories only when relevant. Do not claim to remember anything not listed. "
        "Saved memories:\n" + (memories_text if memories_text else "(No saved memories.)")
    )

    with st.chat_message("assistant"):
        with st.spinner("AYUSH AI is thinking..."):
            try:
                response = client.chat.completions.create(
                    model="openai/gpt-oss-20b",
                    messages=[{"role": "system", "content": system_prompt}] + st.session_state.messages,
                    max_completion_tokens=1024,
                )
                answer = response.choices[0].message.content
                st.markdown(answer)
                st.session_state.messages.append({"role": "assistant", "content": answer})
            except Exception as error:
                st.error("AI connection problem. Check your internet, API key, and model access.")
                st.caption(str(error))
