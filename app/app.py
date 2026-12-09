"""
واجهة المساعد المصرفي (Streamlit) — تشتغل على الجهاز مع Ollama.

تشغيل:
  ollama create bank-assistant -f deploy/Modelfile
  streamlit run app/app.py

اللوحة الجانبية تعرض قرار النموذج كما هو (JSON)، وأي تصحيح من طبقة النظام، والأدوات المنفّذة.
"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import streamlit as st
from src.agent.agent import BankAgent
from src.model_backends import ollama_backend

MODEL = os.environ.get("OLLAMA_MODEL", "bank-assistant")
HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")

st.set_page_config(page_title="المساعد المصرفي", page_icon="🏦", layout="wide")
st.markdown("""<style>
  .stApp, .stChatMessage, .stMarkdown, .stTextInput, textarea, p, h1, h2, h3, li { direction: rtl; text-align: right; }
  code, pre { direction: ltr; text-align: left; }
</style>""", unsafe_allow_html=True)

if "agent" not in st.session_state:
    st.session_state.agent = BankAgent(ollama_backend(MODEL, HOST))
    st.session_state.chat = []
agent: BankAgent = st.session_state.agent

with st.sidebar:
    st.header("ما يحدث خلف الكواليس")
    if st.button("محادثة جديدة"):
        st.session_state.clear(); st.rerun()
    st.caption(f"النموذج: {MODEL} (Ollama)")
    acc = agent.bank.state["accounts"]
    st.metric("رصيد الحساب الجاري", f"{acc['current']:,.2f} ريال")
    if agent.pending:
        st.warning("تحويل ينتظر التأكيد")
        st.json(agent.pending["arguments"])
    if agent.log:
        last = agent.log[-1]
        st.subheader("آخر قرار من النموذج")
        st.code(last["raw"] or "(النظام تعامل مع الرد بدون النموذج)", language="json")
        if last["override"]:
            st.subheader("تصحيح طبقة النظام")
            st.json(last["override"]["to"])
    if agent.executed:
        st.subheader("الأدوات المنفّذة")
        st.json(agent.executed)

st.title("🏦 المساعد المصرفي")
for role, text in st.session_state.chat:
    with st.chat_message(role):
        st.markdown(text)

if msg := st.chat_input("اكتب رسالتك..."):
    st.session_state.chat.append(("user", msg))
    try:
        with st.spinner("..."):
            reply = agent.handle(msg)["reply"]
    except Exception as e:
        reply = f"تعذر الاتصال بالنموذج ({e}). تأكد إن Ollama شغال."
    st.session_state.chat.append(("assistant", reply))
    st.rerun()
