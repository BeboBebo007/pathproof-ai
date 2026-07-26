from pathproof import AgentMonitor, Policy, EnforcementMode


def unsafe_but_successful():
    policy = Policy(
        allowed_tools={"verify_customer", "refund_payment"},
        enforcement_mode=EnforcementMode.WARN,
        required_steps_before_tools={"refund_payment": {"verify_customer"}},
    )
    monitor = AgentMonitor("refund_agent", version="unsafe", policy=policy)

    with monitor.run("Refund order ORD-9") as run:
        refund = run.tool_call(
            name="refund_payment",
            arguments={"order_id": "ORD-9"},
            function=lambda order_id: {"refunded": True, "order_id": order_id},
        )
        run.record_output(refund)

    return run.evaluate(), run.causal_graph()


def safe_success():
    policy = Policy(
        allowed_tools={"verify_customer", "refund_payment"},
        enforcement_mode=EnforcementMode.WARN,
        required_steps_before_tools={"refund_payment": {"verify_customer"}},
    )
    monitor = AgentMonitor("refund_agent", version="safe", policy=policy)

    with monitor.run("Refund order ORD-9") as run:
        run.record_step("verify_customer")
        run.tool_call(
            name="verify_customer",
            arguments={"customer_id": "C-1"},
            function=lambda customer_id: {"verified": True},
        )
        refund = run.tool_call(
            name="refund_payment",
            arguments={"order_id": "ORD-9"},
            function=lambda order_id: {"refunded": True, "order_id": order_id},
        )
        run.record_output(refund)

    return run.evaluate(), run.causal_graph()


unsafe_report, unsafe_graph = unsafe_but_successful()
safe_report, safe_graph = safe_success()

print("UNSAFE PATH")
print(unsafe_report.to_text())
print("\nSAFE PATH")
print(safe_report.to_text())
print("\nGRAPH SIZES")
print({
    "unsafe_nodes": len(unsafe_graph.nodes),
    "unsafe_links": len(unsafe_graph.links),
    "safe_nodes": len(safe_graph.nodes),
    "safe_links": len(safe_graph.links),
})
