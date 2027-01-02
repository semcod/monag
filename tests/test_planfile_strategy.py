"""Task templates of a strategy file are not malformed tickets; real tickets without an ID still are."""
import copy
from pathlib import Path

import pytest
import yaml

from monag import resume

# The shape of planfile.yaml in autogrammar/tillm.
STRATEGY = {
    'name': 'Code Quality', 'version': '1.0.0', 'project_type': 'python', 'domain': 'software',
    'goal': 'Reduce technical debt',
    'quality_gates': [{'name': 'Test Suite', 'criteria': ['pytest passes'], 'required': True}],
    'sprints': [{'id': 'code-quality', 'name': 'Sprint', 'objectives': ['Keep tests green'], 'tasks': [
        {'name': 'Fix God Function', 'description': 'Split it.', 'type': 'refactor', 'priority': 'high'},
        {'name': 'Add tests', 'description': 'Cover it.', 'type': 'test', 'priority': 'normal'},
    ]}],
}


def diagnose(root, data, name='planfile.yaml'):
    file = root / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(yaml.safe_dump(data))
    tickets, _, failures = resume.planfile(root)
    blocking, warnings = resume.classify_diagnostics(failures, tickets, [], root, [])
    return tickets, blocking, warnings


def test_strategy_templates_are_reported_and_do_not_block(tmp_path: Path):
    tickets, blocking, warnings = diagnose(tmp_path, STRATEGY)
    assert tickets == [] and blocking == []
    assert [str(w) for w in warnings] == [
        f'{tmp_path}/planfile.yaml: strategy with 2 task template(s), no tickets']


def test_tickets_of_the_store_stay_visible_next_to_a_strategy(tmp_path: Path):
    store = tmp_path / '.planfile/sprints/current.yaml'
    store.parent.mkdir(parents=True)
    store.write_text('tickets:\n  T-1: {status: open, priority: high}\n')
    tickets, blocking, _ = diagnose(tmp_path, STRATEGY)
    assert [ticket['id'] for ticket in tickets] == ['T-1']
    assert blocking == []


def _with(change):
    data = copy.deepcopy(STRATEGY)
    change(data)
    return data


@pytest.mark.parametrize('data', [
    _with(lambda d: d['sprints'][0]['tasks'][0].update(id='T-1')),
    _with(lambda d: d['sprints'][0]['tasks'][0].update(status='open')),
    _with(lambda d: d['sprints'][0]['tasks'][0].update(sync={'github': {'id': 7}})),
    _with(lambda d: d['sprints'][0].update(tickets=d['sprints'][0].pop('tasks'))),
    _with(lambda d: d.update(tickets=[{'name': 'No ID'}])),
    _with(lambda d: d.update(tasks=[{'name': 'No ID'}])),
    _with(lambda d: d.pop('goal')),
    _with(lambda d: d.update(name='')),
], ids=['one-id', 'status', 'sync', 'sprint-tickets', 'root-tickets', 'root-tasks', 'no-goal', 'no-name'])
def test_a_file_that_is_not_only_a_strategy_still_blocks(tmp_path: Path, data):
    _, blocking, _ = diagnose(tmp_path, data)
    assert any('ticket without stable ID omitted' in error for error in blocking)


@pytest.mark.parametrize('name', ['tickets.planfile.yaml', '.planfile/sprints/current.yaml'])
def test_a_ticket_store_is_never_a_strategy(tmp_path: Path, name):
    _, blocking, warnings = diagnose(tmp_path, STRATEGY, name)
    assert len(blocking) == 2 and warnings == []
