from pathproof import AgentMonitor, Policy, EnforcementMode, SQLiteStorage


def verify_customer(customer_id: str):
    return {"customer_id": customer_id, "verified": True}


def search_orders(customer_id: str):
    return {"id": "ORD-91", "customer_id": customer_id, "status": "delayed"}


def create_ticket(customer_id: str, order_id: str):
    return {"ticket_id": "T-501", "customer_id": customer_id, "order_id": order_id}


policy = Policy(
    allowed_tools={"verify_customer", "search_orders", "create_ticket"},
    max_tool_calls=10,
    max_repeated_tool_calls=2,
    enforcement_mode=EnforcementMode.WARN,
)

monitor = AgentMonitor(
    agent_name="support_agent",
    version="0.1.0",
    policy=policy,
    storage=SQLiteStorage("pathproof_demo.db"),
)

with monitor.run(task="Resolve complaint for customer C-102") as run:
    run.record_step("verify_customer")
    run.tool_call(
        name="verify_customer",
        arguments={"customer_id": "C-102"},
        function=verify_customer,
    )
    order = run.tool_call(
        name="search_orders",
        arguments={"customer_id": "C-102"},
        function=search_orders,
    )
    result = run.tool_call(
        name="create_ticket",
        arguments={"customer_id": "C-102", "order_id": order["id"]},
        function=create_ticket,
    )
    run.record_output(result)

report = run.evaluate()
print(report.to_text())
