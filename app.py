"""
HELRF Expert Judgment Interface
Penilaian pakar untuk sistem rekomendasi pembelajaran HELRF
PT Pupuk Indonesia — Penelitian Disertasi
"""

import json
import io
from pathlib import Path
from datetime import datetime

import streamlit as st
import pandas as pd

# ── Config ────────────────────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent
CASES_DIR  = BASE_DIR / "data" / "case_studies"

TIER_COLORS = {
    "Teknis":   "#15803d",
    "Primer":   "#7c3aed",
    "Sekunder": "#0284c7",
    "Inti":     "#6b7280",
}
TIER_WEIGHTS = {"Teknis": 1.0, "Primer": 0.8, "Sekunder": 0.6, "Inti": 0.4}

RELEVANCE_OPTIONS = {
    2: "2 — Sangat Relevan",
    1: "1 — Sebagian Relevan",
    0: "0 — Tidak Relevan",
}

EXPLAIN_OPTIONS = {
    5: "5 — Sangat Setuju",
    4: "4 — Setuju",
    3: "3 — Netral",
    2: "2 — Tidak Setuju",
    1: "1 — Sangat Tidak Setuju",
}

EXPLAIN_QUESTIONS = [
    ("clarity_1",      "Penjelasan rekomendasi ini mudah saya pahami"),
    ("clarity_2",      "Bahasa yang digunakan sesuai untuk praktisi HR/L&D"),
    ("trace_1",        "Saya dapat melacak mengapa kursus ini direkomendasikan dari gap kompetensi karyawan"),
    ("trace_2",        "Penjelasan menunjukkan hubungan yang jelas antara kursus dan kebutuhan kompetensi"),
    ("action_1",       "Rekomendasi ini memberikan arahan pembelajaran yang jelas bagi karyawan"),
    ("action_2",       "Saya tahu langkah apa yang harus dilakukan karyawan setelah melihat rekomendasi ini"),
    ("trust_1",        "Saya akan menindaklanjuti rekomendasi ini untuk karyawan tersebut"),
    ("trust_2",        "Saya percaya rekomendasi ini sesuai dengan kebutuhan pengembangan karyawan"),
]


# ── Helpers ───────────────────────────────────────────────────────────────────

@st.cache_data
def load_cases() -> list[dict]:
    cases = []
    for f in sorted(CASES_DIR.glob("CS_*.json")):
        with open(f, encoding="utf-8") as fh:
            cases.append(json.load(fh))
    return cases


def tier_badge(tier: str) -> str:
    color = TIER_COLORS.get(tier, "#6b7280")
    weight = TIER_WEIGHTS.get(tier, 1.0)
    return (
        f"<span style='background:{color};color:#fff;padding:2px 8px;"
        f"border-radius:10px;font-size:0.78em;font-weight:600'>"
        f"{tier} ({weight})</span>"
    )


def score_key(case_id: str, rank: int, field: str) -> str:
    return f"{case_id}_r{rank}_{field}"


def get_score(case_id: str, rank: int, field: str):
    return st.session_state.get(score_key(case_id, rank, field))


def count_filled(cases: list[dict]) -> tuple[int, int]:
    total = filled = 0
    for c in cases:
        for rec in c["top10_recommendations"][:5]:
            r = rec["rank"]
            total += 1  # relevance
            total += len(EXPLAIN_QUESTIONS)
            if get_score(c["case_id"], r, "relevance") is not None:
                filled += 1
            for q_id, _ in EXPLAIN_QUESTIONS:
                if get_score(c["case_id"], r, q_id) is not None:
                    filled += 1
    return filled, total


