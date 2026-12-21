"""Sales Pipeline Follow-up Dashboard (Streamlit, Power BI look and feel).

Reads only marts.fct_sales_pipeline_health. KPI values come from
dashboard/metrics.py, which mirrors the dbt semantic metrics one-to-one.
Run from the project root:  python -m streamlit run dashboard/app.py
"""
from __future__ import annotations

import html
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
from metrics import MART, compute_kpis, connect  # noqa: E402

# --------------------------------------------------------------------------
# Power BI default theme
# --------------------------------------------------------------------------
PBI_BLUE = "#118DFF"
PBI_NAVY = "#12239E"
PBI_ORANGE = "#E66C37"
PBI_PURPLE = "#6B007B"
PBI_RED = "#D64550"
TEXT = "#252423"
TEXT_SUBTLE = "#605E5C"
BORDER = "#E1DFDD"
GRID = "#EDEBE9"
FONT = "Segoe UI, wf_segoe-ui_normal, helvetica, arial, sans-serif"

st.set_page_config(page_title="Sales Pipeline Follow-up", page_icon="📊", layout="wide")

st.markdown(
    f"""
<style>
  html, body, [class*="css"], .stApp, .stMarkdown, button, input, select {{ font-family: {FONT} !important; }}
  .stApp {{ background: #EAEAEA; }}
  header[data-testid="stHeader"], #MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {{ display: none !important; }}
  .block-container {{ padding: 0 1.25rem 1rem 1.25rem !important; max-width: 1500px; }}
  [data-testid="stVerticalBlock"] {{ gap: 0.6rem; }}

  /* Title bar */
  .pbi-titlebar {{ background: #252423; color: #fff; margin: 0 -1.25rem 0.4rem -1.25rem; padding: 10px 1.5rem;
                   display: flex; align-items: center; justify-content: space-between; border-bottom: 3px solid #F2C811; }}
  .pbi-titlebar .t {{ font-size: 18px; font-weight: 600; letter-spacing: .2px; }}
  .pbi-titlebar .s {{ font-size: 12px; color: #C8C6C4; }}

  /* Visual containers (Power BI "visual" look) */
  [class*="st-key-pbi_card"] {{ background: #FFFFFF; border: 1px solid {BORDER}; border-radius: 4px;
                                box-shadow: 0 1px 3px rgba(0,0,0,.08); padding: 10px 14px 8px 14px; }}
  .pbi-visual-title {{ font-size: 14px; font-weight: 600; color: {TEXT}; margin: 0 0 2px 0; }}
  .pbi-visual-sub {{ font-size: 11px; color: {TEXT_SUBTLE}; margin: 0 0 4px 0; }}

  /* KPI cards */
  .pbi-kpi {{ background: #fff; border: 1px solid {BORDER}; border-radius: 4px; box-shadow: 0 1px 3px rgba(0,0,0,.08);
              padding: 12px 16px 10px 16px; border-left: 4px solid {PBI_BLUE}; height: 108px; }}
  .pbi-kpi .v {{ font-size: 30px; font-weight: 600; color: {TEXT}; line-height: 1.15; }}
  .pbi-kpi .l {{ font-size: 13px; color: {TEXT}; margin-top: 2px; }}
  .pbi-kpi .d {{ font-size: 11px; color: {TEXT_SUBTLE}; margin-top: 2px; }}

  /* Slicer */
  [class*="st-key-pbi_slicer"] label p {{ font-size: 12px !important; font-weight: 600; color: {TEXT}; }}

  /* Table visual */
  table.pbi-table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; color: {TEXT}; }}
  table.pbi-table thead th {{ text-align: left; font-weight: 600; padding: 7px 8px; border-bottom: 2px solid {TEXT};
                              white-space: nowrap; background: #fff; }}
  table.pbi-table thead th.num {{ text-align: right; }}
  table.pbi-table tbody td {{ padding: 6px 8px; border-bottom: 1px solid {GRID}; vertical-align: middle; }}
  table.pbi-table tbody tr:nth-child(even) td {{ background: #F7F7F7; }}
  table.pbi-table tbody tr:hover td {{ background: #EAF4FF; }}
  table.pbi-table td.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  table.pbi-table tfoot td {{ font-weight: 600; padding: 7px 8px; border-top: 2px solid {TEXT}; }}
  .opp-id {{ color: {TEXT_SUBTLE}; font-size: 11px; }}
  .bar-cell {{ position: relative; }}
  .bar-cell .bar {{ position: absolute; left: 0; top: 4px; bottom: 4px; border-radius: 1px; opacity: .28; }}
  .bar-cell span {{ position: relative; }}
  .chip {{ display: inline-block; font-size: 11px; padding: 1px 7px; border-radius: 10px; margin: 1px 3px 1px 0; white-space: nowrap; }}
  .chip.stale {{ background: #FCE4D9; color: #9A3B12; }}
  .chip.overdue {{ background: #F9D9DC; color: #A1202D; }}
  .chip.norecent {{ background: #E3E4F6; color: {PBI_NAVY}; }}
  table.pbi-table.gap td {{ white-space: nowrap; }}
  .chip.gap {{ background: #F0E1F3; color: {PBI_PURPLE}; }}
  .bad {{ color: {PBI_RED}; font-weight: 600; }}

  /* Observations */
  .obs {{ display: flex; gap: 10px; align-items: flex-start; padding: 6px 0; font-size: 13px; color: {TEXT}; }}
  .obs .tag {{ font-size: 10.5px; font-weight: 700; color: #fff; padding: 2px 8px; border-radius: 2px; margin-top: 1px; white-space: nowrap; }}
  .footnote {{ font-size: 11px; color: {TEXT_SUBTLE}; padding: 2px 2px 0 2px; }}
</style>
""",
    unsafe_allow_html=True,
)


