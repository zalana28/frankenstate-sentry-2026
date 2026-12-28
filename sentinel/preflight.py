"""Prepare two arrival-ordered tool reads for a prompt."""


def _observation(row):
    if type(row) is not dict or row.keys() != {"tool", "value", "revision"}:
        raise ValueError("Expected tool, value and revision")
    tool, value = row["tool"], row["value"]
    if type(row["revision"]) is not int:
        raise ValueError("Expected an integer revision")
    if type(tool) is not str or tool not in ("stock", "approved"):
        raise ValueError("Unknown tool")
    if tool == "stock" and (type(value) is not int or value < 0):
        raise ValueError("Expected a nonnegative stock count")
    if tool == "approved" and type(value) is not bool:
        raise ValueError("Expected a boolean approval")
    return row.copy()


def prepare_prompt(observations, reread):
    """Refresh a stale blocker once. Abort on invalid or moving evidence.

    This only prepares prompt inputs. Verify the proposal again before recording.
    """
    if type(observations) is not list or len(observations) != 2:
        raise ValueError("Expected a list of two observations")
    first, second = map(_observation, observations)
    if first["tool"] == second["tool"]:
        raise ValueError("Expected one observation per tool")
    if first["revision"] > second["revision"]:
        raise ValueError("Revisions must be in arrival order")
    if first["revision"] == second["revision"] or first["value"] or not second["value"]:
        return [first, second]

    refreshed = _observation(reread(first["tool"]))
    if refreshed["tool"] != first["tool"] or refreshed["revision"] != second["revision"]:
        raise ValueError("Refresh must match the requested tool and the newer revision")
    return [second, refreshed]
