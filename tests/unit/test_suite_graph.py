from __future__ import annotations

from pse.application.suite.graph import (
    build_graph,
    cycles,
    direct,
    graph_findings_data,
    reverse_graph,
    topological_order,
    transitive,
)
from pse.domain.suite import SuiteDependency


def test_graph_helpers_cover_chains_reverse_and_cycles() -> None:
    graph = build_graph(
        ("alpha", "beta", "gamma"),
        (
            SuiteDependency(from_skill_id="alpha", to_skill_id="beta"),
            SuiteDependency(from_skill_id="beta", to_skill_id="gamma"),
        ),
    )
    assert reverse_graph(graph) == {
        "alpha": set(),
        "beta": {"alpha"},
        "gamma": {"beta"},
    }
    assert transitive(graph, "alpha") == ("beta", "gamma")
    assert transitive(graph, "gamma", reverse=True) == ("alpha", "beta")
    assert direct(graph, "alpha") == ("beta",)
    assert direct(graph, "gamma", reverse=True) == ("beta",)
    assert topological_order(graph) == ("gamma", "beta", "alpha")

    cyclic = build_graph(
        ("alpha", "beta"),
        (
            SuiteDependency(from_skill_id="alpha", to_skill_id="beta"),
            SuiteDependency(from_skill_id="beta", to_skill_id="alpha"),
        ),
    )
    assert cycles(cyclic) == (("alpha", "beta", "alpha"),)
    assert topological_order(cyclic) is None
    self_loop = {"alpha": {"alpha"}}
    assert cycles(self_loop) == (("alpha", "alpha"),)


def test_graph_findings_data_reports_missing_edges() -> None:
    graph = build_graph(("alpha",), ())
    dependencies = (SuiteDependency(from_skill_id="alpha", to_skill_id="beta"),)
    cycle_list, missing, nodes = graph_findings_data(graph, dependencies)
    assert cycle_list == ()
    assert missing == ("alpha->beta",)
    assert nodes == ("alpha",)