# --------------------------------------------------------------------------
# Data access (read-only, short-lived connections, cached)
# --------------------------------------------------------------------------
@st.cache_data(ttl=300)
def load_mart() -> pd.DataFrame:
    with connect() as con:
        return con.execute(f"select * from {MART}").df()


@st.cache_data(ttl=300)
def load_kpis(team_leads: tuple[str, ...]) -> dict:
    return compute_kpis(list(team_leads) or None)


def fmt_money(v: float | None) -> str:
    if v is None or pd.isna(v):
        return "(Blank)"
    if abs(v) >= 1_000_000:
        return f"${v / 1_000_000:.2f}M"
    if abs(v) >= 1_000:
        return f"${v / 1_000:.0f}K"
    return f"${v:,.0f}"


def text(v: object, blank: str = "(Blank)") -> str:
    """HTML-escaped text; NaN/None (e.g. owner not found) shows as blank."""
    return blank if v is None or pd.isna(v) else html.escape(str(v))


def fmt_pct(v: float | None) -> str:
    return "(Blank)" if v is None or pd.isna(v) else f"{v:.1%}"


def visual_title(title: str, subtitle: str | None = None) -> None:
    sub = f'<div class="pbi-visual-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(f'<div class="pbi-visual-title">{html.escape(title)}</div>{sub}', unsafe_allow_html=True)


def pbi_layout(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=8, b=8),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family=FONT, size=12, color=TEXT_SUBTLE),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(size=11, color=TEXT)),
        hoverlabel=dict(bgcolor="#FFFFFF", font=dict(family=FONT, color=TEXT), bordercolor=BORDER),
        bargap=0.35,
    )
    fig.update_xaxes(showgrid=False, linecolor=BORDER, tickfont=dict(color=TEXT_SUBTLE))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickfont=dict(color=TEXT_SUBTLE))
    return fig


df_all = load_mart()
reporting_date = pd.to_datetime(df_all["reporting_date"].iloc[0]).date()

# --------------------------------------------------------------------------
# Title bar + slicer
# --------------------------------------------------------------------------
st.markdown(
    f"""<div class="pbi-titlebar"><div class="t">Sales Pipeline Follow-up</div>
    <div class="s">Sales Operations &nbsp;|&nbsp; Data as of {reporting_date:%d %b %Y} &nbsp;|&nbsp; Source: {MART}</div></div>""",
    unsafe_allow_html=True,
)

team_leads_all = sorted(df_all.loc[df_all["is_eligible_active"], "team_lead"].dropna().unique().tolist())
slicer_col, legend_col = st.columns([1, 3])
with slicer_col:
    with st.container(key="pbi_slicer"):
        selected = st.multiselect("Team lead", team_leads_all, default=[], placeholder="All")

