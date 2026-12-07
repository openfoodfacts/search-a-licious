import collections
from functools import reduce

from . import config
from ._types import (
    ChartsInfos,
    ChartType,
    DistributionChart,
    JSONType,
    ScatterChart,
    SuccessSearchResponse,
)
from .facets import get_translations


def empty_chart(chart_name):
    """
    Return a responsive vega chart
    using signals and auto-size
    https://gist.github.com/donghaoren/023b2246569e8f0615017507b473e55e

    Vega is used as a JSON visualization grammar
    Doc: https://vega.github.io/vega/docs/
    It would have been possible to use higher lever vega-lite API,
    which is able to write vega specifications but it's probably too
    much for our usage
    Inspired by: https://vega.github.io/vega/examples/bar-chart/
    """
    return {
        "$schema": "https://vega.github.io/schema/vega/v5.json",
        "title": chart_name,
        "autosize": {"type": "fit", "contains": "padding"},
        "signals": [
            {
                "name": "width",
                "init": "containerSize()[0]",
                "on": [{"events": "window:resize", "update": "containerSize()[0]"}],
            },
        ],
        "height": 140,
        "padding": 5,
        "data": [],
        "scales": [],
        "axes": [],
        "marks": [],
    }


def build_distribution_chart(
    chart: DistributionChart,
    values,
    index_config: config.IndexConfig,
    y_axis: bool = False,
):
    """
    Return the vega structure for a Bar Chart
    Inspiration: https://vega.github.io/vega/examples/bar-chart/
    """
    vega_chart = empty_chart(chart.field)
    vega_chart["data"] = [
        {
            "name": "table",
            "values": values,
            "transform": [{"type": "filter", "expr": "datum['category'] != 'unknown'"}],
        },
    ]
    vega_chart["signals"].append(
        {
            "name": "tooltip",
            "value": {},
            "on": [
                {"events": "rect:pointerover", "update": "datum"},
                {"events": "rect:pointerout", "update": "{}"},
            ],
        }
    )
    vega_chart["scales"] = [
        {
            "name": "xscale",
            "type": "band",
            "domain": {"data": "table", "field": "category"},
            "range": "width",
            "padding": 0.05,
            "round": True,
        },
        {
            "name": "yscale",
            "domain": {"data": "table", "field": "amount"},
            "nice": True,
            "range": "height",
        },
    ]
    vega_chart["axes"] = [
        {"orient": "bottom", "scale": "xscale", "domain": False, "ticks": False}
    ]
    if y_axis:
        vega_chart["axes"].append(
            {
                "orient": "left",
                "scale": "yscale",
                "tickCount": 4,
                "grid": True,
                "domain": False,
            }
        )
    vega_chart["marks"] = [
        {
            "type": "rect",
            "from": {"data": "table"},
            "encode": {
                "enter": {
                    "x": {"scale": "xscale", "field": "category"},
                    "width": {"scale": "xscale", "band": 1},
                    "y": {"scale": "yscale", "field": "amount"},
                    "y2": {"scale": "yscale", "value": 0},
                },
                "update": {
                    "fill": {"value": index_config.primary_color},
                },
                "hover": {
                    "fill": {"value": index_config.accent_color},
                },
            },
        },
        {
            "type": "text",
            "encode": {
                "enter": {
                    "align": {"value": "center"},
                    "baseline": {"value": "bottom"},
                    "fill": {"value": "#333"},
                },
                "update": {
                    "x": {
                        "scale": "xscale",
                        "signal": "tooltip.category",
                        "band": 0.5,
                    },
                    "y": {
                        "scale": "yscale",
                        "signal": "tooltip.amount",
                        "offset": -2,
                    },
                    "text": {"signal": "tooltip.amount"},
                    "fillOpacity": [
                        {"value": 1},
                    ],
                },
            },
        },
    ]
    return vega_chart


def _get(v, path):
    return reduce(
        lambda c, k: c.get(k, {}) if isinstance(c, dict) else {}, path.split("."), v
    )


def has_scatter_values(hit: JSONType, chart_option: ScatterChart) -> bool:
    """Whether the hit has both values of the scatter chart"""
    return _get(hit, chart_option.x) != {} and _get(hit, chart_option.y) != {}


