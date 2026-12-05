import Link from "next/link";
import { ArrowRight, ArrowUpRight, Boxes, CircuitBoard, Compass, Terminal } from "lucide-react";
import { TOOLS, TOOL_CATEGORIES } from "@/lib/tools";

const TRACE = [
  { tool: "get_state", args: "pos 0 -60 0 · hp 20", note: "oriented", ok: true },
  { tool: "craft", args: "oak_planks ×64", note: "64 planks from 16 logs", ok: true },
  { tool: "build_box", args: "x 30..34 · y −60", note: "placed 25 · floor", ok: true },
  { tool: "build_box", args: "x 30..34 · y −59..−58", note: "placed 46 · walls", ok: true },
  { tool: "build_box", args: "x 30..34 · y −57", note: "placed 23 · roof", ok: true },
  { tool: "attack", args: "skeleton ×4", note: "no target within 24 · adapt", ok: false },
  { tool: "find_entities", args: "wolf · r 32", note: "36 −60 32 · distance 7.4", ok: true },
];

const FACTS = [
  { value: "30", label: "tools", detail: "no vision, no keystrokes" },
  { value: "26.3", label: "Minecraft", detail: "Java 25 · Fabric" },
  { value: "32", label: "live assertions", detail: "7 scenarios, real server" },
  { value: "0", label: "mocks", detail: "every check read from the world" },
];

const CAPABILITIES = [
  ["move_to", "A* over the block grid, 128 blocks per call, stuck detection."],
  ["mine_nearest", "Finds the nearest blocks, mines with the best tool, collects drops."],
  ["craft", "Real recipe manager, shape-checked; 3x3 needs a crafting table in reach."],
  ["build_box", "Floors, walls and roofs bottom-up, nearest block first, verified."],
  ["container", "Chest deposit and withdraw with item filters and merge rules."],
  ["attack", "Melee on the vanilla cooldown, with real knockback and durability."],
  ["fetch_url", "Minecraft wiki, mod wikis and GitHub source, cached and allowlisted."],
  ["save_skill", "Writes reusable procedures that later prompts actually receive."],
];

const EVIDENCE = [
  ["spawn / selftest", "7 / 7", "Player in /list, block placed, mined with the right tool, drop collected, movement measured"],
  ["pathfinding + mining", "6 / 6", "Arrival within 1.4 blocks, block gone in the world, dirt in the inventory"],
  ["build from language", "5 / 5", "Three planks placed at exact coordinates, checked by RCON"],
  ["crafting chain", "3 / 3", "Planks then crafting table, placed and found in the world"],
  ["chest round-trip", "4 / 4", "Deposit and withdraw, chest contents counted via NBT"],
  ["combat", "3 / 3", "Summoned zombie killed, entity query empty afterwards"],
  ["wiki research", "4 / 4", "Recipe fetched from minecraft.wiki, table crafted, chest built and placed"],
];

const PIPELINE = [
  ["01", "Prompt", "Natural language task from chat or the console."],
  ["02", "Model", "OpenAI-compatible LLM picks a tool call. Async, never blocks the tick."],
  ["03", "Tool", "Deterministic Java on the server thread: path, mine, craft, build."],
  ["04", "World", "A real ServerPlayer changes the real level. The result is read back."],
];