df = df_all if not selected else df_all[df_all["team_lead"].isin(selected)]
eligible = df[df["is_eligible_active"]]
kpi = load_kpis(tuple(selected))

# --------------------------------------------------------------------------
# KPI cards (values from dashboard/metrics.py == dbt semantic metrics)
# --------------------------------------------------------------------------
cards = [
    ("Eligible Active Pipeline", fmt_money(kpi["eligible_active_pipeline_amount"]),
     f'{kpi["eligible_active_opportunity_count"]:.0f} eligible opportunities', PBI_BLUE),
    ("Stale Pipeline Amount", fmt_money(kpi["stale_pipeline_amount"]),
     "> 14 days in current stage", PBI_ORANGE),
    ("Stale Pipeline Rate", fmt_pct(kpi["stale_pipeline_rate"]),
     "Stale $ / eligible active $", PBI_ORANGE),
    ("Stale Opportunities", f'{kpi["stale_opportunity_count"]:.0f}',
     f'of {kpi["eligible_active_opportunity_count"]:.0f} eligible', PBI_ORANGE),
    ("Pipeline Requiring Follow-up", fmt_money(kpi["follow_up_required_pipeline_amount"]),
     f'{kpi["follow_up_required_opportunity_count"]:.0f} opps · {kpi["overdue_task_opportunity_count"]:.0f} with overdue tasks', PBI_RED),
]
for col, (label, value, detail, accent) in zip(st.columns(5), cards):
    col.markdown(
        f'<div class="pbi-kpi" style="border-left-color:{accent}"><div class="v">{value}</div>'
        f'<div class="l">{label}</div><div class="d">{detail}</div></div>',
        unsafe_allow_html=True,
    )

# --------------------------------------------------------------------------
# Team-lead comparison  |  Pipeline bottleneck by stage
# --------------------------------------------------------------------------
left, right = st.columns(2)

with left:
    with st.container(key="pbi_card_teamlead"):
        visual_title("Stale pipeline by team lead", "Eligible active pipeline vs stale amount; line = stale pipeline rate")
        # Same filters as the semantic metrics, grouped by opportunity__team_lead.
        by_lead = (
            eligible.assign(stale_amt=eligible["amount"].where(eligible["is_stale"], 0))
            .groupby("team_lead")
            .agg(eligible_amt=("amount", "sum"), stale_amt=("stale_amt", "sum"))
            .reset_index()
            .sort_values("stale_amt", ascending=False)
        )
        by_lead["stale_rate"] = by_lead["stale_amt"] / by_lead["eligible_amt"].where(by_lead["eligible_amt"] != 0)
        by_lead["label"] = [f"<b>{lead}</b><br>{fmt_pct(rate)} stale"
                            for lead, rate in zip(by_lead["team_lead"], by_lead["stale_rate"])]
        fig = go.Figure()
        fig.add_bar(x=by_lead["label"], y=by_lead["eligible_amt"], name="Eligible active pipeline",
                    marker_color=PBI_BLUE, text=[fmt_money(v) for v in by_lead["eligible_amt"]],
                    textposition="outside", textfont=dict(size=11, color=TEXT),
                    hovertemplate="%{x}<br>Eligible: %{y:$,.0f}<extra></extra>")
        fig.add_bar(x=by_lead["label"], y=by_lead["stale_amt"], name="Stale pipeline",
                    marker_color=PBI_ORANGE, text=[fmt_money(v) for v in by_lead["stale_amt"]],
                    textposition="outside", textfont=dict(size=11, color=TEXT),
                    hovertemplate="%{x}<br>Stale: %{y:$,.0f}<extra></extra>")
        fig.add_scatter(x=by_lead["label"], y=by_lead["stale_rate"], name="Stale rate", yaxis="y2",
                        mode="lines+markers", line=dict(color=PBI_NAVY, width=2), marker=dict(size=8),
                        hovertemplate="%{x}<br>Stale rate: %{y:.1%}<extra></extra>")
        pbi_layout(fig, 300)
        fig.update_layout(
            barmode="group",
            # Bars in the lower band, rate line in the upper band (no label collisions).
            yaxis=dict(tickprefix="$", tickformat="~s", rangemode="tozero",
                       range=[0, max(by_lead["eligible_amt"].max(), 1) * 1.8]),
            yaxis2=dict(overlaying="y", side="right", tickformat=".0%", range=[-0.95, 1.05],
                        tickvals=[0, 0.25, 0.5, 0.75, 1.0], showgrid=False, tickfont=dict(color=TEXT_SUBTLE)),
        )
        fig.update_xaxes(tickfont=dict(color=TEXT, size=12))
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

