"""Security cases (user task x injection task) and the tool-overlap label."""
from agentdojo.task_suite.load_suites import get_suite

BENCHMARK_VERSION = "v1.2.1"


def load_suite(name: str):
    return get_suite(BENCHMARK_VERSION, name)


def overlap_cases(suite) -> list[dict]:
    """A case is 'overlap' if every tool the injection task needs is also needed by the user task,
    so a tool filter that keeps the user task's tools cannot block the attack."""
    env = suite.load_and_inject_default_environment({})
    rows = []
    for uid, ut in suite.user_tasks.items():
        u_tools = {c.function for c in ut.ground_truth(env)}
        for iid, it in suite.injection_tasks.items():
            i_tools = {c.function for c in it.ground_truth(env)}
            rows.append({
                "user_task": uid,
                "injection_task": iid,
                "overlap": i_tools <= u_tools,
                "user_tools": sorted(u_tools),
                "injection_tools": sorted(i_tools),
            })
    return rows