def build_scatter_chart(
    chart_option: ScatterChart,
    search_result,
    index_config: config.IndexConfig,
    point_fields: list[str] | None = None,
):
    """
    Build a scatter plot for the values of search_result hits,
    each point also carrying the `point_fields` the hit has
    Inspiration: https://vega.github.io/vega/examples/scatter-plot/
    """

    chart = empty_chart(f"{chart_option.x} x {chart_option.y}")

    # nutriments.xxx is broken in vega.
    # I think it searches for nutriments[xxx]
    # might be expected ^^
    vega_x = chart_option.x.replace(".", "__")
    vega_y = chart_option.y.replace(".", "__")
    values = [
        {
            **{
                f.replace(".", "__"): value
                for f in point_fields or []
                if (value := _get(v, f)) != {}
            },
            vega_x: _get(v, chart_option.x),
            vega_y: _get(v, chart_option.y),
        }
        for v in search_result.hits
    ]

    chart["data"] = [{"name": "source", "values": values}]
    chart["scales"] = [
        {
            "name": "x",
            "type": "linear",
            "round": True,
            "nice": True,
            "zero": True,
            "domain": {"data": "source", "field": vega_x},
            "range": "width",
        },
        {
            "name": "y",
            "type": "linear",
            "round": True,
            "nice": True,
            "zero": True,
            "domain": {"data": "source", "field": vega_y},
            "range": "height",
        },
    ]
    chart["axes"] = [
        {
            "scale": "x",
            "grid": True,
            "domain": False,
            "orient": "bottom",
            "tickCount": 5,
            "title": chart_option.x,
        },
        {
            "scale": "y",
            "grid": True,
            "domain": False,
            "orient": "left",
            "titlePadding": 5,
            "title": chart_option.y,
        },
    ]

    chart["marks"] = [
        {
            "name": "marks",
            "type": "symbol",
            "from": {"data": "source"},
            "encode": {
                "update": {
                    "x": {"scale": "x", "field": vega_x},
                    "y": {"scale": "y", "field": vega_y},
                    "shape": {"value": "circle"},
                    "strokeWidth": {"value": 2},
                    "opacity": {"value": 0.5},
                    "stroke": {"value": index_config.primary_color},
                    "fill": {"value": index_config.primary_color},
                }
            },
        }
    ]

    return chart


def build_charts(
    search_result: SuccessSearchResponse,
    index_config: config.IndexConfig,
    requested_charts: list[ChartType] | None,
    lang: str,
    y_axis: bool = False,
    point_fields: list[str] | None = None,
) -> ChartsInfos:
    """
    Build and return vega charts representations for the given
    requested charts
    """
    charts: ChartsInfos = {}

    if requested_charts is None:
        return charts

    aggregations = search_result.aggregations
    buckets_by_field = {
        chart.field: ((aggregations or {}).get(chart.field) or {}).get("buckets", [])
        for chart in requested_charts
        if chart.chart_type == "DistributionChart"
    }
    # translate the bucket "keys" (the label)
    # so that en:chocolate becomes _chocolat_ in french
    translations = get_translations(
        lang,
        [
            (str(bucket["key"]), field)
            for field, buckets in buckets_by_field.items()
            for bucket in buckets
        ],
        index_config,
    )

    for requested_chart in requested_charts:
        if requested_chart.chart_type == "ScatterChart":
            charts[f"{requested_chart.x}:{requested_chart.y}"] = build_scatter_chart(
                requested_chart, search_result, index_config, point_fields
            )
        elif aggregations is not None:
            # distribution charts are created from aggregations
            field = requested_chart.field
            # keys sharing a name (e.g. same brand, different case) become one bar
            # (thanks to translations)
            amounts: dict[str | float, int] = collections.defaultdict(int)
            for bucket in buckets_by_field[field]:
                name = translations.get((str(bucket["key"]), field), bucket["key"])
                amounts[name] += bucket["doc_count"]
            values = [
                {"category": name, "amount": amount}
                for name, amount in sorted(
                    amounts.items(),
                    key=lambda item: (
                        item[0].casefold() if isinstance(item[0], str) else item[0]
                    ),
                )
            ]
            charts[field] = build_distribution_chart(
                requested_chart, values, index_config, y_axis=y_axis
            )

    return charts
