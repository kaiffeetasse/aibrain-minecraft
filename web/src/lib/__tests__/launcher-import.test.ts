import { describe, expect, it } from "vitest";

import { candidates } from "../launcher-import";

describe("launcher import", () => {
  it("reads a PrismLauncher accounts.json", () => {
    const text = JSON.stringify({
      accounts: [
        {
          type: "MSA",
          accessToken: "tok-1",
          profile: { name: "Kai", id: "11112222333344445555666677778888" },
        },
      ],
      formatVersion: 3,
    });
    const list = candidates(text);
    expect(list).toHaveLength(1);
    expect(list[0].accessToken).toBe("tok-1");
    expect(list[0].name).toBe("Kai");
  });

  it("reads the official launcher_accounts.json shape", () => {
    const text = JSON.stringify({
      accounts: {
        abc: {
          accessToken: "tok-2",
          minecraftProfile: { name: "Steve", id: "aaaabbbbccccddddeeeeffff00001111" },
        },
      },
    });
    const list = candidates(text);
    expect(list.map((entry) => entry.accessToken)).toContain("tok-2");
    expect(list.some((entry) => entry.name === "Steve")).toBe(true);
  });

  it("skips entries without a token and de-duplicates", () => {
    const text = JSON.stringify({
      accounts: [
        { type: "offline", profile: { name: "Offline" } },
        { accessToken: "same", profile: { name: "A" } },
        { accessToken: "same", profile: { name: "A" } },
      ],
    });
    expect(candidates(text)).toHaveLength(1);
  });

  it("returns nothing for a non-JSON file", () => {
    expect(candidates("das ist keine json")).toEqual([]);
  });
});