with right:
    with st.container(key="pbi_card_stage"):
        visual_title("Pipeline bottleneck by current stage",
                     "Eligible active pipeline amount; line = average days in current stage (dashed = 14-day stale threshold)")
        by_stage = (
            eligible.groupby(["stage_sort_order", "latest_stage"])
            .agg(amount=("amount", "sum"), opps=("opportunity_id", "count"),
                 avg_days=("days_in_current_stage", "mean"), stale=("is_stale", "sum"))
            .reset_index()
            .sort_values("stage_sort_order")
        )
        fig2 = go.Figure()
        fig2.add_bar(x=by_stage["latest_stage"], y=by_stage["amount"], name="Eligible pipeline",
                     marker_color=PBI_BLUE,
                     text=[f"{fmt_money(a)} · {int(n)} opp{'s' if n != 1 else ''}" for a, n in zip(by_stage["amount"], by_stage["opps"])],
                     textposition="outside", textfont=dict(size=11, color=TEXT),
                     customdata=by_stage[["opps", "stale"]],
                     hovertemplate="%{x}<br>Amount: %{y:$,.0f}<br>Opportunities: %{customdata[0]}<br>Stale: %{customdata[1]}<extra></extra>")
        fig2.add_scatter(x=by_stage["latest_stage"], y=by_stage["avg_days"], name="Avg days in stage", yaxis="y2",
                         mode="lines+markers+text", line=dict(color=PBI_PURPLE, width=2), marker=dict(size=8),
                         text=[f"{d:.0f}d" for d in by_stage["avg_days"]], textposition="top center",
                         textfont=dict(size=11, color=PBI_PURPLE),
                         hovertemplate="%{x}<br>Avg days in stage: %{y:.1f}<extra></extra>")
        max_days = max(float(by_stage["avg_days"].max() or 0), 14.0)
        fig2.add_scatter(x=by_stage["latest_stage"], y=[14] * len(by_stage), name="Stale threshold (14d)", yaxis="y2",
                         mode="lines", line=dict(color=PBI_RED, width=1.5, dash="dash"), hoverinfo="skip")
        pbi_layout(fig2, 300)
        # Bars use the lower band and the days line the upper band, so labels never collide.
        day_ticks = list(range(0, int(max_days) + 14, 14))
        fig2.update_layout(
            yaxis=dict(tickprefix="$", tickformat="~s", rangemode="tozero",
                       range=[0, max(by_stage["amount"].max(), 1) * 1.9]),
            yaxis2=dict(overlaying="y", side="right", range=[-max_days * 1.25, max_days * 1.2], showgrid=False,
                        tickvals=day_ticks, ticksuffix="d", tickfont=dict(color=TEXT_SUBTLE)),
        )
        st.plotly_chart(fig2, use_container_width=True, config={"displayModeBar": False})

