"""The approval bench covers every operation that can wait for a decision."""

from groundcontrol.ir.models import ApprovalStatus
from tests.approval_cases import seed_project, seed_requests


def test_every_approval_operation_has_a_case(tmp_path) -> None:
    engine = seed_project(tmp_path, dependents=2)
    cases = seed_requests(engine)
    requests = [engine.approvals.get_request(case.approval_id) for case in cases.values()]
    assert all(request.status == ApprovalStatus.pending for request in requests)
    assert {request.action.operation for request in requests} == set(engine.approvals._executors)
