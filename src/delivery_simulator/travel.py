"""Travel-time models. Coordinates are miles; results are simulated minutes."""

import math
import heapq
from dataclasses import dataclass
from typing import Protocol

from .models import Position


@dataclass(frozen=True)
class Route:
    waypoints: tuple[Position, ...]
    distance_miles: float
    duration_minutes: float


class TravelTime(Protocol):
    def route(self, start: Position, end: Position) -> Route: ...
    def miles(self, start: Position, end: Position) -> float: ...
    def minutes(self, start: Position, end: Position) -> float: ...


class EuclideanTravelTime:
    def __init__(self, speed_mph: float = 15.0) -> None:
        if not math.isfinite(speed_mph) or speed_mph <= 0:
            raise ValueError("speed_mph must be finite and positive")
        self.speed_mph = speed_mph

    def miles(self, start: Position, end: Position) -> float:
        return math.hypot(end.x - start.x, end.y - start.y)

    def minutes(self, start: Position, end: Position) -> float:
        return self.miles(start, end) / self.speed_mph * 60

    def route(self, start: Position, end: Position) -> Route:
        distance = self.miles(start, end)
        return Route((start, end), distance, distance / self.speed_mph * 60)


class GridRoadTravelTime:
    """Shortest travel on a one-mile square street grid using Dijkstra."""

    def __init__(self, city_size_miles: int = 10, speed_mph: float = 15.0) -> None:
        if not isinstance(city_size_miles, int) or city_size_miles <= 0:
            raise ValueError("city size must be a positive integer")
        if not math.isfinite(speed_mph) or speed_mph <= 0:
            raise ValueError("speed_mph must be finite and positive")
        self.city_size_miles = city_size_miles
        self.speed_mph = speed_mph
        self._cache: dict[tuple[int, int], tuple[
            dict[tuple[int, int], float], dict[tuple[int, int], tuple[int, int]]
        ]] = {}

    def _node(self, point: Position) -> tuple[int, int]:
        if (not math.isfinite(point.x) or not math.isfinite(point.y)
                or not float(point.x).is_integer() or not float(point.y).is_integer()
                or not 0 <= point.x <= self.city_size_miles
                or not 0 <= point.y <= self.city_size_miles):
            raise ValueError("road-grid positions must be city intersections")
        return int(point.x), int(point.y)

    def _shortest_paths(self, source: tuple[int, int]) -> tuple[
        dict[tuple[int, int], float], dict[tuple[int, int], tuple[int, int]]
    ]:
        if source in self._cache:
            return self._cache[source]
        distances = {source: 0.0}
        previous: dict[tuple[int, int], tuple[int, int]] = {}
        queue = [(0.0, source)]
        while queue:
            distance, node = heapq.heappop(queue)
            if distance != distances[node]:
                continue
            x, y = node
            neighbors = sorted((nx, ny) for nx, ny in (
                (x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)
            ) if 0 <= nx <= self.city_size_miles and 0 <= ny <= self.city_size_miles)
            for neighbor in neighbors:
                candidate = distance + 1.0
                if candidate < distances.get(neighbor, math.inf):
                    distances[neighbor] = candidate
                    previous[neighbor] = node
                    heapq.heappush(queue, (candidate, neighbor))
        self._cache[source] = distances, previous
        return distances, previous

    def route(self, start: Position, end: Position) -> Route:
        source, target = self._node(start), self._node(end)
        distances, previous = self._shortest_paths(source)
        path = [target]
        while path[-1] != source:
            path.append(previous[path[-1]])
        path.reverse()
        distance = distances[target]
        return Route(tuple(Position(x, y) for x, y in path),
                     distance, distance / self.speed_mph * 60)

    def miles(self, start: Position, end: Position) -> float:
        return self.route(start, end).distance_miles

    def minutes(self, start: Position, end: Position) -> float:
        return self.route(start, end).duration_minutes
