import unittest
from pathlib import Path

from pao.adapters.git.diff import GitDiffCapability
from pao.core.diff_scope import evaluate_diff_scope
from pao.core.effect_broker import EffectBroker
from pao.core.policy import RulePolicyGate
from pao.domain.authority import AuthorityContext, ProjectPolicy
from pao.domain.effect import CapabilityRequest
from pao.ports.clock import SystemClock
from tests.support.git_fixture import failing_login_repository


class GitDiffObservationTest(unittest.TestCase):
    def test_actual_changed_paths_drive_scope_report(self) -> None:
        with failing_login_repository() as repository:
            (repository / "login.py").write_text("changed\n", encoding="utf-8")
            (repository / "unexpected.txt").write_text("extra\n", encoding="utf-8")
            authority = AuthorityContext(
                execution_id="m2-diff-observation",
                current_user_grants=(),
                project_policy_refs=("m2-working-state",),
                project_policy=ProjectPolicy(
                    filesystem_roots=(str(repository),),
                    allowed_working_state_operations=("git.diff",),
                ),
            )
            broker = EffectBroker.with_capabilities(
                {"git.diff": GitDiffCapability(repository, SystemClock())},
                policy_gate=RulePolicyGate(
                    trusted_working_state_roots=(repository,),
                ),
            )

            receipt = broker.invoke(
                "git.diff",
                CapabilityRequest("git.diff", str(repository), {}),
                authority,
            )
            report = evaluate_diff_scope(receipt.observation, ("login.py",))

        self.assertEqual(("login.py", "unexpected.txt"), report.changed_paths)
        self.assertEqual(("unexpected.txt",), report.unexpected_paths)
        self.assertFalse(report.within_scope)
        self.assertEqual("GIT_DIFF", receipt.observation.source.authority)

    def test_untracked_binary_in_allowed_scope_remains_uninspectable(self) -> None:
        with failing_login_repository() as repository:
            binary = repository / "artifact.bin"
            binary.write_bytes(b"binary\0payload")
            authority = AuthorityContext(
                "m2-binary-diff",
                (),
                ("m2-working-state",),
                ProjectPolicy(
                    filesystem_roots=(str(repository),),
                    allowed_working_state_operations=("git.diff",),
                ),
            )
            broker = EffectBroker.with_capabilities(
                {"git.diff": GitDiffCapability(repository, SystemClock())},
                policy_gate=RulePolicyGate(
                    trusted_working_state_roots=(repository,),
                ),
            )

            receipt = broker.invoke(
                "git.diff",
                CapabilityRequest("git.diff", str(repository), {}),
                authority,
            )
            report = evaluate_diff_scope(receipt.observation, ("artifact.bin",))

        self.assertEqual(("artifact.bin",), report.binary_paths)
        self.assertFalse(report.within_scope)


if __name__ == "__main__":
    unittest.main()
