#!/usr/bin/env python3
"""Simulador do TNT Run combinatório, com busca exata e heurística.

Somente biblioteca padrão. Exemplos de uso:

    python3 tnt_run.py toy --trace
    python3 tnt_run.py play --a search --b greedy --depth 4
    python3 tnt_run.py experiment --max-n 7 --graphs 2 --csv resultados.csv

Convenção dos valores: +1 = vitória do jogador DA VEZ; -1 = derrota.
A busca exata não usa memoização nem armazena a árvore: apenas o ramo atual
fica na pilha de recursão, como no argumento de pertinência a PSPACE.
"""

from __future__ import annotations

import argparse
import csv
import math
import random
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

Player = int  # 0 = A, 1 = B
Heuristic = Callable[["Game", "State"], float]


@dataclass(frozen=True)
class State:
    """Posição imutável: blocos livres, posições de A/B e jogador da vez."""

    remaining: frozenset[str]
    positions: tuple[str, str]
    turn: Player

    @property
    def current_vertex(self) -> str:
        return self.positions[self.turn]


@dataclass
class SearchStats:
    nodes: int = 0
    terminals: int = 0
    cutoffs: int = 0
    max_depth: int = 0


@dataclass
class SearchOutcome:
    value: float
    stats: SearchStats
    seconds: float


class Game:
    """Arena estática; State guarda tudo o que muda durante a partida."""

    def __init__(self, vertices: Iterable[str], edges: Iterable[tuple[str, str]]):
        self.adjacency = {vertex: set() for vertex in vertices}
        for u, v in edges:
            if u == v:
                raise ValueError("Laços não são permitidos.")
            if u not in self.adjacency or v not in self.adjacency:
                raise ValueError(f"Aresta com vértice desconhecido: {(u, v)}")
            self.adjacency[u].add(v)
            self.adjacency[v].add(u)

    @property
    def edge_count(self) -> int:
        return sum(map(len, self.adjacency.values())) // 2

    def initial_state(self, start_a: str, start_b: str) -> State:
        if start_a == start_b:
            raise ValueError("As posições iniciais devem ser distintas.")
        if start_a not in self.adjacency or start_b not in self.adjacency:
            raise ValueError("Posição inicial fora do grafo.")
        remaining = frozenset(self.adjacency) - {start_a, start_b}
        return State(remaining, (start_a, start_b), turn=0)

    def legal_moves(self, state: State) -> tuple[str, ...]:
        return tuple(sorted(self.adjacency[state.current_vertex] & state.remaining))

    def is_terminal(self, state: State) -> bool:
        return not self.legal_moves(state)

    def winner(self, state: State) -> Player | None:
        """Retorna o vencedor em um terminal; em outras posições, None."""
        return 1 - state.turn if self.is_terminal(state) else None

    def apply_move(self, state: State, destination: str) -> State:
        if destination not in self.legal_moves(state):
            raise ValueError(f"Movimento ilegal: {destination} em {state}")
        positions = list(state.positions)
        positions[state.turn] = destination
        return State(
            remaining=state.remaining - {destination},
            positions=(positions[0], positions[1]),
            turn=1 - state.turn,
        )


def area_heuristic(game: Game, state: State) -> float:
    """Diferença normalizada de área alcançável, na perspectiva da vez."""

    def reachable(player: Player) -> int:
        seen: set[str] = set()
        stack = [state.positions[player]]
        while stack:
            vertex = stack.pop()
            for neighbor in game.adjacency[vertex] & state.remaining:
                if neighbor not in seen:
                    seen.add(neighbor)
                    stack.append(neighbor)
        return len(seen)

    own = reachable(state.turn)
    opponent = reachable(1 - state.turn)
    return 0.0 if own + opponent == 0 else (own - opponent) / (own + opponent)