def build_export_df(expert_name: str, cases: list[dict]) -> pd.DataFrame:
    rows = []
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    for c in cases:
        for rec in c["top10_recommendations"][:5]:
            r = rec["rank"]
            relevance = get_score(c["case_id"], r, "relevance")
            row = {
                "expert": expert_name,
                "timestamp": ts,
                "case_id": c["case_id"],
                "job_title": c["job_title"],
                "rec_rank": r,
                "course_name": rec["course_name"],
                "competency_addressed": rec.get("competency_addressed", ""),
                "source": rec.get("source", ""),
                "relevance_score": relevance if relevance is not None else "",
            }
            for q_id, _ in EXPLAIN_QUESTIONS:
                row[f"explain_{q_id}"] = get_score(c["case_id"], r, q_id) or ""
            rows.append(row)
    return pd.DataFrame(rows)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    st.set_page_config(
        page_title="HELRF Expert Judgment",
        page_icon="🎓",
        layout="wide",
        initial_sidebar_state="expanded",
    )

    st.markdown("""
    <style>
    .case-header {
        background: linear-gradient(135deg, #0a66c2 0%, #0284c7 100%);
        color: white; padding: 16px 20px; border-radius: 8px; margin-bottom: 16px;
    }
    .rec-card {
        border: 1px solid #e2e8f0; border-left: 4px solid #0a66c2;
        padding: 14px 18px; border-radius: 6px; margin-bottom: 8px;
        background: #f8fafc;
    }
    .expl-box {
        background: #fffbeb; border: 1px solid #fde68a;
        border-radius: 6px; padding: 12px 16px; margin: 8px 0;
        font-size: 0.95em; line-height: 1.6;
    }
    .tier-note { font-size: 0.82em; color: #64748b; margin-top: 4px; }
    .stRadio > div { flex-direction: row; gap: 10px; }
    div[data-testid="metric-container"] { background: #f1f5f9; padding: 8px 12px; border-radius: 6px; }
    </style>
    """, unsafe_allow_html=True)

    # ── Sidebar ───────────────────────────────────────────────────────────────
    with st.sidebar:
        st.markdown("## 🎓 HELRF Expert Judgment")
        st.caption("Sistem Rekomendasi Pembelajaran — PT Pupuk Indonesia")
        st.divider()

        expert_name = st.text_input(
            "Nama Pakar",
            placeholder="Nama lengkap Anda",
            help="Digunakan sebagai identitas dalam file export.",
        )

        if not expert_name.strip():
            st.warning("Silakan masukkan nama Anda untuk memulai.")
            st.stop()

        cases = load_cases()
        filled, total = count_filled(cases)
        pct = int(filled / total * 100) if total else 0

        st.metric("Progress Keseluruhan", f"{filled}/{total} ({pct}%)")
        st.progress(pct / 100)

        st.divider()
        st.markdown("**Navigasi Case Study**")
        case_labels = [f"{c['case_id']}: {c['job_title']}" for c in cases]
        selected_idx = st.radio("", range(len(case_labels)),
                                format_func=lambda i: case_labels[i],
                                label_visibility="collapsed")
        case = cases[selected_idx]

        st.divider()

        # Export button
        df_export = build_export_df(expert_name.strip(), cases)
        filled_only = df_export[df_export["relevance_score"] != ""]
        if not filled_only.empty:
            csv_bytes = df_export.to_csv(index=False).encode("utf-8")
            st.download_button(
                "⬇ Download Hasil Penilaian (CSV)",
                data=csv_bytes,
                file_name=f"helrf_expert_{expert_name.strip().replace(' ','_')}.csv",
                mime="text/csv",
                use_container_width=True,
            )
            st.caption("Download dan kirimkan file CSV ke peneliti setelah selesai.")

    # ── Main content ──────────────────────────────────────────────────────────
    st.markdown(f"""
    <div class="case-header">
        <h2 style="margin:0;font-size:1.3em">{case['case_id']}: {case['job_title']}</h2>
        <div style="margin-top:6px;font-size:0.9em;opacity:0.9">
            {'⚠️ Mode: Data Assessment Tidak Tersedia (Gap Fallback)'
             if case['evidence_mode'] == 'fallback'
             else '✅ Mode: Data Assessment Formal Tersedia'}
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Gap profile
    with st.expander("📊 Profil Gap Kompetensi Karyawan", expanded=True):
        st.caption(case.get("competency_tier_note", ""))
        cols = st.columns(min(len(case["gap_profile"]), 4))
        for i, g in enumerate(case["gap_profile"]):
            with cols[i % 4]:
                tier = g.get("tier", "Teknis")
                color = TIER_COLORS.get(tier, "#6b7280")
                st.markdown(
                    f"<div style='border-left:3px solid {color};padding:6px 10px;"
                    f"background:#f8fafc;border-radius:4px;margin-bottom:6px'>"
                    f"<div style='font-size:0.82em;font-weight:600;color:{color}'>{tier}</div>"
                    f"<div style='font-size:0.9em;font-weight:500'>{g['competency_name']}</div>"
                    f"<div style='font-size:0.78em;color:#64748b'>Gap: {g['gap_normalized']:.1f} | Bobot: {g['importance_weight']}</div>"
                    f"</div>",
                    unsafe_allow_html=True,
                )

    st.divider()

    # ── Instructions ──────────────────────────────────────────────────────────
    with st.expander("📋 Petunjuk Penilaian", expanded=False):
        st.markdown("""
**A. Relevansi Kursus (skala 0–2)**
Untuk setiap rekomendasi, nilai seberapa relevan kursus tersebut dalam menutup gap kompetensi karyawan:
- **2 — Sangat Relevan**: Kursus secara langsung dan substansial menutup gap kompetensi yang disebutkan
- **1 — Sebagian Relevan**: Kursus berkaitan dengan kompetensi tetapi tidak langsung/substansial menutup gap
- **0 — Tidak Relevan**: Kursus tidak relevan dengan gap kompetensi karyawan ini

**B. Penilaian Penjelasan (skala 1–5 Likert)**
Nilai kualitas penjelasan yang diberikan sistem untuk setiap rekomendasi:
- **Clarity**: Seberapa jelas dan mudah dipahami penjelasan tersebut
- **Traceability**: Apakah alasan rekomendasi dapat dilacak ke gap kompetensi
- **Actionability**: Apakah rekomendasi memberikan arahan tindak lanjut yang jelas
- **Trustworthiness**: Seberapa besar kepercayaan Anda pada rekomendasi ini
        """)

    # ── Recommendations ───────────────────────────────────────────────────────
    st.markdown(f"### Rekomendasi Teratas untuk {case['job_title']}")

    top5 = case["top10_recommendations"][:5]

    for rec in top5:
        rank        = rec["rank"]
        course_name = rec["course_name"]
        explanation = rec.get("explanation", "")
        source      = rec.get("source", "—")
        level       = rec.get("level", "—")
        comp        = rec.get("competency_addressed", "—")
        score_val   = rec.get("final_score", 0)

        with st.container():
            st.markdown(
                f"<div class='rec-card'>"
                f"<b>#{rank} {course_name}</b>"
                f"<span style='float:right;color:#64748b;font-size:0.85em'>"
                f"HELRF Score: {score_val:.3f}</span><br>"
                f"<span style='font-size:0.83em;color:#475569'>"
                f"Sumber: {source} &nbsp;|&nbsp; Level: {level} &nbsp;|&nbsp; "
                f"Kompetensi: {comp}</span>"
                f"</div>",
                unsafe_allow_html=True,
            )

            st.markdown(
                f"<div class='expl-box'>💬 <b>Penjelasan Sistem:</b><br>{explanation}</div>",
                unsafe_allow_html=True,
            )

            col_rel, col_exp = st.columns([1, 3])

            with col_rel:
                st.markdown("**A. Relevansi Kursus**")
                current_rel = get_score(case["case_id"], rank, "relevance")
                rel_val = st.radio(
                    "Relevansi",
                    options=[2, 1, 0],
                    format_func=lambda x: RELEVANCE_OPTIONS[x],
                    index=(2 - current_rel) if current_rel is not None else None,
                    key=f"rel_{case['case_id']}_{rank}",
                    label_visibility="collapsed",
                )
                if rel_val is not None:
                    st.session_state[score_key(case["case_id"], rank, "relevance")] = rel_val

            with col_exp:
                st.markdown("**B. Kualitas Penjelasan (1–5 Likert)**")
                dim_labels = ["Clarity", "Clarity", "Traceability", "Traceability",
                              "Actionability", "Actionability", "Trustworthiness", "Trustworthiness"]
                q_cols = st.columns(4)
                dim_map = {
                    "Clarity": 0, "Traceability": 1,
                    "Actionability": 2, "Trustworthiness": 3
                }
                dim_q_buffers: dict[str, list] = {d: [] for d in dim_map}
                for (q_id, q_text), dim_label in zip(EXPLAIN_QUESTIONS, dim_labels):
                    dim_q_buffers[dim_label].append((q_id, q_text))

                for dim_label, q_list in dim_q_buffers.items():
                    col_idx = dim_map[dim_label]
                    with q_cols[col_idx]:
                        st.markdown(f"*{dim_label}*")
                        for q_id, q_text in q_list:
                            current_eq = get_score(case["case_id"], rank, q_id)
                            eq_val = st.radio(
                                q_text,
                                options=[5, 4, 3, 2, 1],
                                format_func=lambda x: str(x),
                                index=(5 - current_eq) if current_eq is not None else None,
                                key=f"eq_{case['case_id']}_{rank}_{q_id}",
                                horizontal=True,
                            )
                            if eq_val is not None:
                                st.session_state[score_key(case["case_id"], rank, q_id)] = eq_val

            # Progress per recommendation
            n_filled_rec = sum(
                1 for field in ["relevance"] + [q for q, _ in EXPLAIN_QUESTIONS]
                if get_score(case["case_id"], rank, field) is not None
            )
            n_total_rec = 1 + len(EXPLAIN_QUESTIONS)
            st.progress(n_filled_rec / n_total_rec,
                        text=f"Rekomendasi #{rank}: {n_filled_rec}/{n_total_rec} pertanyaan")
            st.markdown("---")

    # ── Case progress footer ───────────────────────────────────────────────────
    case_filled = sum(
        1 for rec in top5
        for field in ["relevance"] + [q for q, _ in EXPLAIN_QUESTIONS]
        if get_score(case["case_id"], rec["rank"], field) is not None
    )
    case_total = len(top5) * (1 + len(EXPLAIN_QUESTIONS))
    case_pct = int(case_filled / case_total * 100)

    st.progress(case_pct / 100,
                text=f"Case Study ini: {case_filled}/{case_total} ({case_pct}%) selesai")

    if case_pct == 100:
        st.success("✅ Semua penilaian untuk case study ini sudah terisi!")

    st.markdown("""
    ---
    <div style='font-size:0.82em;color:#94a3b8;text-align:center'>
    HELRF Expert Judgment Interface — PT Pupuk Indonesia Research<br>
    Data disimpan dalam sesi ini. Gunakan tombol <b>Download CSV</b> di sidebar untuk menyimpan hasil penilaian Anda.
    </div>
    """, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
