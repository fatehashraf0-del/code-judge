import { describe, expect, it } from "vitest";
import { formatDetail, PROBLEM_STATUS, saveStateText, statusText, verdictInfo } from "./format";

describe("verdictInfo", () => {
  it("knows the verdicts and gives every one an icon and a label", () => {
    for (const v of ["accepted", "wrong_answer", "runtime_error", "compilation_error",
      "time_limit_exceeded", "memory_limit_exceeded", "output_limit_exceeded", "internal_error"]) {
      const info = verdictInfo(v);
      expect(info.label).toBeTruthy();
      expect(info.icon).toBeTruthy();
    }
    expect(verdictInfo("accepted").tone).toBe("good");
    expect(verdictInfo("wrong_answer").tone).toBe("bad");
  });
  it("never blames the student for an internal error", () => {
    expect(verdictInfo("internal_error").label).toMatch(/not your fault/i);
  });
  it("copes with unknown values", () => {
    expect(verdictInfo("weird").label).toBe("weird");
    expect(verdictInfo(null).label).toBe("Unknown");
  });
});

describe("formatDetail", () => {
  it("handles a plain string", () => expect(formatDetail("Wrong email or password")).toBe("Wrong email or password"));
  it("handles a list of strings", () =>
    expect(formatDetail(["Need 2 public tests", "Need a reference"])).toBe("Need 2 public tests; Need a reference"));
  it("handles validation objects", () =>
    expect(formatDetail([{ loc: ["body", "password"], msg: "too short" }])).toBe("password: too short"));
  it("falls back for anything else", () => {
    expect(formatDetail(undefined)).toMatch(/something went wrong/i);
    expect(formatDetail([])).toMatch(/something went wrong/i);
    expect(formatDetail({}, "custom")).toBe("custom");
  });
});

describe("labels", () => {
  it("status text", () => {
    expect(statusText("queued")).toMatch(/queued/i);
    expect(statusText("running")).toMatch(/judging/i);
  });
  it("problem status", () => {
    expect(PROBLEM_STATUS.solved.label).toBe("Solved");
    expect(PROBLEM_STATUS.not_attempted.label).toBe("Not attempted");
  });
  it("save state", () => {
    expect(saveStateText("saved")).toMatch(/saved/i);
    expect(saveStateText("idle")).toBe("");
  });
});
