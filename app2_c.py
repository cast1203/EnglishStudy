import streamlit as st
import google.generativeai as genai
import json

# ─── 페이지 설정 ───
st.set_page_config(
    page_title="English Grammar Lab",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── 커스텀 CSS ───
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Noto+Sans+KR:wght@300;400;500;700&family=JetBrains+Mono:wght@400;500&display=swap');

    .stApp {
        font-family: 'Noto Sans KR', sans-serif;
    }

    .main-header {
        text-align: center;
        padding: 1.5rem 0 1rem;
        border-bottom: 2px solid #e8e8e8;
        margin-bottom: 2rem;
    }
    .main-header h1 {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1a1a2e;
        margin-bottom: 0.3rem;
    }
    .main-header p {
        color: #666;
        font-size: 1rem;
    }

    .grammar-card {
        background: #f8f9fa;
        border-left: 4px solid #4361ee;
        border-radius: 8px;
        padding: 1.2rem 1.5rem;
        margin: 0.8rem 0;
    }

    .correct-box {
        background: #e8f5e9;
        border-left: 4px solid #43a047;
        border-radius: 8px;
        padding: 1rem 1.2rem;
        margin: 0.5rem 0;
    }
    .incorrect-box {
        background: #fce4ec;
        border-left: 4px solid #e53935;
        border-radius: 8px;
        padding: 1rem 1.2rem;
        margin: 0.5rem 0;
    }

    .tip-box {
        background: #fff8e1;
        border-left: 4px solid #ffb300;
        border-radius: 8px;
        padding: 1rem 1.2rem;
        margin: 0.8rem 0;
    }

    div[data-testid="stSidebar"] {
        background: #f0f2f6;
    }

    .stButton > button {
        border-radius: 8px;
        font-weight: 500;
        padding: 0.5rem 1.5rem;
    }

    code, .stCode {
        font-family: 'JetBrains Mono', monospace !important;
    }
</style>
""", unsafe_allow_html=True)

# ─── 세션 스테이트 초기화 ───
if "messages" not in st.session_state:
    st.session_state.messages = []
if "quiz_data" not in st.session_state:
    st.session_state.quiz_data = None
if "quiz_answered" not in st.session_state:
    st.session_state.quiz_answered = False
if "model" not in st.session_state:
    st.session_state.model = None

# ─── 사이드바: API 키 & 설정 ───
with st.sidebar:
    st.markdown("## ⚙️ 설정")

    api_key = st.text_input(
        "🔑 Google Gemini API Key",
        type="password",
        placeholder="AIzaSy... 형태의 키를 입력하세요",
        help="Google AI Studio(https://aistudio.google.com)에서 API 키를 발급받으세요.",
    )

    if api_key:
        try:
            genai.configure(api_key=api_key)
            st.session_state.model = genai.GenerativeModel("gemini-3-flash-preview")
            st.success("✅ API 연결 완료!")
        except Exception as e:
            st.error(f"❌ API 연결 실패: {e}")
            st.session_state.model = None
    else:
        st.info("👆 API 키를 입력하면 시작할 수 있습니다.")

    st.markdown("---")

    st.markdown("## 📚 학습 모드")
    mode = st.radio(
        "원하는 학습 모드를 선택하세요:",
        [
            "💬 자유 질문",
            "📖 문법 설명",
            "✏️ 문장 교정",
            "🧩 퀴즈",
            "🔄 영작 연습",
        ],
        label_visibility="collapsed",
    )

    st.markdown("---")

    level = st.select_slider(
        "🎯 난이도",
        options=["Beginner", "Intermediate", "Advanced"],
        value="Intermediate",
    )

    st.markdown("---")
    st.markdown(
        """
        <div style="text-align:center; color:#999; font-size:0.8rem;">
            Powered by <strong>Gemini 3 Flash Preview</strong><br>
            Built with Streamlit
        </div>
        """,
        unsafe_allow_html=True,
    )


# ─── 시스템 프롬프트 ───
def get_system_prompt(mode: str, level: str) -> str:
    base = f"""You are an expert English grammar tutor helping a Korean speaker learn English.
The student's level is: {level}.
Always respond in a mix of Korean (for explanations) and English (for examples).
Use clear formatting with examples. Be encouraging and supportive.
When showing grammar rules, always include:
1. 규칙 설명 (한국어)
2. 올바른 예문 (영어 + 한국어 해석)
3. 흔한 실수 예시
4. 연습 팁
"""

    mode_prompts = {
        "💬 자유 질문": base + "\nAnswer any English grammar question the student asks. Be thorough but concise.",
        "📖 문법 설명": base + "\nExplain the requested grammar topic in detail with multiple examples and common mistakes Korean speakers make.",
        "✏️ 문장 교정": base + """
When the student provides a sentence:
1. 원문을 보여주세요
2. 교정된 문장을 보여주세요
3. 각 수정 사항에 대해 왜 틀렸는지 설명하세요
4. 관련 문법 규칙을 설명하세요
5. 비슷한 올바른 예문 2-3개를 추가로 제시하세요
Format corrections clearly with ❌ for errors and ✅ for corrections.""",
        "🧩 퀴즈": base + """
Create an English grammar quiz question appropriate for the student's level.
You MUST respond in this exact JSON format and nothing else:
{
    "question": "The quiz question text",
    "options": ["A) option1", "B) option2", "C) option3", "D) option4"],
    "correct": 0,
    "explanation": "Detailed explanation in Korean with English examples"
}
The "correct" field must be the index (0-3) of the correct option.
Make questions about common grammar topics Korean speakers struggle with.""",
        "🔄 영작 연습": base + """
Give the student a Korean sentence and ask them to translate it to English.
If they provide a translation, evaluate it:
1. 자연스러움 점수 (1-10)
2. 문법 정확도 점수 (1-10)
3. 모범 답안 제시
4. 학생 답안과 모범 답안 비교 분석
5. 개선 포인트 설명
If they haven't provided a translation yet, give them a new Korean sentence to translate.""",
    }
    return mode_prompts.get(mode, base)


