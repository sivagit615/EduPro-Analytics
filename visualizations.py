"""
Interactive Plotly visualization builders for EduPro Analytics.

Provides reusable, consistently styled Navy & Teal Plotly charts including
bar charts, pie/donut charts, histograms, scatter plots, box plots, heatmaps,
time-series trends, and horizontal rankings with graceful empty-state handling.
"""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from config import PLOTLY_PALETTE, THEME_COLORS


def _apply_theme(
    fig: go.Figure,
    title: str,
    x_title: str | None = None,
    y_title: str | None = None,
    bottom_margin: int = 80,
    height: int = 410,
    legend_y: float = -0.22,
    legend_right: bool = False,
) -> go.Figure:
    """Apply consistent Navy/Teal typography, spacing, and non-overlapping legend layout."""
    legend_cfg = (
        dict(
            orientation="v",
            yanchor="middle",
            y=0.5,
            xanchor="left",
            x=1.02,
            font=dict(size=11, color=THEME_COLORS["text"]),
        )
        if legend_right
        else dict(
            orientation="h",
            yanchor="top",
            y=legend_y,
            xanchor="left",
            x=0.0,
            font=dict(size=11, color=THEME_COLORS["text"]),
        )
    )
    fig.update_layout(
        title=dict(
            text=title,
            x=0.0,
            xanchor="left",
            y=0.97,
            yanchor="top",
            pad=dict(t=6, b=10),
            font=dict(size=16, color=THEME_COLORS["navy"], family="Inter, Segoe UI, sans-serif"),
        ),
        paper_bgcolor=THEME_COLORS["card"],
        plot_bgcolor=THEME_COLORS["card"],
        font=dict(color=THEME_COLORS["text"], family="Inter, Segoe UI, sans-serif", size=12),
        colorway=PLOTLY_PALETTE,
        height=height,
        margin=dict(l=56, r=28, t=64, b=bottom_margin),
        legend=legend_cfg,
        hoverlabel=dict(bgcolor=THEME_COLORS["navy"], font_color="#FFFFFF"),
    )
    axis_title_font = dict(color=THEME_COLORS["navy"], size=13)
    axis_tick_font = dict(color=THEME_COLORS["text"], size=11)
    if x_title is not None:
        fig.update_xaxes(
            title_text=x_title,
            title_font=axis_title_font,
            tickfont=axis_tick_font,
            showgrid=False,
            linecolor=THEME_COLORS["border"],
            automargin=True,
        )
    else:
        fig.update_xaxes(
            tickfont=axis_tick_font,
            showgrid=False,
            linecolor=THEME_COLORS["border"],
            automargin=True,
        )
    if y_title is not None:
        fig.update_yaxes(
            title_text=y_title,
            title_font=axis_title_font,
            tickfont=axis_tick_font,
            gridcolor="#E2E8F0",
            linecolor=THEME_COLORS["border"],
            automargin=True,
        )
    else:
        fig.update_yaxes(
            tickfont=axis_tick_font,
            gridcolor="#E2E8F0",
            linecolor=THEME_COLORS["border"],
            automargin=True,
        )
    return fig


