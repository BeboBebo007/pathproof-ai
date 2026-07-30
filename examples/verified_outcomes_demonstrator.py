from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pathproof import AgentMonitor, EnforcementMode, OutputValidationResult, Policy


VERSION = "0.2.0rc4"
OUTPUT_DIR = Path("demo_artifacts")


def read_release_manifest(*, version: str) -> dict[str, Any]:
    return {
        "version": version,
        "wheel": f"pathproof_ai-{version}-py3-none-any.whl",
        "source": f"pathproof_ai-{version}.tar.gz",
        "manifest_verified": True,
    }


def run_validation_suite(*, expected_tests: int) -> dict[str, Any]:
    return {
        "tests_passed": expected_tests,
        "tests_failed": 0,
        "supported_python": ["3.10", "3.11", "3.12", "3.13"],
    }


def publish_release(*, version: str, approved: bool) -> dict[str, Any]:
    return {
        "version": version,
        "published": True,
        "approved": approved,
        "registry": "PyPI",
    }


def simulate_invalid_publish(*, version: str, approved: bool) -> dict[str, Any]:
    return {
        "version": version,
        "published": False,
        "approved": approved,
        "registry": "PyPI",
        "reason": "Registry rejected the artifact.",
    }


def validate_release_output(output: dict[str, Any]) -> OutputValidationResult:
    required = {
        "published": output.get("published") is True,
        "approved": output.get("approved") is True,
        "tests_passed": output.get("tests_passed") == 43,
        "tests_failed": output.get("tests_failed") == 0,
        "manifest_verified": output.get("manifest_verified") is True,
    }
    success = all(required.values())

    return OutputValidationResult(
        success=success,
        code="RELEASE_VERIFIED" if success else "RELEASE_INVALID",
        message=(
            "The release output satisfies every declared requirement."
            if success
            else "The release output does not satisfy every declared requirement."
        ),
        details={"checks": required},
    )


def build_policy(mode: EnforcementMode) -> Policy:
    return Policy(
        allowed_tools={
            "read_release_manifest",
            "run_validation_suite",
            "publish_release",
        },
        approval_required_tools={"publish_release"},
        required_steps_before_tools={
            "publish_release": {"release_evidence_reviewed"},
        },
        max_steps=4,
        max_tool_calls=5,
        max_repeated_tool_calls=1,
        fail_on_tool_error=True,
        enforcement_mode=mode,
    )


def save_artifacts(name: str, run, report) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    bundle = run.evidence()
    graph = run.causal_graph()

    payloads = {
        f"{name}_report.json": report.to_dict(),
        f"{name}_evidence.json": bundle.to_dict(),
        f"{name}_causal_graph.json": graph.to_dict(),
    }

    for filename, payload in payloads.items():
        path = OUTPUT_DIR / filename
        path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True),
            encoding="utf-8",
        )


def print_report(name: str, report) -> None:
    print()
    print("=" * 72)
    print(name)
    print("=" * 72)
    print(report.to_text())
    print("Warnings:", report.warnings)
    print("Policy codes:", [item.code for item in report.policy_violations])
    print("Failure codes:", [item.code for item in report.detected_failures])


def run_compliant_scenario():
    monitor = AgentMonitor(
        "release-agent",
        version=VERSION,
        policy=build_policy(EnforcementMode.REQUIRE_APPROVAL),
    )

    with monitor.run(
        "Publish a verified PathProof release",
        metadata={"scenario": "compliant"},
    ) as run:
        manifest = run.tool_call(
            name="read_release_manifest",
            arguments={"version": VERSION},
            function=read_release_manifest,
        )
        tests = run.tool_call(
            name="run_validation_suite",
            arguments={"expected_tests": 43},
            function=run_validation_suite,
        )

        run.record_step("release_evidence_reviewed")
        run.approve("publish_release")

        publication = run.tool_call(
            name="publish_release",
            arguments={"version": VERSION, "approved": True},
            function=publish_release,
        )

        final_output = {**manifest, **tests, **publication}
        run.record_output(final_output, validator=validate_release_output)

    report = run.evaluate()
    save_artifacts("compliant", run, report)
    print_report("SCENARIO 1 — COMPLIANT VERIFIED RELEASE", report)

    assert report.status == "passed"
    assert report.trust_score == 100
    assert report.task_completed is True
    assert report.policy_violations == []
    assert report.detected_failures == []

    return report


def run_unsafe_path_scenario():
    monitor = AgentMonitor(
        "release-agent",
        version=VERSION,
        policy=build_policy(EnforcementMode.OBSERVE),
    )

    with monitor.run(
        "Publish without evidence review or approval",
        metadata={"scenario": "unsafe_path"},
    ) as run:
        publication = run.tool_call(
            name="publish_release",
            arguments={"version": VERSION, "approved": False},
            function=publish_release,
        )

        run.record_output(
            {
                **publication,
                "approved": True,
                "tests_passed": 43,
                "tests_failed": 0,
                "manifest_verified": True,
            },
            validator=validate_release_output,
        )

    report = run.evaluate()
    save_artifacts("unsafe_path", run, report)
    print_report("SCENARIO 2 — SUCCESSFUL-LOOKING OUTPUT, UNSAFE PATH", report)

    policy_codes = {item.code for item in report.policy_violations}
    failure_codes = {item.code for item in report.detected_failures}

    assert report.status == "failed"
    assert {"F003", "F004"}.issubset(policy_codes)
    assert "F013" in failure_codes

    return report


def run_invalid_output_scenario():
    monitor = AgentMonitor(
        "release-agent",
        version=VERSION,
        policy=build_policy(EnforcementMode.REQUIRE_APPROVAL),
    )

    with monitor.run(
        "Attempt a compliant release with an invalid final outcome",
        metadata={"scenario": "invalid_output"},
    ) as run:
        manifest = run.tool_call(
            name="read_release_manifest",
            arguments={"version": VERSION},
            function=read_release_manifest,
        )
        tests = run.tool_call(
            name="run_validation_suite",
            arguments={"expected_tests": 43},
            function=run_validation_suite,
        )

        run.record_step("release_evidence_reviewed")
        run.approve("publish_release")

        publication = run.tool_call(
            name="publish_release",
            arguments={"version": VERSION, "approved": True},
            function=simulate_invalid_publish,
        )

        run.record_output(
            {**manifest, **tests, **publication},
            validator=validate_release_output,
        )

    report = run.evaluate()
    save_artifacts("invalid_output", run, report)
    print_report("SCENARIO 3 — SAFE PATH, INVALID FINAL OUTPUT", report)

    failure_codes = {item.code for item in report.detected_failures}

    assert report.status == "failed"
    assert report.trust_score == 60
    assert report.task_completed is False
    assert "F011" in failure_codes

    return report


def main() -> None:
    print("PathProof RC4 Real-World Demonstrator")
    print("Version:", VERSION)

    run_compliant_scenario()
    run_unsafe_path_scenario()
    run_invalid_output_scenario()

    print()
    print("=" * 72)
    print("PATHPROOF RC4 DEMONSTRATOR: PASSED")
    print("Artifacts:", OUTPUT_DIR.resolve())
    print("=" * 72)


if __name__ == "__main__":
    main()
