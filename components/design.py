from base64 import b64encode
import re
import streamlit as st


def artwork(markup):
    # Streamlit sanitizes inline SVG elements. Embed only our static illustrations.
    def embed(match):
        svg = match.group().replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ')
        data = b64encode(svg.encode()).decode()
        return f'<img alt="" src="data:image/svg+xml;base64,{data}">'
    st.html(re.sub(r"<svg .*?</svg>", embed, markup, flags=re.S))


def style():
    st.html("""
    <style>
    :root {--mint:#76ddbe;--line:#303749}
    .stApp {background:radial-gradient(ellipse at 65% 0%,#17232b 0%,transparent 44%),#10131b}
    [data-testid="stHeader"] {background:transparent}
    [data-testid="stMainBlockContainer"],[data-testid="stBottomBlockContainer"] {
      max-width:960px; padding-inline:clamp(1rem,4vw,4rem)}
    [data-testid="stMainBlockContainer"] {padding-top:3.7rem;padding-bottom:6rem}
    [data-testid="stSidebar"] {background:#151a24;border-right:1px solid #272f3e}
    [data-testid="stSidebarUserContent"] {padding-top:0}
    [data-testid="stSidebar"] button p {text-align:left;overflow-wrap:anywhere}
    [data-testid="stSidebar"] [data-testid="stBaseButton-tertiary"] {justify-content:flex-start}
    [data-testid="stChatMessage"] {padding:1rem;border-radius:1rem;background:#181e29}
    [data-testid="stChatInput"] {border-radius:1.1rem;border:1px solid #394456;padding:.4rem}
    [data-testid="stFileUploaderDropzone"] {border:1px dashed #506477;background:#1b2430;padding:1.4rem}
    [data-testid="stFileUploaderDropzone"] button {white-space:nowrap}
    [data-testid="stText"] {overflow-wrap:anywhere}
    h1,h2,h3 {letter-spacing:-.035em}
    .brand {display:flex;align-items:center;gap:.7rem;font-size:1.35rem;font-weight:700;letter-spacing:-.05em;margin-bottom:.5rem}
    .brand img {width:37px;border-radius:12px;background:var(--mint);padding:7px}
    .eyebrow {color:var(--mint);font-size:.72rem;font-weight:650;letter-spacing:.16em;text-transform:uppercase}
    .welcome {display:flex;align-items:center;gap:1rem;padding:2.4rem 0 1rem}
    .welcome h1 {font-size:clamp(2rem,4.2vw,3.35rem);line-height:1.08;margin:0;padding:.75rem 0;letter-spacing:-.045em}
    .welcome p {color:#acb7c9;line-height:1.6;margin:0;max-width:30rem}
    .welcome img {width:30%;max-width:220px;flex-shrink:0;margin-left:auto}
    .question {margin:1rem 0 .4rem auto;padding:.85rem 1.1rem;background:#213b3b;
      width:fit-content;max-width:90%;border-radius:1.2rem 1.2rem .3rem 1.2rem;
      white-space:pre-wrap;overflow-wrap:anywhere}
    @media(max-width:640px){
      .welcome {padding:1rem 0 .4rem;gap:0}
      .welcome img {display:none}
      [data-testid="stMainBlockContainer"] {padding-top:3.7rem}
      [data-testid="stFileUploaderDropzone"] {padding:.8rem;flex-wrap:wrap}
      [data-testid="stChatMessage"] {padding:.7rem}
      [data-testid="stSegmentedControl"] button {padding-inline:.25rem}
      [data-testid="stSegmentedControl"] button p {font-size:.82rem}
    }
    </style>""")


def brand():
    artwork("""<div class="brand"><svg viewBox="0 0 24 24" fill="none" stroke="#0d2927"
    stroke-width="2" stroke-linejoin="round"><path d="M2 4q6-1 10 3 4-4 10-3v15q-6-1-10 2-4-3-10-2zM12 7v14"/></svg>desky.</div>""")


def welcome(ready):
    title = "Ask your notes" if ready else "Bring your notes<br>to life"
    hint = ("Choose a PDF or search the whole library. Open a cited passage to check the answer."
            if ready else "Add a textbook, lecture notes or a question bank. Ask a question and trace the answer back to the page.")
    artwork(f"""<div class="welcome"><div><div class="eyebrow">Local PDF assistant</div>
      <h1>{title}<span style="color:#76ddbe">.</span></h1><p>{hint}</p></div>
      <svg viewBox="0 0 220 180" fill="none" aria-hidden="true">
      <circle cx="111" cy="90" r="76" fill="#1d3539"/>
      <circle cx="111" cy="90" r="87" stroke="#325356" stroke-dasharray="3 8"/>
      <g transform="rotate(-9 110 90)" stroke-linejoin="round">
      <path fill="#439786" d="M22 56Q67 38 110 67Q154 38 199 56V152Q152 136 110 160Q67 136 22 152Z"/>
      <path fill="#d6f6ec" d="M30 45Q71 34 110 61V149Q70 124 30 140Z"/>
      <path fill="#95d8c6" d="M190 45Q149 34 110 61V149Q150 124 190 140Z"/>
      <path stroke="#55988d" stroke-width="4" stroke-linecap="round" d="M47 66q22-3 44 9M47 81q22-3 44 9M47 96q22-3 35 5M130 85q21-11 43-10M130 100q21-11 43-10M130 115q13-7 26-9"/>
      <path fill="#f7bc78" d="M147 42l17-2v34l-9-5-8 8z"/></g>
      <path fill="#8ff4d8" d="M69 3q2 19 19 20-17 2-19 20-2-18-19-20Q67 22 69 3M192 16q1 12 12 13-11 1-12 13-1-12-12-13 11-1 12-13"/>
      </svg></div>""")