def search(
    game: Game,
    state: State,
    *,
    depth: int | None = None,
    prune: bool = True,
    heuristic: Heuristic = area_heuristic,
    order_moves: bool = False,
    trace: bool = False,
) -> SearchOutcome:
    """Negamax com DFS. depth=None produz o valor exato da posição.

    Não há cache nem tabela de transposição. O histórico opcional é impresso,
    e não guardado; use trace somente em árvores pequenas.
    """

    stats = SearchStats()

    def log(level: int, message: str) -> None:
        if trace:
            print("  " * level + message)

    def ordered_moves(current: State) -> tuple[str, ...]:
        moves = game.legal_moves(current)
        if not order_moves:
            return moves

        def key(move: str) -> tuple[float, str]:
            child = game.apply_move(current, move)
            if game.is_terminal(child):
                return (-math.inf, move)  # Vitórias imediatas primeiro.
            # O filho é avaliado na perspectiva do adversário: menor é melhor.
            return (area_heuristic(game, child), move)

        return tuple(sorted(moves, key=key))

    def visit(
        current: State,
        remaining_depth: int | None,
        alpha: float,
        beta: float,
        level: int,
    ) -> float:
        stats.nodes += 1
        stats.max_depth = max(stats.max_depth, level)
        player = "AB"[current.turn]
        log(
            level,
            f"{player}: A@{current.positions[0]} B@{current.positions[1]} "
            f"R={sorted(current.remaining)}",
        )

        moves = ordered_moves(current)
        if not moves:
            stats.terminals += 1
            log(level, f"{player} sem movimentos => -1")
            return -1
        if remaining_depth == 0:
            value = heuristic(game, current)
            log(level, f"avaliação h={value:+.3f}")
            return value

        best = -math.inf
        for move in moves:
            child = game.apply_move(current, move)
            child_depth = None if remaining_depth is None else remaining_depth - 1
            log(level, f"{player} escolhe {move}")
            value = -visit(child, child_depth, -beta, -alpha, level + 1)
            log(level, f"{move} vale {value:+.3f} para {player}")
            best = max(best, value)

            if prune:
                alpha = max(alpha, best)
                if alpha >= beta:
                    stats.cutoffs += 1
                    log(level, f"poda alfa-beta em {player}")
                    break

        return best

    started = time.perf_counter()
    value = visit(state, depth, -math.inf, math.inf, 0)
    return SearchOutcome(value, stats, time.perf_counter() - started)


def choose_move(
    agent: str,
    game: Game,
    state: State,
    rng: random.Random,
    depth: int,
) -> str:
    """Política usada nas partidas: random, greedy ou search."""
    moves = game.legal_moves(state)
    if not moves:
        raise ValueError("Não há movimento para escolher.")
    if agent == "random":
        return rng.choice(moves)

    best_move = moves[0]
    best_value = -math.inf
    for move in moves:
        child = game.apply_move(state, move)
        if agent == "greedy":
            value = math.inf if game.is_terminal(child) else -area_heuristic(game, child)
        else:
            outcome = search(game, child, depth=max(0, depth - 1), prune=True)
            value = -outcome.value
        if value > best_value:
            best_move, best_value = move, value
    return best_move


def play_match(
    game: Game,
    state: State,
    agent_a: str,
    agent_b: str,
    *,
    depth: int = 4,
    seed: int = 0,
    show: bool = True,
) -> Player:
    """Joga uma partida completa e retorna 0 (A) ou 1 (B)."""
    rng = random.Random(seed)
    agents = (agent_a, agent_b)
    if show:
        print(render_state(game, state))

    while not game.is_terminal(state):
        player = state.turn
        move = choose_move(agents[player], game, state, rng, depth)
        if show:
            print(f"{'AB'[player]} ({agents[player]}) joga {move}\n")
        state = game.apply_move(state, move)
        if show:
            print(render_state(game, state))

    winner = game.winner(state)
    assert winner is not None
    if show:
        print(f"Vencedor: {'AB'[winner]}")
    return winner


def toy_game() -> tuple[Game, State]:
    """Exemplo do artigo: x-a-c-b, com A em a e B em b."""
    game = Game("abcx", [("a", "x"), ("a", "c"), ("b", "c")])
    return game, game.initial_state("a", "b")


def render_state(game: Game, state: State) -> str:
    """Visualização textual; o exemplo toy recebe um desenho especial."""
    lines: list[str] = []
    is_toy = (
        set(game.adjacency) == {"a", "b", "c", "x"}
        and game.adjacency["a"] == {"c", "x"}
        and game.adjacency["b"] == {"c"}
        and game.adjacency["c"] == {"a", "b"}
        and game.adjacency["x"] == {"a"}
    )
    if is_toy:
        def cell(vertex: str) -> str:
            for player, name in enumerate("AB"):
                if state.positions[player] == vertex:
                    return f"{vertex}({name})"
            return vertex if vertex in state.remaining else "·"

        lines.extend(
            [
                f"    {cell('x'):<7}       {cell('b'):<7}",
                "    |             |",
                f"    {cell('a'):<7}-------{cell('c'):<7}",
            ]
        )
    else:
        for vertex in sorted(game.adjacency):
            lines.append(f"  {vertex}: {', '.join(sorted(game.adjacency[vertex]))}")

    lines.append(f"Vez: {'AB'[state.turn]} | Disponíveis: {sorted(state.remaining)}")
    lines.append(f"Movimentos legais: {list(game.legal_moves(state))}")
    return "\n".join(lines)