def empty_chart(message: str = "Insufficient data available to render this chart.") -> go.Figure:
    """Return a clean placeholder figure when a dataset or filter slice is empty."""
    fig = go.Figure()
    fig.add_annotation(
        text=message,
        xref="paper",
        yref="paper",
        x=0.5,
        y=0.5,
        showarrow=False,
        font=dict(size=14, color=THEME_COLORS["muted"]),
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    fig.update_layout(paper_bgcolor=THEME_COLORS["card"], plot_bgcolor=THEME_COLORS["card"], height=320)
    return fig


def plot_distribution_bar(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    color_col: str | None = None,
    x_label: str | None = None,
    y_label: str | None = None,
) -> go.Figure:
    """Build a Plotly bar chart for categorical distributions."""
    if df is None or df.empty or x_col not in df.columns or y_col not in df.columns:
        return empty_chart(f"No data available for {title}.")
    fig = px.bar(
        df,
        x=x_col,
        y=y_col,
        color=color_col if color_col and color_col in df.columns else None,
        color_discrete_sequence=PLOTLY_PALETTE if color_col else [THEME_COLORS["teal"]],
        barmode="group",
        text_auto=".2s",
    )
    if not color_col:
        fig.update_traces(marker_color=THEME_COLORS["primary"])
    n_groups = df[color_col].nunique() if color_col and color_col in df.columns else 1
    if n_groups > 4:
        return _apply_theme(
            fig,
            title,
            x_title=x_label or x_col,
            y_title=y_label or y_col,
            bottom_margin=165,
            height=500,
            legend_y=-0.30,
        )
    return _apply_theme(fig, title, x_title=x_label or x_col, y_title=y_label or y_col, bottom_margin=80, height=415)


def plot_pie_or_donut(
    df: pd.DataFrame,
    names_col: str,
    values_col: str,
    title: str,
    hole: float = 0.45,
) -> go.Figure:
    """Build an interactive pie (hole=0) or donut (hole>0) chart."""
    if df is None or df.empty or names_col not in df.columns or values_col not in df.columns:
        return empty_chart(f"No data available for {title}.")
    fig = px.pie(
        df,
        names=names_col,
        values=values_col,
        hole=hole,
        color_discrete_sequence=PLOTLY_PALETTE,
    )
    slice_info = "percent" if df[names_col].nunique() > 5 else "percent+label"
    fig.update_traces(textposition="inside", textinfo=slice_info, insidetextorientation="horizontal")
    return _apply_theme(fig, title, bottom_margin=40, height=390, legend_right=True)


def plot_histogram(
    df: pd.DataFrame,
    x_col: str,
    title: str,
    nbins: int = 20,
    color_col: str | None = None,
    x_label: str | None = None,
) -> go.Figure:
    """Build a Plotly histogram for numeric distributions such as Age or Ratings."""
    if df is None or df.empty or x_col not in df.columns or df[x_col].dropna().empty:
        return empty_chart(f"No numeric data available for {title}.")
    fig = px.histogram(
        df.dropna(subset=[x_col]),
        x=x_col,
        nbins=nbins,
        color=color_col if color_col and color_col in df.columns else None,
        color_discrete_sequence=[THEME_COLORS["primary"], THEME_COLORS["teal"]],
        barmode="overlay",
        opacity=0.88,
    )
    return _apply_theme(fig, title, x_title=x_label or x_col, y_title="Count")


def plot_time_series(
    df: pd.DataFrame,
    date_col: str,
    value_col: str,
    title: str,
    y_label: str | None = None,
) -> go.Figure:
    """Build a Plotly line+marker chart for time-series trends."""
    if df is None or df.empty or date_col not in df.columns or value_col not in df.columns:
        return empty_chart(f"No time-series data available for {title}.")
    fig = px.line(
        df,
        x=date_col,
        y=value_col,
        markers=True,
        color_discrete_sequence=[THEME_COLORS["teal"]],
    )
    fig.update_traces(line=dict(width=3), marker=dict(size=7, color=THEME_COLORS["navy"]))
    return _apply_theme(fig, title, x_title=date_col, y_title=y_label or value_col)


def plot_ranking_horizontal_bar(
    df: pd.DataFrame,
    label_col: str,
    metric_col: str,
    title: str,
    top_n: int = 10,
    x_label: str | None = None,
) -> go.Figure:
    """Build a horizontal bar chart ranking top instructors or courses."""
    if df is None or df.empty or label_col not in df.columns or metric_col not in df.columns:
        return empty_chart(f"No ranking data available for {title}.")
    plot_df = df.dropna(subset=[metric_col]).sort_values(metric_col, ascending=False).head(top_n)
    if plot_df.empty:
        return empty_chart(f"No valid metric values for {title}.")
    plot_df = plot_df.sort_values(metric_col, ascending=True)
    fig = px.bar(
        plot_df,
        x=metric_col,
        y=label_col,
        orientation="h",
        color=metric_col,
        color_continuous_scale=[[0, THEME_COLORS["primary"]], [1, THEME_COLORS["teal"]]],
        text_auto=".2f",
    )
    fig.update_layout(coloraxis_showscale=False)
    return _apply_theme(fig, title, x_title=x_label or metric_col, y_title="")


def plot_correlation_scatter(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    color_col: str | None = None,
    hover_name: str | None = None,
    x_label: str | None = None,
    y_label: str | None = None,
    add_ols_line: bool = True,
) -> go.Figure:
    """Build a Plotly scatter plot exploring descriptive relationships between metrics."""
    if df is None or df.empty or x_col not in df.columns or y_col not in df.columns:
        return empty_chart(f"Insufficient data for {title}.")
    clean = df.dropna(subset=[x_col, y_col]).copy()
    clean[x_col] = pd.to_numeric(clean[x_col], errors="coerce")
    clean[y_col] = pd.to_numeric(clean[y_col], errors="coerce")
    clean = clean.dropna(subset=[x_col, y_col])
    if clean.empty:
        return empty_chart(f"No paired numeric observations for {title}.")

    fig = px.scatter(
        clean,
        x=x_col,
        y=y_col,
        color=color_col if color_col and color_col in clean.columns else None,
        hover_name=hover_name if hover_name and hover_name in clean.columns else None,
        color_discrete_sequence=PLOTLY_PALETTE,
        opacity=0.85,
    )
    fig.update_traces(marker=dict(size=10, line=dict(width=1, color="#FFFFFF")))

    if add_ols_line and len(clean) >= 3 and clean[x_col].std() > 0:
        x_vals = clean[x_col].to_numpy(dtype=float)
        y_vals = clean[y_col].to_numpy(dtype=float)
        slope, intercept = np.polyfit(x_vals, y_vals, 1)
        x_line = np.linspace(x_vals.min(), x_vals.max(), 50)
        y_line = slope * x_line + intercept
        fig.add_trace(
            go.Scatter(
                x=x_line,
                y=y_line,
                mode="lines",
                name="Linear fit (descriptive)",
                line=dict(color=THEME_COLORS["navy"], width=2, dash="dash"),
            )
        )

    n_groups = clean[color_col].nunique() if color_col and color_col in clean.columns else 1
    if n_groups > 4:
        return _apply_theme(
            fig,
            title,
            x_title=x_label or x_col,
            y_title=y_label or y_col,
            bottom_margin=165,
            height=500,
            legend_y=-0.30,
        )
    return _apply_theme(fig, title, x_title=x_label or x_col, y_title=y_label or y_col, bottom_margin=80, height=415)


def plot_box(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    title: str,
    x_label: str | None = None,
    y_label: str | None = None,
) -> go.Figure:
    """Build a Plotly box plot comparing metric spread across categories."""
    if df is None or df.empty or x_col not in df.columns or y_col not in df.columns:
        return empty_chart(f"Insufficient data for {title}.")
    clean = df.dropna(subset=[x_col, y_col])
    if clean.empty:
        return empty_chart(f"No valid values for {title}.")
    fig = px.box(
        clean,
        x=x_col,
        y=y_col,
        color=x_col,
        color_discrete_sequence=PLOTLY_PALETTE,
        points="outliers",
    )
    fig.update_layout(showlegend=False)
    return _apply_theme(fig, title, x_title=x_label or x_col, y_title=y_label or y_col, bottom_margin=64, height=415)


def plot_heatmap(
    df: pd.DataFrame,
    x_col: str,
    y_col: str,
    value_col: str,
    title: str,
    aggfunc: str = "mean",
    z_label: str = "Value",
) -> go.Figure:
    """Build an annotated Plotly heatmap from two categorical dimensions and a numeric metric."""
    if (
        df is None
        or df.empty
        or x_col not in df.columns
        or y_col not in df.columns
        or value_col not in df.columns
    ):
        return empty_chart(f"Insufficient data for {title}.")

    pivot = pd.pivot_table(
        df,
        index=y_col,
        columns=x_col,
        values=value_col,
        aggfunc=aggfunc,
    )
    if pivot.empty:
        return empty_chart(f"No cross-tabulated observations for {title}.")

    z_vals = pivot.round(2).to_numpy()
    text_vals = [["" if pd.isna(v) else f"{v:.2f}" if isinstance(v, float) else str(v) for v in row] for row in z_vals]

    fig = go.Figure(
        data=go.Heatmap(
            z=z_vals,
            x=[str(c) for c in pivot.columns],
            y=[str(r) for r in pivot.index],
            colorscale=[[0, THEME_COLORS["selected_bg"]], [0.5, THEME_COLORS["teal"]], [1, THEME_COLORS["navy"]]],
            text=text_vals,
            texttemplate="%{text}",
            colorbar=dict(
                title=dict(text=z_label, font=dict(color=THEME_COLORS["navy"], size=12)),
                tickfont=dict(color=THEME_COLORS["text"], size=11),
            ),
            hoverongaps=False,
        )
    )
    return _apply_theme(fig, title, x_title=x_col, y_title=y_col)
