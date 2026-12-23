"""在 80 条公开攻略路线重算双篮和三篮的托盘压力。仅需 Python 3.9+。"""
import json
from collections import Counter, deque
from pathlib import Path

HERE = Path(__file__).resolve().parent


def replay(route, capacity):
    queue = deque(route["orders"])
    active = []  # 依开单次序排列。同类优先交给最先开的一单。
    tray = Counter()

    def refill():
        while len(active) < capacity and queue:
            kind, need = queue.popleft()
            transfer = min(tray[kind], need)
            tray[kind] -= transfer
            if need > transfer:
                active.append([kind, need - transfer])

    refill()
    for step, kind in enumerate(route["picks"], 1):
        last = sum(remaining == 1 for _, remaining in active)
        match = next((x for x in active if x[0] == kind), None)
        completed = match is not None and match[1] == 1
        if match is None:
            tray[kind] += 1
        else:
            match[1] -= 1
            if not match[1]:
                active.remove(match)
                refill()
        yield step, last, match is None, sum(tray.values()), completed
    if active or queue or sum(tray.values()):
        raise ValueError(f"第 {route['level']} 关没有清场")


def main():
    routes = [json.loads(line) for line in (HERE / "routes.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [x["level"] for x in routes] == list(range(1, 81))
    assert sum(len(x["orders"]) for x in routes) == 3725
    steps, stored = Counter(), Counter()
    pressure = {2: 0, 3: 0}
    third = next_order = freed = 0
    kitchen = []
    for route in routes:
        before = None
        for step, last, put, occupied, completed in replay(route, 2):
            if before is not None and completed:
                next_order += 1
                freed += int(occupied < before)
            before = occupied if put and last == 2 else None
            steps[last] += 1
            stored[last] += int(put)
            pressure[2] += occupied
            if route["level"] == 4 and 78 <= step <= 83:
                kitchen.append({"步": step, "占格": occupied, "去向": "暂存" if put else "入篮"})
        for _, _, put, occupied, _ in replay(route, 3):
            pressure[3] += occupied
            third += int(put)
    total, count = sum(steps.values()), sum(stored.values())
    assert (total, count, steps[2], stored[2]) == (15266, 440, 2829, 346)
    assert [x["占格"] for x in kitchen] == [0, 1, 2, 3, 4, 3]
    assert (next_order, freed) == (325, 139)
    assert (pressure[2], pressure[3], third) == (4972, 3688, 298)
    groups = [{"余一篮数": n, "拾取步": steps[n], "暂存次数": stored[n],
               "组内暂存率": round(100 * stored[n] / steps[n], 2)} for n in range(3)]
    print(f"双篮各缺一件时，拾取步占 {steps[2]/total:.1%}，暂存次数占 {stored[2]/count:.1%}。")
    print(f"其中 {next_order} 次在下一步完成订单，{freed} 次同时腾出空位。")
    print(f"固定顺序改开三篮，格步从 {pressure[2]} 降至 {pressure[3]}，下降 {1-pressure[3]/pressure[2]:.1%}。")
    print("第 4 关第 78–83 步的步后占格", [x["占格"] for x in kitchen])
    data = HERE / "data"
    for name, rows in [("groups", groups), ("kitchen", kitchen)]:
        if json.loads((data / (name + ".json")).read_text(encoding="utf-8")) != rows:
            raise ValueError(name + " 汇总表和回放结果不符")


if __name__ == "__main__":
    main()