def random_connected_game(rng: random.Random, n: int, density: float) -> Game:
    """Gera um caminho e acrescenta arestas; portanto, sempre é conexo."""
    vertices = [f"v{i}" for i in range(n)]
    edges = {(f"v{i}", f"v{i + 1}") for i in range(n - 1)}
    for i in range(n):
        for j in range(i + 2, n):
            if rng.random() < density:
                edges.add((f"v{i}", f"v{j}"))
    return Game(vertices, edges)


def run_experiments(args: argparse.Namespace) -> None:
    if args.max_n < 4 or args.graphs < 1:
        raise ValueError("Use --max-n >= 4 e --graphs >= 1.")
    if not 0 <= args.density <= 1:
        raise ValueError("A densidade deve estar entre 0 e 1.")

    rng = random.Random(args.seed)
    rows: list[dict[str, object]] = []

    for n in range(4, args.max_n + 1):
        for sample in range(args.graphs):
            game = random_connected_game(rng, n, args.density)
            state = game.initial_state("v0", f"v{n - 1}")
            plain = search(game, state, prune=False, order_moves=args.order)
            pruned = search(game, state, prune=True, order_moves=args.order)
            if plain.value != pruned.value:
                raise AssertionError("Minimax e alfa-beta retornaram valores diferentes.")

            row: dict[str, object] = {
                "n": n,
                "sample": sample,
                "edges": game.edge_count,
                "winner": "A" if plain.value == 1 else "B",
                "plain_nodes": plain.stats.nodes,
                "ab_nodes": pruned.stats.nodes,
                "cutoffs": pruned.stats.cutoffs,
                "plain_seconds": f"{plain.seconds:.8f}",
                "ab_seconds": f"{pruned.seconds:.8f}",
                "max_depth": plain.stats.max_depth,
            }
            rows.append(row)
            print(
                f"n={n} grafo={sample} arestas={game.edge_count:2d} "
                f"vencedor={row['winner']} | nós {plain.stats.nodes:5d} -> "
                f"{pruned.stats.nodes:5d} | podas={pruned.stats.cutoffs:3d} | "
                f"tempo {plain.seconds:.4f}s -> {pruned.seconds:.4f}s"
            )

    if args.csv:
        with Path(args.csv).open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        print(f"\nCSV salvo em {args.csv}")


def run_toy(args: argparse.Namespace) -> None:
    game, state = toy_game()
    print(render_state(game, state))
    print("\nBusca exata sem poda:")
    plain = search(game, state, prune=False)
    print(f"valor={plain.value:+.0f}; estatísticas={plain.stats}")

    print("\nBusca exata com alfa-beta:")
    pruned = search(game, state, prune=True, trace=args.trace)
    print(f"valor={pruned.value:+.0f}; estatísticas={pruned.stats}")
    assert plain.value == pruned.value == 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    toy = subparsers.add_parser("toy", help="mostra o exemplo e resolve a posição")
    toy.add_argument("--trace", action="store_true", help="imprime a árvore da busca")
    toy.set_defaults(function=run_toy)

    play = subparsers.add_parser("play", help="simula uma partida entre agentes")
    play.add_argument("--a", choices=("random", "greedy", "search"), default="search")
    play.add_argument("--b", choices=("random", "greedy", "search"), default="greedy")
    play.add_argument("--depth", type=int, default=4)
    play.add_argument("--seed", type=int, default=0)
    play.add_argument("--nodes", type=int, default=0, help="0 usa o exemplo toy")
    play.add_argument("--density", type=float, default=0.25)
    play.set_defaults(
        function=lambda args: play_random_or_toy(args)
    )

    experiment = subparsers.add_parser("experiment", help="compara busca com e sem poda")
    experiment.add_argument("--max-n", type=int, default=7)
    experiment.add_argument("--graphs", type=int, default=2)
    experiment.add_argument("--density", type=float, default=0.25)
    experiment.add_argument("--seed", type=int, default=0)
    experiment.add_argument("--order", action="store_true", help="ordena movimentos por área")
    experiment.add_argument("--csv", help="arquivo opcional para salvar os resultados")
    experiment.set_defaults(function=run_experiments)
    return parser


def play_random_or_toy(args: argparse.Namespace) -> None:
    if args.depth < 1:
        raise ValueError("A profundidade deve ser positiva.")
    if not 0 <= args.density <= 1:
        raise ValueError("A densidade deve estar entre 0 e 1.")
    if args.nodes == 0:
        game, state = toy_game()
    else:
        if args.nodes < 2:
            raise ValueError("Use pelo menos dois vértices.")
        game = random_connected_game(random.Random(args.seed), args.nodes, args.density)
        state = game.initial_state("v0", f"v{args.nodes - 1}")
    play_match(game, state, args.a, args.b, depth=args.depth, seed=args.seed)


def main() -> None:
    args = build_parser().parse_args()
    args.function(args)


if __name__ == "__main__":
    main()