# ─── Gemini 호출 ───
def call_gemini(prompt: str, mode: str, level: str) -> str:
    if not st.session_state.model:
        return "⚠️ API 키를 먼저 입력해주세요."
    try:
        system = get_system_prompt(mode, level)
        # 대화 히스토리 구성
        history_text = ""
        for msg in st.session_state.messages[-10:]:  # 최근 10개 메시지만
            role = "Student" if msg["role"] == "user" else "Tutor"
            history_text += f"{role}: {msg['content']}\n"

        full_prompt = f"{system}\n\n--- Conversation History ---\n{history_text}\nStudent: {prompt}\nTutor:"

        response = st.session_state.model.generate_content(full_prompt)
        return response.text
    except Exception as e:
        return f"⚠️ 오류가 발생했습니다: {e}"


# ─── 메인 UI ───
st.markdown(
    """
    <div class="main-header">
        <h1>📝 English Grammar Lab</h1>
        <p>AI 기반 영문법 학습 도우미 — Gemini 3 Flash Preview</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# 모드별 안내 메시지
mode_guides = {
    "💬 자유 질문": "영문법에 대해 궁금한 것을 자유롭게 질문하세요!",
    "📖 문법 설명": "배우고 싶은 문법 주제를 입력하세요. (예: 현재완료, 관계대명사, 가정법 등)",
    "✏️ 문장 교정": "교정받고 싶은 영어 문장을 입력하세요.",
    "🧩 퀴즈": "'퀴즈 시작' 또는 원하는 문법 주제를 입력하면 퀴즈가 출제됩니다.",
    "🔄 영작 연습": "'연습 시작'을 입력하면 한국어 문장이 제시됩니다. 영어로 번역해보세요!",
}

st.info(f"**{mode}** 모드 — {mode_guides[mode]}")

# ─── 대화 히스토리 표시 ───
for msg in st.session_state.messages:
    with st.chat_message(msg["role"], avatar="🧑‍🎓" if msg["role"] == "user" else "🤖"):
        st.markdown(msg["content"])

# ─── 퀴즈 모드 위젯 ───
if st.session_state.quiz_data and not st.session_state.quiz_answered:
    qd = st.session_state.quiz_data
    st.markdown("---")
    st.markdown(f"### 🧩 퀴즈")
    st.markdown(f"**{qd['question']}**")

    col1, col2 = st.columns(2)
    for i, opt in enumerate(qd["options"]):
        target_col = col1 if i % 2 == 0 else col2
        with target_col:
            if st.button(opt, key=f"quiz_opt_{i}", use_container_width=True):
                st.session_state.quiz_answered = True
                if i == qd["correct"]:
                    result = f'<div class="correct-box">🎉 <strong>정답입니다!</strong><br><br>{qd["explanation"]}</div>'
                else:
                    result = f'<div class="incorrect-box">😅 <strong>틀렸습니다.</strong> 정답은 <strong>{qd["options"][qd["correct"]]}</strong>입니다.<br><br>{qd["explanation"]}</div>'
                st.session_state.messages.append({"role": "assistant", "content": result})
                st.rerun()

# ─── 채팅 입력 ───
if prompt := st.chat_input("메시지를 입력하세요..."):
    # 사용자 메시지 추가
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user", avatar="🧑‍🎓"):
        st.markdown(prompt)

    # 퀴즈 상태 리셋
    st.session_state.quiz_data = None
    st.session_state.quiz_answered = False

    # AI 응답 생성
    with st.chat_message("assistant", avatar="🤖"):
        with st.spinner("생각하는 중..."):
            response = call_gemini(prompt, mode, level)

        # 퀴즈 모드: JSON 파싱 시도
        if mode == "🧩 퀴즈":
            try:
                # JSON 블록 추출
                json_text = response
                if "```json" in json_text:
                    json_text = json_text.split("```json")[1].split("```")[0]
                elif "```" in json_text:
                    json_text = json_text.split("```")[1].split("```")[0]
                json_text = json_text.strip()

                quiz = json.loads(json_text)
                if all(k in quiz for k in ("question", "options", "correct", "explanation")):
                    st.session_state.quiz_data = quiz
                    st.session_state.messages.append(
                        {"role": "assistant", "content": f"🧩 **퀴즈가 출제되었습니다!**"}
                    )
                    st.rerun()
                else:
                    st.markdown(response)
                    st.session_state.messages.append({"role": "assistant", "content": response})
            except (json.JSONDecodeError, IndexError, KeyError):
                st.markdown(response)
                st.session_state.messages.append({"role": "assistant", "content": response})
        else:
            st.markdown(response)
            st.session_state.messages.append({"role": "assistant", "content": response})

# ─── 하단 빠른 시작 버튼 ───
if not st.session_state.messages:
    st.markdown("---")
    st.markdown("### 🚀 빠른 시작")

    cols = st.columns(4)
    quick_starts = [
        ("현재완료 vs 과거시제", "현재완료(have + p.p.)와 과거시제의 차이를 알려주세요."),
        ("관계대명사 정리", "관계대명사 who, which, that의 사용법을 설명해주세요."),
        ("전치사 총정리", "영어에서 자주 헷갈리는 전치사(in, on, at)를 정리해주세요."),
        ("가정법 쉽게 배우기", "가정법(if 조건문)을 쉽게 설명해주세요."),
    ]

    for i, (label, prompt_text) in enumerate(quick_starts):
        with cols[i]:
            if st.button(f"📌 {label}", key=f"quick_{i}", use_container_width=True):
                st.session_state.messages.append({"role": "user", "content": prompt_text})
                st.rerun()

# ─── 사이드바 하단: 대화 초기화 ───
with st.sidebar:
    st.markdown("---")
    if st.button("🗑️ 대화 초기화", use_container_width=True):
        st.session_state.messages = []
        st.session_state.quiz_data = None
        st.session_state.quiz_answered = False
        st.rerun()