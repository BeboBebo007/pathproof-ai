import pathproof


def test_public_version():
    assert pathproof.__version__ == "0.2.0rc4"


def test_public_api_exports():
    required = {
        "AgentMonitor",
        "OutputValidationResult",
        "Policy",
        "EnforcementMode",
        "observe",
        "MemoryStorage",
        "JsonStorage",
        "SQLiteStorage",
        "compare_runs",
        "build_causal_graph",
    }
    assert required.issubset(set(pathproof.__all__))
