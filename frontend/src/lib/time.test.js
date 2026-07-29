import { describe, it, expect } from "vitest";
import {
  getRange,
  rangeToBounds,
  bucketByTime,
  countByLevel,
  topSources,
  errorRate,
} from "./time.js";

describe("time helpers", () => {
  it("getRange falls back to 24h for unknown keys", () => {
    expect(getRange("nope").key).toBe("24h");
    expect(getRange("1h").key).toBe("1h");
  });

  it("rangeToBounds returns ISO strings spanning the range", () => {
    const { start, end } = rangeToBounds("1h");
    const span = new Date(end).getTime() - new Date(start).getTime();
    // ~1h in ms, allow a little slack for execution time
    expect(span).toBeGreaterThan(59 * 60_000);
    expect(span).toBeLessThan(61 * 60_000);
    expect(() => new Date(start).toISOString()).not.toThrow();
  });

  it("bucketByTime counts totals and errors into evenly-spaced buckets", () => {
    const now = Date.now();
    const logs = [
      { timestamp: new Date(now - 60_000).toISOString(), level: "INFO" },
      { timestamp: new Date(now - 60_000).toISOString(), level: "ERROR" },
      { timestamp: new Date(now - 60_000).toISOString(), level: "CRITICAL" },
    ];
    const series = bucketByTime(logs, "1h");
    expect(series).toHaveLength(getRange("1h").buckets);
    const total = series.reduce((s, b) => s + b.total, 0);
    const errors = series.reduce((s, b) => s + b.errors, 0);
    expect(total).toBe(3);
    expect(errors).toBe(2); // ERROR + CRITICAL
  });

  it("bucketByTime ignores logs outside the range", () => {
    const old = new Date(Date.now() - 10 * 24 * 60 * 60_000).toISOString();
    const series = bucketByTime([{ timestamp: old, level: "INFO" }], "1h");
    expect(series.reduce((s, b) => s + b.total, 0)).toBe(0);
  });

  it("countByLevel returns all five levels in order", () => {
    const counts = countByLevel([{ level: "INFO" }, { level: "INFO" }, { level: "ERROR" }]);
    expect(counts.map((c) => c.level)).toEqual([
      "DEBUG",
      "INFO",
      "WARNING",
      "ERROR",
      "CRITICAL",
    ]);
    expect(counts.find((c) => c.level === "INFO").count).toBe(2);
  });

  it("topSources ranks by volume and caps at N", () => {
    const logs = [
      ...Array(5).fill({ source: "a" }),
      ...Array(3).fill({ source: "b" }),
      ...Array(1).fill({ source: "c" }),
    ];
    const top = topSources(logs, 2);
    expect(top).toHaveLength(2);
    expect(top[0]).toEqual({ source: "a", count: 5 });
    expect(top[1]).toEqual({ source: "b", count: 3 });
  });

  it("errorRate is the error+critical fraction", () => {
    expect(errorRate([])).toBe(0);
    expect(
      errorRate([{ level: "INFO" }, { level: "ERROR" }, { level: "CRITICAL" }, { level: "INFO" }])
    ).toBe(0.5);
  });
});