export default function Home() {
  return (
    <>
      <header className="border-b hairline">
        <div className="mx-auto flex h-16 max-w-[1240px] items-center justify-between px-5 sm:px-8">
          <Link href="/" className="flex items-baseline gap-2">
            <span className="text-[17px] font-semibold tracking-[-0.02em]">AIBrain</span>
            <span className="mono text-[11px] text-ink-dim">v0.1</span>
          </Link>
          <nav className="flex items-center gap-6 text-[13px] text-ink-soft">
            <a className="hidden hover:text-ink sm:inline" href="#capabilities">Capabilities</a>
            <a className="hidden hover:text-ink sm:inline" href="#evidence">Evidence</a>
            <a className="hidden hover:text-ink md:inline" href="#tools">Tools</a>
            <Link className="hover:text-ink" href="/dashboard">Dashboard</Link>
            <a
              className="inline-flex items-center gap-1 hover:text-ink"
              href="https://github.com/kaiffeetasse/aibrain-minecraft"
              target="_blank"
              rel="noreferrer"
            >
              GitHub <ArrowUpRight size={13} strokeWidth={1.5} />
            </a>
          </nav>
        </div>
      </header>

      <main className="flex-1">
        {/* Hero */}
        <section className="mx-auto max-w-[1240px] px-5 pb-14 pt-12 sm:px-8 sm:pt-16">
          <div className="grid items-center gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,520px)]">
            <div>
              <p className="mono text-[12px] text-ink-dim">
                Minecraft 26.3 · Fabric · server-side
              </p>
              <h1 className="mt-4 max-w-[20ch] text-[34px] font-semibold leading-[1.05] tracking-[-0.03em] sm:text-[56px] sm:leading-[1.02]">
                An agent that plays the game,
                <br className="hidden sm:block" /> not the screen.
              </h1>
              <p className="mt-6 max-w-[54ch] text-[16.5px] leading-[1.6] text-ink-soft">
                AIBrain spawns a real <span className="mono text-[15px] text-ink">ServerPlayer</span> and
                gives a language model thirty tools. It reads block positions instead of pixels and
                acts through game methods instead of keystrokes, one tick at a time.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-4">
                <Link
                  href="/dashboard"
                  className="inline-flex h-11 items-center gap-2 bg-accent px-5 text-[14px] font-medium text-surface transition-colors hover:bg-[#8f2a20]"
                >
                  Open console <ArrowRight size={15} strokeWidth={1.75} />
                </Link>
                <a
                  href="https://github.com/kaiffeetasse/aibrain-minecraft"
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex h-11 items-center gap-1.5 border-b border-ink pb-0.5 text-[14px] font-medium text-ink transition-colors hover:border-accent hover:text-accent"
                >
                  Read the source <ArrowUpRight size={14} strokeWidth={1.75} />
                </a>
              </div>
              <dl className="mt-10 flex flex-wrap gap-x-8 gap-y-3 text-[12.5px] text-ink-soft">
                <div className="flex gap-2">
                  <dt className="text-ink-dim">Tools</dt>
                  <dd className="mono text-ink">30</dd>
                </div>
                <div className="flex gap-2">
                  <dt className="text-ink-dim">Java</dt>
                  <dd className="mono text-ink">25</dd>
                </div>
                <div className="flex gap-2">
                  <dt className="text-ink-dim">Client mods</dt>
                  <dd className="mono text-ink">none</dd>
                </div>
              </dl>
            </div>

            {/* Console preview: real trace lines from a recorded run */}
            <div className="border hairline bg-surface">
              <div className="flex items-center justify-between border-b hairline px-4 py-3">
                <div className="flex items-center gap-2 text-[12.5px] text-ink-soft">
                  <Terminal size={14} strokeWidth={1.5} />
                  <span>agent trace</span>
                </div>
                <span className="mono text-[11px] text-ink-dim">deepseek-chat · 40 steps</span>
              </div>
              <div className="px-4 py-2">
                {TRACE.map((line) => (
                  <div className="trace-line" key={line.tool + line.args}>
                    <span className={`marker ${line.ok ? "marker-ok" : ""}`} aria-hidden />
                    <span className="mono truncate text-ink">{line.tool}</span>
                    <span className="min-w-0">
                      <span className="mono block truncate text-[11.5px] text-ink-dim">{line.args}</span>
                      <span className="block truncate text-[12px] text-ink-soft">{line.note}</span>
                    </span>
                  </div>
                ))}
              </div>
              <div className="flex items-center justify-between border-t hairline px-4 py-3">
                <span className="text-[12px] text-ink-soft">one task, verified stage by stage</span>
                <span className="mono inline-flex items-center gap-2 text-[11px] text-ok">
                  <span className="marker marker-ok" aria-hidden /> finish
                </span>
              </div>
            </div>
          </div>
        </section>

        {/* Facts */}
        <section className="border-y hairline bg-surface">
          <div className="mx-auto grid max-w-[1240px] grid-cols-2 divide-x divide-[var(--color-line)] px-0 sm:grid-cols-4">
            {FACTS.map((fact) => (
              <div className="px-5 py-6 sm:px-8" key={fact.label}>
                <div className="mono text-[26px] leading-none text-ink">{fact.value}</div>
                <div className="mt-2 text-[12.5px] font-medium text-ink">{fact.label}</div>
                <div className="mt-0.5 text-[11.5px] text-ink-dim">{fact.detail}</div>
              </div>
            ))}
          </div>
        </section>

        {/* Capabilities */}
        <section id="capabilities" className="mx-auto max-w-[1240px] px-5 py-16 sm:px-8">
          <div className="flex items-end justify-between gap-6">
            <div>
              <p className="mono text-[12px] text-ink-dim">Capabilities</p>
              <h2 className="mt-2 max-w-[24ch] text-[30px] font-semibold leading-tight tracking-[-0.02em]">
                Everything a player does, expressed as a tool.
              </h2>
            </div>
            <p className="hidden max-w-[34ch] text-[13px] leading-relaxed text-ink-soft md:block">
              The model chooses the intent. The mod owns the mechanics: block maths, recipe
              matching, collision checks, timeouts.
            </p>
          </div>
          <div className="mt-9 grid gap-x-12 gap-y-0 border-t hairline sm:grid-cols-2">
            {CAPABILITIES.map(([name, text]) => (
              <div className="flex gap-6 border-b hairline py-5" key={name}>
                <span className="mono w-[132px] shrink-0 text-[12.5px] text-accent">{name}</span>
                <span className="text-[13.5px] leading-relaxed text-ink-soft">{text}</span>
              </div>
            ))}
          </div>
        </section>

        {/* Pipeline */}
        <section className="border-y hairline bg-surface">
          <div className="mx-auto max-w-[1240px] px-5 py-14 sm:px-8">
            <div className="flex items-center gap-3">
              <CircuitBoard size={16} strokeWidth={1.5} className="text-ink-dim" />
              <h2 className="text-[15px] font-medium">How a task moves</h2>
            </div>
            <div className="mt-8 grid gap-8 sm:grid-cols-2 lg:grid-cols-4">
              {PIPELINE.map(([step, title, text], index) => (
                <div
                  className={`lg:border-l lg:pl-5 ${index === 0 ? "lg:border-l-0 lg:pl-0" : ""} border-l-0`}
                  key={step}
                >
                  <div className="mono text-[11px] text-ink-dim">{step}</div>
                  <div className="mt-2 text-[15px] font-medium">{title}</div>
                  <p className="mt-1.5 text-[13px] leading-relaxed text-ink-soft">{text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Evidence */}
        <section id="evidence" className="mx-auto max-w-[1240px] px-5 py-16 sm:px-8">
          <div className="flex items-end justify-between gap-6">
            <div>
              <p className="mono text-[12px] text-ink-dim">Evidence</p>
              <h2 className="mt-2 text-[30px] font-semibold leading-tight tracking-[-0.02em]">
                Checks that read the world back.
              </h2>
            </div>
            <p className="hidden max-w-[36ch] text-[13px] leading-relaxed text-ink-soft md:block">
              No test reports success from the agent&apos;s own sentence. Blocks are queried, items
              counted, entities listed.
            </p>
          </div>
          <div className="mt-8 overflow-x-auto">
            <table className="w-full min-w-[720px] border-collapse text-left">
              <thead>
                <tr className="border-y hairline text-[11.5px] text-ink-dim">
                  <th className="py-2.5 pr-4 font-normal">Scenario</th>
                  <th className="py-2.5 pr-4 font-normal">Checks</th>
                  <th className="py-2.5 font-normal">What was proven</th>
                </tr>
              </thead>
              <tbody>
                {EVIDENCE.map(([scenario, checks, proof]) => (
                  <tr className="border-b hairline align-top" key={scenario}>
                    <td className="py-3 pr-4 text-[13px] font-medium">{scenario}</td>
                    <td className="mono py-3 pr-4 text-[13px] text-ok">{checks}</td>
                    <td className="py-3 text-[13px] leading-relaxed text-ink-soft">{proof}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* Tools */}
        <section id="tools" className="border-t hairline bg-surface">
          <div className="mx-auto max-w-[1240px] px-5 py-16 sm:px-8">
            <div className="flex items-center gap-3">
              <Boxes size={16} strokeWidth={1.5} className="text-ink-dim" />
              <h2 className="text-[15px] font-medium">The tool surface</h2>
              <span className="mono ml-auto text-[11px] text-ink-dim">{TOOLS.length} tools</span>
            </div>
            <div className="mt-8 grid gap-10 md:grid-cols-2 lg:grid-cols-3">
              {TOOL_CATEGORIES.map((category) => (
                <div key={category}>
                  <h3 className="text-[12px] font-medium text-ink-dim">{category}</h3>
                  <ul className="mt-3 border-t hairline">
                    {TOOLS.filter((tool) => tool.category === category).map((tool) => (
                      <li className="border-b hairline py-2.5" key={tool.name}>
                        <div className="flex items-baseline justify-between gap-3">
                          <span className="mono text-[12.5px]">{tool.name}</span>
                          <span className="mono text-[10.5px] text-ink-dim">{tool.args}</span>
                        </div>
                        <p className="mt-0.5 text-[12px] leading-snug text-ink-soft">{tool.summary}</p>
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Close */}
        <section className="mx-auto max-w-[1240px] px-5 py-16 sm:px-8">
          <div className="flex flex-col justify-between gap-8 border hairline bg-surface px-6 py-8 sm:flex-row sm:items-center sm:px-8">
            <div>
              <div className="flex items-center gap-2 text-[12px] text-ink-dim">
                <Compass size={14} strokeWidth={1.5} /> Next
              </div>
              <h2 className="mt-2 max-w-[34ch] text-[24px] font-semibold leading-snug tracking-[-0.02em]">
                Run a task against your own server and watch the trace.
              </h2>
              <p className="mt-2 max-w-[52ch] text-[13.5px] leading-relaxed text-ink-soft">
                The console connects over RCON, so the mod needs no extra port and no client install.
              </p>
            </div>
            <Link
              href="/dashboard"
              className="inline-flex h-11 shrink-0 items-center gap-2 bg-ink px-5 text-[14px] font-medium text-surface transition-colors hover:bg-[#2b2f38]"
            >
              Open console <ArrowRight size={15} strokeWidth={1.75} />
            </Link>
          </div>
        </section>
      </main>

      <footer className="border-t hairline">
        <div className="mx-auto flex max-w-[1240px] flex-col gap-3 px-5 py-8 text-[12px] text-ink-dim sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <span>
            AIBrain · MIT · not affiliated with Mojang or Microsoft. Fake-player technique studied
            from Carpet (MIT).
          </span>
          <span className="mono">Minecraft 26.3 · Fabric 0.20.1</span>
        </div>
      </footer>
    </>
  );
}
