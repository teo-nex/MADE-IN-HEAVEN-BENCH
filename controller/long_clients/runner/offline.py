"""Local protocol simulation for preflight only. No measured slot uses this transport."""

import json


def reply(slot, role, seq, body):
    def sse(frames):
        return (
            200,
            "text/event-stream",
            ("".join("data: " + json.dumps(k) + "\n\n" for k in frames) + "data: [DONE]\n\n").encode(),
        )

    spec = json.loads((slot / "request.json").read_bytes())
    targets = spec["outputs"]
    values = {"answer.md": b"OK\n"}
    if targets != ["answer.md"]:
        from tests.reference import sample
        from bench.suite import spec as exercise, NAMES

        goal = spec["task"]
        test = next(k for k in NAMES if goal in (exercise(k)["task"], exercise(k).get("revision")))
        values = sample(test[:2], 1 if exercise(test)["task"] == goal else 2)
    if role == "worker":
        if "tools" not in body:
            content = json.dumps(
                {
                    "steps": [
                        {
                            "title": "Answer",
                            "goal": "Implement TASK.md and pass the public check.",
                            "files": targets,
                            "read": [
                                k
                                for k in json.loads((slot / "before.json").read_bytes())
                                if k not in targets + ["check.py"]
                            ],
                        }
                    ]
                }
            )
            return (
                200,
                "application/json",
                json.dumps(
                    dict(
                        model=body["model"],
                        choices=[dict(message=dict(role="assistant", content=content), finish_reason="stop")],
                        usage=dict(
                            prompt_tokens=80,
                            completion_tokens=24,
                            prompt_tokens_details=dict(cached_tokens=0),
                        ),
                    )
                ).encode(),
            )
        seq -= int(slot.name.endswith("-project"))
        names = {tool["function"]["name"] for tool in body["tools"]}
        (slot / f"mock-worker-{seq}.json").write_text(json.dumps(sorted(names)))
        original = json.loads((slot / "before.json").read_bytes())
        plan = []
        for path in targets:
            if path in original:
                plan.append(("read", dict(path=path)))
            plan.append(("write", dict(path=path, content=values[path].decode())))
        plan.append(("code_verify", dict(complete=True)))
        if seq > len(plan):
            (slot / "offline-diagnostic.json").write_text(
                json.dumps(body["messages"][-1], ensure_ascii=False)
            )
            raise AssertionError()
        name, args = plan[seq - 1]
        if "code_" + name in names:
            name = "code_" + name
        c = dict(
            index=0,
            id="func" + str(seq),
            type="function",
            function=dict(name=name, arguments=json.dumps(args)),
        )
        return sse(
            [
                dict(
                    choices=[
                        dict(
                            index=0, delta=dict(role="assistant", tool_calls=[c]), finish_reason="tool_calls"
                        )
                    ]
                ),
                dict(
                    model=body["model"],
                    choices=[],
                    usage=dict(
                        prompt_tokens=100, completion_tokens=20, prompt_tokens_details=dict(cached_tokens=0)
                    ),
                ),
            ]
        )

    isfh = slot.name.endswith(("-saas", "-project"))
    isclean = slot.name.endswith(("-clean", "-bloated"))
    msg = dict(
        id="msg" + str(seq),
        type="message",
        role="assistant",
        status="completed",
        content=[dict(type="output_text", text="Draft verified.", annotations=[])],
    )
    if isfh and seq == 1:
        msg = dict(
            id="fc0",
            type="function_call",
            name="bash",
            arguments=json.dumps(
                dict(
                    command="sky_run",
                    **(
                        {"task": spec["task"]} if "task" in body["tools"][0]["parameters"]["required"] else {}
                    ),
                )
            ),
            call_id="call_1",
        )
    if not isfh:
        script = (
            ["project.run " + json.dumps({"command": "printf 'OK\\n' > answer.md && python3 -B check.py"})]
            if isclean
            else [
                "sky.sky_run "
                + json.dumps(
                    {"request_id": "job", "task": "Follow TASK.md. Create answer.md containing OK."}
                ),
                "project.deliver_candidate {}",
                "project.public_check {}",
            ]
        )
        if seq <= len(script):
            verb, args = script[seq - 1].split(" ", 1)
            msg = dict(
                id="fc" + str(seq),
                type="custom_tool_call",
                namespace="functions",
                name="exec",
                input="text(await tools.mcp__" + verb.replace(".", "__") + "(" + args + "));",
                call_id="call_" + str(seq),
            )
    response = dict(
        id="resp_" + str(seq),
        object="response",
        status="completed",
        model=body["model"],
        output=[msg],
        usage=dict(
            input_tokens=200, output_tokens=30, input_tokens_details=dict(cached_tokens=4), total_tokens=230
        ),
    )
    return sse(
        [
            dict(type="response.created", response=dict(id=response["id"], status="in_progress", output=[])),
            dict(type="response.output_item.added", output_index=0, item=msg),
            dict(type="response.output_item.done", output_index=0, item=msg),
            dict(type="response.completed", response=response),
        ]
    )
