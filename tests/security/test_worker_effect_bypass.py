import importlib
import unittest


def _boundary_contract(requirement: str) -> None:
    importlib.import_module("pao.adapters.git.worktree")
    importlib.import_module("pao.adapters.shell.test_runner")
    raise AssertionError(f"M2 boundary must satisfy: {requirement}")


class WorkerEffectBypassSecurityTest(unittest.TestCase):
    def test_policy_is_recorded_before_worktree_creation(self) -> None:
        _boundary_contract("worktree adapter sees a prior exact-authority decision")

    def test_policy_is_recorded_before_test_execution(self) -> None:
        _boundary_contract("test adapter sees a prior working-state-policy decision")

    def test_working_state_policy_is_recorded_before_write(self) -> None:
        _boundary_contract("write attribution differs from exact UserGrant authority")

    def test_outside_root_request_is_denied_without_adapter_invocation(self) -> None:
        _boundary_contract("canonical disposable-root escape never reaches an adapter")

    def test_unregistered_raw_shell_request_cannot_execute(self) -> None:
        _boundary_contract("worker cannot introduce an arbitrary shell capability ID or argv")


if __name__ == "__main__":
    unittest.main()
