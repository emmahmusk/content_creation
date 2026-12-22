"""Measure Django route time, database work, and outbound connections separately.

Run with: python scripts/profile_routes.py
Uses the local database and makes only GET requests.
"""

import os
import socket
import sys
from contextlib import contextmanager
from pathlib import Path
from time import perf_counter


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402


ROUTES = (
    "/",
    "/creators-brands/",
    "/creators-brands/collaboration-ideas/community/",
    "/creators-brands/brands/regulatory-guide/",
)


@contextmanager
def count_connections():
    connections = []
    original = socket.socket.connect

    def measured_connect(sock, address):
        started = perf_counter()
        try:
            return original(sock, address)
        finally:
            connections.append((address, (perf_counter() - started) * 1000))

    socket.socket.connect = measured_connect
    try:
        yield connections
    finally:
        socket.socket.connect = original


def profile(client, route):
    queries = []

    def measured_query(execute, sql, params, many, context):
        started = perf_counter()
        try:
            return execute(sql, params, many, context)
        finally:
            queries.append((perf_counter() - started) * 1000)

    with connection.execute_wrapper(measured_query), count_connections() as outbound:
        started = perf_counter()
        response = client.get(route)
        elapsed = (perf_counter() - started) * 1000
    return response.status_code, elapsed, len(queries), sum(queries), len(outbound), sum(item[1] for item in outbound)


def main():
    client = Client(HTTP_HOST="localhost")
    print("route | status | server ms | queries | DB ms | outbound connects | connect ms")
    for route in ROUTES:
        profile(client, route)  # warm template and application caches
        status, server_ms, queries, db_ms, connects, connect_ms = profile(client, route)
        print(f"{route} | {status} | {server_ms:.1f} | {queries} | {db_ms:.1f} | {connects} | {connect_ms:.1f}")


if __name__ == "__main__":
    main()
