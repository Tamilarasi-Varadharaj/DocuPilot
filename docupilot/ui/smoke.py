import streamlit as st

st.title("Smoke test")
if "n" not in st.session_state:
    st.session_state.n = 0
if st.button("Click me"):
    st.session_state.n += 1
st.write("Clicks:", st.session_state.n)