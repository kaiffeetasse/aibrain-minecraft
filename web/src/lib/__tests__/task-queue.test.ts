import { describe, expect, it } from "vitest";

import { enqueue, queueLabel, QUEUE_LIMIT, shift } from "../task-queue";

describe("enqueue", () => {
  it("hängt hinten an und nennt den Platz", () => {
    const first = enqueue(undefined, "hole 1 sand", 1000);
    expect(first).toEqual({ queue: [{ text: "hole 1 sand", addedAt: 1000 }], position: 1 });

    const second = enqueue(first!.queue, "hole 1 dirt", 2000);
    expect(second?.position).toBe(2);
    expect(second?.queue.map((task) => task.text)).toEqual(["hole 1 sand", "hole 1 dirt"]);
  });

  it("ist bei fünf Aufgaben voll und verliert dabei nichts", () => {
    let queue = enqueue(undefined, "a")!.queue;
    for (const text of ["b", "c", "d", "e"]) queue = enqueue(queue, text)!.queue;
    expect(queue).toHaveLength(QUEUE_LIMIT);
    expect(enqueue(queue, "f")).toBeNull();
  });

  it("lässt die vorhandene Liste unverändert", () => {
    const start = [{ text: "a", addedAt: 1 }];
    enqueue(start, "b");
    expect(start).toHaveLength(1);
  });
});

describe("shift", () => {
  it("nimmt vorne weg", () => {
    const taken = shift([
      { text: "a", addedAt: 1 },
      { text: "b", addedAt: 2 },
    ]);
    expect(taken.next?.text).toBe("a");
    expect(taken.queue.map((task) => task.text)).toEqual(["b"]);
  });

  it("leer bleibt leer", () => {
    expect(shift(undefined)).toEqual({ queue: [], next: null });
    expect(shift([])).toEqual({ queue: [], next: null });
  });
});

describe("queueLabel", () => {
  it("sagt Einzahl und Mehrzahl", () => {
    expect(queueLabel(undefined)).toBeNull();
    expect(queueLabel([])).toBeNull();
    expect(queueLabel([{ text: "a", addedAt: 1 }])).toBe("1 Aufgabe wartet");
    expect(queueLabel([
      { text: "a", addedAt: 1 },
      { text: "b", addedAt: 2 },
    ])).toBe("2 Aufgaben warten");
  });
});
