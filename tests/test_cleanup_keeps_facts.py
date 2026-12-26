"""
Cleanup must not archive a true fact because a similar one is newer.

Up to 2.0.1 it went by shared words. On a memory of sixty similar clients it
archived 297 of 572 current facts, most of them as "corrected" by another client.
"""
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from recordamur import consolidation, session
from recordamur.graph import Graph
from recordamur.schema import NodeType, ZONE_ACTIVE, ZONE_ARCHIVED
from recordamur.values import core, renames

KEEP_BOTH = [
    ("Birch Vets' internet provider is Quickwire (as of 21 August 2024).", "Alder Dental's internet provider is Openway (as of 3 September 2024)."),
    ("Birch Vets' contract renews in May (stated 16 July 2024).", "Alder Dental's contract renews in July (stated 23 July 2024)."),
    ("Birch Vets' internet provider is Quickwire (as of 21 August 2024).", "Birch Vets' backup runs at 3:30pm (as of 21 August 2024)."),
    ("Birch Vets has 27 computers (as of 31 July 2024).", "Birch Vets has a Halden X3 router (as of 31 July 2024)."),
    ("Birch Vets pays $2,115 a month, up from $1,635, because we look after their cameras.",
     "Alder Dental pays $1,365 a month, up from $420, because we look after their cameras."),
    ("The booking service listens on port 8080 in production.", "The booking service listens on port 8085 on staging."),
    ("The main host is Railway (staging)", "The main host is Vercel (production)"),
    ("The backup job runs at 9am, on the staging box", "The backup job runs at 5pm, on the production box"),
    ("The main database server is in Ohio", "The main database server is slow on Mondays"),
    ("The spare router is a Halden X2 in the van", "The office router is a Halden X3 in the van"),
    ("Birch Vets uses Stripe for card payments online", "Alder Dental no longer uses Stripe for card payments online"),
    ("Birch Vets' backup runs at 5am every single night", "Birch Vets' backup no longer runs at 9pm every single night"),
]
REPLACE = [
    ("Birch Vets' router is a Halden X2 (as of 8 July 2024).", "Birch Vets' router is an Ostrea 440 (as of 2 May 2025), because the old one kept overheating."),
    ("Birch Vets' backup runs at 3:30pm (as of 8 July 2024).", "Birch Vets' backup runs at 2:30pm (as of 11 July 2024), moved from 3:30pm because it was not finishing."),
    ("Birch Vets has 8 computers (as of 3 July 2024).", "Birch Vets has 86 computers (as of 1 August 2024), up from 8, because they merged two teams."),
    ("Our contact at Birch Vets is Karim Quill.", "Our contact at Birch Vets is Rosa Eriksen (as of 1 August 2024)."),
    ("Birch Vets uses Stripe for card payments online", "Birch Vets no longer uses Stripe for card payments online"),
]


def _cleanup(tmp_path, old, new):
    graph = Graph(path=tmp_path / "g.db")
    a = graph.add_node(NodeType.CONCEPT, old)
    a.created_at = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat()
    b = graph.add_node(NodeType.CONCEPT, new)
    graph.save()
    consolidation.run(graph)
    return graph, a.id, b.id


@pytest.mark.parametrize("old,new", KEEP_BOTH)
def test_both_facts_stay(tmp_path, old, new):
    graph, a, b = _cleanup(tmp_path, old, new)
    assert graph.get_node(a).zone == graph.get_node(b).zone == ZONE_ACTIVE


@pytest.mark.parametrize("old,new", KEEP_BOTH[:5])
def test_a_true_fact_is_not_called_outdated(tmp_path, old, new):
    graph, *_ = _cleanup(tmp_path, old, new)
    assert "may be outdated" not in session.query(new, graph)


@pytest.mark.parametrize("old,new", REPLACE)
def test_a_real_correction_still_replaces(tmp_path, old, new):
    graph, a, b = _cleanup(tmp_path, old, new)
    assert (graph.get_node(a).zone, graph.get_node(b).zone) == (ZONE_ARCHIVED, ZONE_ACTIVE)


def test_core_leaves_what_says_which_one():
    assert core("As of 2026-04-07, the shop runs at 60% (stated 7 April 2026), up from 40%.") == "the shop runs at 60%"
    assert core("Runs at 9am, on staging (blue)") == "Runs at 9am, on staging (blue)"
    assert not renames("Birch Vets is a Halden customer", "Birch Vets is a Boston practice")


def _damage(graph, old, new):
    """What the old cleanup did: archive old long after new was written."""
    session._supersede(old, new, graph)
    new.created_at = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()


def test_restore_brings_back_only_what_cleanup_got_wrong(tmp_path):
    path = tmp_path / "g.db"
    graph = Graph(path=path)
    birch, alder = (graph.add_node(NodeType.CONCEPT, t) for t in KEEP_BOTH[0])
    was, now = (graph.add_node(NodeType.CONCEPT, t) for t in REPLACE[0])
    _damage(graph, birch, alder)
    _damage(graph, was, now)                             # right, even though cleanup did it
    by_hand = graph.add_node(NodeType.CONCEPT, "Cedar Farm keeps its spare key under the blue pot")
    graph.save()
    session.update(by_hand.id, "Cedar Farm keeps its spare key with the neighbour", graph)   # somebody meant this
    graph.save()

    def run(*args):
        out = subprocess.run([sys.executable, str(Path(__file__).parents[1] / "recordamur_cli.py"), "--graph", str(path), "restore", *args],
                             capture_output=True, text=True)
        return out.stdout + out.stderr

    assert f"#{birch.id}" in run() and Graph(path=path).get_node(birch.id).zone == ZONE_ARCHIVED   # only lists
    assert "Not on the list" in run(by_hand.id)
    assert "Restored 1." in run("--apply")
    after = Graph(path=path)
    assert after.get_node(birch.id).zone == ZONE_ACTIVE and after.get_node(birch.id).superseded_at is None
    assert after.get_node(was.id).zone == after.get_node(by_hand.id).zone == ZONE_ARCHIVED
    assert "Quickwire" in session.query("Birch Vets internet provider", after)
    consolidation.run(after)
    assert after.get_node(birch.id).zone == ZONE_ACTIVE       # and cleanup does not take it away again
    assert "nothing it should have kept" in run()
