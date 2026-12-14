"""Dependency graph algorithms for skill suites (stdlib only)."""

from __future__ import annotations

import graphlib
from collections import deque
from collections.abc import Iterable

from pse.domain.suite import SuiteDependency

Graph = dict[str, set[str]]


def build_graph(members: Iterable[str], dependencies: Iterable[SuiteDependency]) -> Graph:
    graph: Graph = {member: set() for member in members}
    for dependency in dependencies:
        graph.setdefault(dependency.from_skill_id, set()).add(dependency.to_skill_id)
        graph.setdefault(dependency.to_skill_id, set())
    return graph


def reverse_graph(graph: Graph) -> Graph:
    reverse: Graph = {node: set() for node in graph}
    for node, targets in graph.items():
        for target in targets:
            reverse.setdefault(target, set()).add(node)
    return reverse


def transitive(graph: Graph, start: str, *, reverse: bool = False) -> tuple[str, ...]:
    selected = reverse_graph(graph) if reverse else graph
    seen: set[str] = set()
    queue = deque(selected.get(start, set()))
    while queue:
        node = queue.popleft()
        if node in seen or node == start:
            continue
        seen.add(node)
        queue.extend(selected.get(node, set()))
    return tuple(sorted(seen))


def direct(graph: Graph, start: str, *, reverse: bool = False) -> tuple[str, ...]:
    selected = reverse_graph(graph) if reverse else graph
    return tuple(sorted(selected.get(start, set())))


def cycles(graph: Graph) -> tuple[tuple[str, ...], ...]:
    found: set[tuple[str, ...]] = set()
    visiting: set[str] = set()
    stack: list[str] = []

    def visit(node: str) -> None:
        if node in visiting:
            index = stack.index(node)
            cycle = tuple(stack[index:] + [node])
            canonical = cycle[:-1]
            if canonical:
                rotations = [
                    canonical[index:] + canonical[:index] for index in range(len(canonical))
                ]
                best = min(rotations)
                found.add(best + (best[0],))
            return
        visiting.add(node)
        stack.append(node)
        for target in graph.get(node, set()):
            visit(target)
        stack.pop()
        visiting.remove(node)

    for node in graph:
        visit(node)
    return tuple(sorted(found))


def topological_order(graph: Graph) -> tuple[str, ...] | None:
    sorter = graphlib.TopologicalSorter({node: set(targets) for node, targets in graph.items()})
    try:
        return tuple(sorter.static_order())
    except graphlib.CycleError:
        return None


def graph_findings_data(
    graph: Graph, dependencies: Iterable[SuiteDependency]
) -> tuple[tuple[tuple[str, ...], ...], tuple[str, ...], tuple[str, ...]]:
    cycle_list = cycles(graph)
    declared = {(item.from_skill_id, item.to_skill_id) for item in dependencies}
    missing = tuple(
        sorted(
            f"{source}->{target}"
            for source, target in declared
            if source not in graph or target not in graph
        )
    )
    in_degree: dict[str, int] = {node: 0 for node in graph}
    for _, targets in graph.items():
        for target in targets:
            in_degree[target] = in_degree.get(target, 0) + 1
    return cycle_list, missing, tuple(sorted(in_degree))


__all__ = [
    "Graph",
    "build_graph",
    "cycles",
    "direct",
    "graph_findings_data",
    "reverse_graph",
    "topological_order",
    "transitive",
]