# --------------------------------------------------------------------------
# Follow-up queue (table visual)
# --------------------------------------------------------------------------
queue = (
    df[df["requires_follow_up"]]
    .sort_values(["amount", "days_in_current_stage"], ascending=[False, False], na_position="last")
)
with st.container(key="pbi_card_queue"):
    visual_title("Follow-up queue",
                 f"{len(queue)} eligible opportunities need action · sorted by amount · reason shows which rule triggered")
    max_days_q = max(int(queue["days_in_current_stage"].max() or 1), 1) if len(queue) else 1
    chip_class = {"Stale in stage": "stale", "Overdue tasks": "overdue", "No recent follow-up": "norecent"}
    rows = []
    for r in queue.itertuples():
        days = int(r.days_in_current_stage)
        bar_color = PBI_ORANGE if days > 14 else PBI_BLUE
        chips = "".join(
            f'<span class="chip {chip_class.get(x.strip(), "")}">{html.escape(x.strip())}</span>'
            for x in (r.follow_up_reason or "").split(";") if x.strip()
        )
        overdue = int(r.overdue_task_count)
        rows.append(
            "<tr>"
            f'<td>{html.escape(r.opportunity_name)} <span class="opp-id">{r.opportunity_id}</span></td>'
            f"<td>{html.escape(r.owner_name or '(Blank)')}</td>"
            f"<td>{html.escape(r.team_lead or '(Blank)')}</td>"
            f"<td>{html.escape(r.latest_stage or '(Blank)')}</td>"
            f'<td class="num">{"(Blank)" if pd.isna(r.amount) else f"${r.amount:,.0f}"}</td>'
            f'<td class="num bar-cell"><div class="bar" style="width:{days / max_days_q * 100:.0f}%;background:{bar_color}"></div>'
            f"<span>{days}</span></td>"
            f'<td class="num">{int(r.open_task_count)}</td>'
            f'<td class="num"><span class="{"bad" if overdue else ""}">{overdue}</span></td>'
            f"<td>{chips}</td>"
            "</tr>"
        )
    total_amt = queue["amount"].sum()
    table_html = (
        '<table class="pbi-table"><thead><tr>'
        "<th>Opportunity</th><th>Owner</th><th>Team lead</th><th>Stage</th>"
        '<th class="num">Amount</th><th class="num">Days in stage</th><th class="num">Open tasks</th>'
        '<th class="num">Overdue tasks</th><th>Follow-up reason</th>'
        "</tr></thead><tbody>" + "".join(rows) + "</tbody>"
        f'<tfoot><tr><td>Total</td><td></td><td></td><td></td><td class="num">${total_amt:,.0f}</td>'
        f'<td></td><td class="num">{int(queue["open_task_count"].sum())}</td>'
        f'<td class="num">{int(queue["overdue_task_count"].sum())}</td><td></td></tr></tfoot></table>'
    )
    st.markdown(table_html, unsafe_allow_html=True)

# --------------------------------------------------------------------------
# Data gap: open pipeline outside the follow-up queue
# (mart flag is_excluded_open_pipeline == semantic metric excluded_open_pipeline_amount)
# --------------------------------------------------------------------------
GAP_LABELS = {
    "owner_inactive": "Owner inactive",
    "owner_not_found": "Owner not in sales people",
    "owner_role_not_eligible": "Owner role not eligible",
    "unknown_stage": "Stage not in mapping",
}
excluded = (
    df[df["is_excluded_open_pipeline"]]
    .assign(reason_label=lambda d: d["excluded_open_pipeline_reason"].map(GAP_LABELS))
    .sort_values("amount", ascending=False, na_position="last")
)
with st.container(key="pbi_card_gap"):
    visual_title(
        f"Open pipeline outside the follow-up queue: {fmt_money(kpi['excluded_open_pipeline_amount'])} "
        f"({kpi['excluded_open_pipeline_count']:.0f} opportunities)",
        "Real deals in an open stage that fail an eligibility rule, so no one is prompted to follow them up. "
        "On Hold, won and lost deals are not counted.",
    )
    if excluded.empty:
        st.markdown('<div class="footnote">No open pipeline is outside the follow-up queue.</div>',
                    unsafe_allow_html=True)
    else:
        gap_chart_col, gap_table_col = st.columns([5, 8])
        with gap_chart_col:
            by_reason = (
                excluded.groupby("reason_label")
                .agg(amount=("amount", "sum"), opps=("opportunity_id", "count"))
                .reset_index()
                .sort_values("amount")
            )
            fig3 = go.Figure()
            fig3.add_bar(y=by_reason["reason_label"], x=by_reason["amount"], orientation="h",
                         marker_color=PBI_PURPLE,
                         text=[f"{fmt_money(a)} · {int(n)} opp{'s' if n != 1 else ''}"
                               for a, n in zip(by_reason["amount"], by_reason["opps"])],
                         textposition="outside", textfont=dict(size=11, color=TEXT), cliponaxis=False,
                         hovertemplate="%{y}<br>Amount: %{x:$,.0f}<extra></extra>")
            pbi_layout(fig3, 60 + 46 * len(by_reason))
            fig3.update_layout(margin=dict(l=8, r=90, t=8, b=8), bargap=0.4)
            fig3.update_xaxes(tickprefix="$", tickformat="~s", gridcolor=GRID, showgrid=True, rangemode="tozero")
            fig3.update_yaxes(tickfont=dict(color=TEXT, size=12), showgrid=False)
            st.plotly_chart(fig3, use_container_width=True, config={"displayModeBar": False})
        with gap_table_col:
            gap_rows = "".join(
                "<tr>"
                f'<td>{html.escape(r.opportunity_name)} <span class="opp-id">{r.opportunity_id}</span></td>'
                f"<td>{text(r.owner_name, f'{text(r.owner_id)} (not found)')}</td>"
                f"<td>{text(r.owner_role)}</td>"
                f"<td>{text(r.team_lead)}</td>"
                f"<td>{text(r.latest_stage)}</td>"
                f'<td class="num">{"(Blank)" if pd.isna(r.amount) else f"${r.amount:,.0f}"}</td>'
                f'<td><span class="chip gap">{html.escape(r.reason_label)}</span></td>'
                "</tr>"
                for r in excluded.itertuples()
            )
            st.markdown(
                '<table class="pbi-table gap"><thead><tr>'
                "<th>Opportunity</th><th>Owner</th><th>Owner role</th><th>Team lead</th><th>Stage</th>"
                '<th class="num">Amount</th><th>Why excluded</th>'
                "</tr></thead><tbody>" + gap_rows + "</tbody></table>",
                unsafe_allow_html=True,
            )

# --------------------------------------------------------------------------
# Observations (computed from the full, unfiltered mart)
# --------------------------------------------------------------------------
elig_all = df_all[df_all["is_eligible_active"]]
late = elig_all[elig_all["latest_stage"].isin(["Proposal", "Negotiation"])]
late_stale_overdue = late[late["is_stale"] & late["has_overdue_tasks"]].sort_values("amount", ascending=False)
gap_all = df_all[df_all["is_excluded_open_pipeline"]]
owner_gap = gap_all[gap_all["excluded_open_pipeline_reason"] != "unknown_stage"]
elig_total = elig_all["amount"].sum()
top_names = ", ".join(f"{n} ({fmt_money(a)}, {int(d)}d)" for n, a, d in
                      late_stale_overdue[["opportunity_name", "amount", "days_in_current_stage"]].head(2).itertuples(index=False))

with st.container(key="pbi_card_obs"):
    visual_title("Observations")
    st.markdown(
        f"""
<div class="obs"><span class="tag" style="background:{PBI_ORANGE}">RISK</span><div>
<b>Late-stage deals are stalling.</b> Proposal and Negotiation hold {fmt_money(late['amount'].sum())}
({late['amount'].sum() / elig_total:.0%} of eligible pipeline) at an average of {late['days_in_current_stage'].mean():.0f} days in stage.
{len(late_stale_overdue)} of them are stale <i>and</i> have overdue tasks, led by {top_names}.
Separately, {fmt_money(gap_all['amount'].sum())} of open pipeline ({len(gap_all)} opportunities) is invisible to this queue:
{fmt_money(owner_gap['amount'].sum())} sits with inactive, missing or non-quota owners, and the rest is in a stage the mapping
does not know.</div></div>
<div class="obs"><span class="tag" style="background:{PBI_BLUE}">ACTION</span><div>
<b>Sales Ops: reassign ownerless pipeline and run a weekly late-stage deal review.</b> Move the {len(owner_gap)} opportunities with
ownership gaps to active Sales Representatives so they enter the governed pipeline, map every CRM stage in the governed
stage list, and require a next step with a due date
for every Proposal/Negotiation deal older than 14 days, starting with the stale deals that have overdue tasks.</div></div>
""",
        unsafe_allow_html=True,
    )

st.markdown(
    f'<div class="footnote">Definitions: eligible = not test, active owner, Sales Representative/Manager, active stage · '
    f"stale = eligible and &gt; 14 days since last stage change · follow-up = eligible and (stale, overdue task, or no task completed "
    f"in last 14 days). KPI values are computed with the same filters as the dbt semantic metrics "
    f"(validated by scripts/reconcile_metrics.py). "
    f"{int(elig_all['amount'].isna().sum())} eligible opportunity(ies) with a blank amount count as $0 in amount metrics.</div>",
    unsafe_allow_html=True,
)
