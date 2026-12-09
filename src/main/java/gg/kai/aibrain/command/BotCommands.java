package gg.kai.aibrain.command;

import com.mojang.brigadier.CommandDispatcher;
import net.minecraft.commands.arguments.IntegerArgument;
import net.minecraft.commands.arguments.LongArgument;
import net.minecraft.commands.arguments.StringArgument;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.permissions.PermissionCheck;
import net.minecraft.server.permissions.PermissionProviderCheck;
import net.minecraft.server.permissions.Permissions;
import net.minecraft.world.phys.Vec3;

import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotManager;
import gg.kai.aibrain.guard.Guard;
import gg.kai.aibrain.guard.GuardRules;

public final class BotCommands {
	private BotCommands() {
	}

	public static void register() {
		CommandRegistrationCallback.EVENT.register((dispatcher, registryAccess, environment) -> register(dispatcher));
	}

	private static void register(CommandDispatcher<CommandSourceStack> dispatcher) {
		dispatcher.register(Commands.literal("aibrain")
			.requires(new PermissionProviderCheck<CommandSourceStack>(new PermissionCheck.Require(Permissions.COMMANDS_ADMIN)))
			.then(Commands.literal("reload")
				.executes(context -> {
					String answer = gg.kai.aibrain.agent.AgentController.hotReload();
					context.getSource().sendSuccess(() -> Component.literal(answer), false);
					return 1;
				}))
			.then(Commands.literal("spawn")
				.executes(context -> spawn(context.getSource(), "AIBrain"))
				.then(Commands.argument("name", StringArgument.word())
					.executes(context -> spawn(context.getSource(), StringArgument.getString(context, "name")))))
			.then(Commands.literal("remove")
				.executes(context -> {
					// A task chain outlives its body (measured 2026-12-08: after
					// `aibrain remove` the task resumed on the next spawn), so the
					// queue is cleared before the entity goes away.
					gg.kai.aibrain.bot.TaskManager.clear();
					boolean removed = BotManager.remove();
					context.getSource().sendSuccess(() -> Component.literal(removed ? "AIBrain entfernt." : "Kein AIBrain aktiv."), true);
					return removed ? 1 : 0;
				}))
			// WEB-3: structured JSON for the web hub. One line per answer.
			.then(Commands.literal("live")
				.executes(context -> {
					String json = gg.kai.aibrain.agent.AgentController.liveSnapshot();
					context.getSource().sendSuccess(() -> Component.literal(json), false);
					return 1;
				}))
			.then(Commands.literal("events")
				.then(Commands.argument("since", LongArgument.longArg(0))
					.executes(context -> events(context.getSource(),
						LongArgument.getLong(context, "since"), 50))
					.then(Commands.argument("limit", IntegerArgument.integer(1, 100))
						.executes(context -> events(context.getSource(),
							LongArgument.getLong(context, "since"),
							IntegerArgument.getInteger(context, "limit"))))))
			.then(Commands.literal("history")
				.executes(context -> history(context.getSource(), 20))
				.then(Commands.argument("limit", IntegerArgument.integer(1, 50))
					.executes(context -> history(context.getSource(),
						IntegerArgument.getInteger(context, "limit")))))
			.then(Commands.literal("goto")
				.then(Commands.argument("x", IntegerArgument.integer())
					.then(Commands.argument("y", IntegerArgument.integer())
						.then(Commands.argument("z", IntegerArgument.integer())
							.executes(context -> {
								if (!BotManager.isSpawned()) {
									context.getSource().sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
									return 0;
								}
								BlockPos goal = new BlockPos(
									IntegerArgument.getInteger(context, "x"),
									IntegerArgument.getInteger(context, "y"),
									IntegerArgument.getInteger(context, "z"));
								gg.kai.aibrain.bot.TaskManager.submit(new gg.kai.aibrain.bot.tasks.MoveToTask(goal));
								context.getSource().sendSuccess(() -> Component.literal("AIBrain läuft zu " + goal.toShortString()), true);
								return 1;
							})))))
			.then(Commands.literal("mine")
				.then(Commands.argument("x", IntegerArgument.integer())
					.then(Commands.argument("y", IntegerArgument.integer())
						.then(Commands.argument("z", IntegerArgument.integer())
							.executes(context -> {
								if (!BotManager.isSpawned()) {
									context.getSource().sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
									return 0;
								}
								BlockPos target = new BlockPos(
									IntegerArgument.getInteger(context, "x"),
									IntegerArgument.getInteger(context, "y"),
									IntegerArgument.getInteger(context, "z"));
								var mineArgs = new com.google.gson.JsonObject();
								mineArgs.addProperty("x", target.getX());
								mineArgs.addProperty("y", target.getY());
								mineArgs.addProperty("z", target.getZ());
								GuardRules.Decision deniedMine = Guard.check("mine_block", mineArgs, BotManager.getBot());
								if (deniedMine.denied()) {
									context.getSource().sendFailure(Component.literal(deniedMine.reason()));
									return 0;
								}
								gg.kai.aibrain.bot.TaskManager.submit(new gg.kai.aibrain.bot.tasks.MineBlockTask(target));
								context.getSource().sendSuccess(() -> Component.literal("AIBrain baut Block bei " + target.toShortString()), true);
								return 1;
							})))))
			.then(Commands.literal("buildbox")
				.then(Commands.argument("spec", StringArgument.greedyString())
					.executes(context -> {
						if (!BotManager.isSpawned()) {
							context.getSource().sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
							return 0;
						}
						String[] parts = StringArgument.getString(context, "spec").trim().split("\\s+");
						if (parts.length < 7) {
							context.getSource().sendFailure(Component.literal(
								"Nutzung: /aibrain buildbox x1 y1 z1 x2 y2 z2 <block> [n|s|e|w]"));
							return 0;
						}
						try {
							BlockPos a = new BlockPos(Integer.parseInt(parts[0]), Integer.parseInt(parts[1]), Integer.parseInt(parts[2]));
							BlockPos b = new BlockPos(Integer.parseInt(parts[3]), Integer.parseInt(parts[4]), Integer.parseInt(parts[5]));
							var item = net.minecraft.core.registries.BuiltInRegistries.ITEM
								.getOptional(net.minecraft.resources.Identifier.parse(parts[6])).orElse(null);
							if (item == null) {
								context.getSource().sendFailure(Component.literal("Unbekanntes Item: " + parts[6]));
								return 0;
							}
							String door = parts.length > 7 ? parts[7].toLowerCase(java.util.Locale.ROOT) : "";
							var buildArgs = new com.google.gson.JsonObject();
							buildArgs.addProperty("block", parts[6]);
							GuardRules.Decision deniedBuild = Guard.check("build_box", buildArgs, BotManager.getBot());
							if (deniedBuild.denied()) {
								context.getSource().sendFailure(Component.literal(deniedBuild.reason()));
								return 0;
							}
							String problem = gg.kai.aibrain.bot.tasks.BuildBoxTask.preflight(
								BotManager.getBot(), a, b, item, true, door);
							if (problem != null) {
								context.getSource().sendFailure(Component.literal("build_box abgelehnt: " + problem));
								return 0;
							}
							gg.kai.aibrain.bot.TaskManager.submit(
								new gg.kai.aibrain.bot.tasks.BuildBoxTask(a, b, item, true, door));
							context.getSource().sendSuccess(() -> Component.literal(
								"AIBrain baut " + a.toShortString() + ".." + b.toShortString()
									+ (door.isEmpty() ? "" : " mit Tür " + door)), true);
							return 1;
						} catch (NumberFormatException error) {
							context.getSource().sendFailure(Component.literal("Koordinaten müssen Zahlen sein"));
							return 0;
						}
						})))
						.then(Commands.literal("craft")
						.then(Commands.argument("spec", StringArgument.greedyString())
						.executes(context -> {
							if (!BotManager.isSpawned()) {
								context.getSource().sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
								return 0;
							}
							String[] parts = StringArgument.getString(context, "spec").trim().split("\\s+");
							String id = parts[0].contains(":") ? parts[0] : "minecraft:" + parts[0];
							var item = net.minecraft.core.registries.BuiltInRegistries.ITEM
								.getOptional(net.minecraft.resources.Identifier.parse(id)).orElse(null);
							if (item == null) {
								context.getSource().sendFailure(Component.literal("Unbekanntes Item: " + parts[0]));
								return 0;
							}
							int count = 1;
							if (parts.length > 1) {
								try {
									count = Math.max(1, Math.min(64, Integer.parseInt(parts[1])));
								} catch (NumberFormatException error) {
									context.getSource().sendFailure(Component.literal("Anzahl muss eine Zahl sein: " + parts[1]));
									return 0;
								}
							}
							String json = gg.kai.aibrain.bot.CraftingHelper
								.craft(BotManager.getBot(), item, count).toString();
							context.getSource().sendSuccess(() -> Component.literal(json), false);
							return 1;
						})))
						.then(Commands.literal("agent")
				.executes(context -> {
					String line = "AGENT " + (gg.kai.aibrain.agent.AgentController.isBusy() ? "busy" : "idle")
						+ " || task " + gg.kai.aibrain.bot.TaskManager.currentStatus()
						+ " || " + gg.kai.aibrain.agent.AgentController.status()
						+ " || " + gg.kai.aibrain.agent.AgentController.lastResult();
					context.getSource().sendSuccess(() -> Component.literal(line), false);
					return 1;
				}))
			.then(Commands.literal("role")
				.executes(context -> {
					context.getSource().sendSuccess(
						() -> Component.literal(gg.kai.aibrain.agent.AgentController.roleStatus()), false);
					return 1;
				})
				.then(Commands.literal("list")
					.executes(context -> {
						StringBuilder builder = new StringBuilder("ROLES");
						for (var preset : gg.kai.aibrain.agent.RolePreset.all()) {
							builder.append(" || ").append(preset.summary());
						}
						builder.append(" || allrounder (Alleskönner, keine Rollenmaske)");
						context.getSource().sendSuccess(() -> Component.literal(builder.toString()), false);
						return 1;
					}))
				.then(Commands.literal("reload")
					.executes(context -> {
						String answer = gg.kai.aibrain.agent.AgentController.reloadRole();
						context.getSource().sendSuccess(() -> Component.literal(answer), false);
						return 1;
					}))
				.then(Commands.argument("name", StringArgument.word())
					.executes(context -> {
						String answer = gg.kai.aibrain.agent.AgentController.setRole(
							StringArgument.getString(context, "name"));
						if (answer.startsWith("FAIL")) {
							context.getSource().sendFailure(Component.literal(answer));
							return 0;
						}
						context.getSource().sendSuccess(() -> Component.literal(answer), false);
						return 1;
					})))
			.then(Commands.literal("usage")
				.executes(context -> {
					context.getSource().sendSuccess(
						() -> Component.literal(gg.kai.aibrain.agent.AgentController.usageLastLine()), false);
					return 1;
				})
				.then(Commands.literal("live")
					.executes(context -> {
						context.getSource().sendSuccess(
							() -> Component.literal(gg.kai.aibrain.agent.AgentController.usageLive()), false);
						return 1;
					}))
				.then(Commands.literal("tag")
					.then(Commands.argument("bench", StringArgument.word())
						.then(Commands.argument("rep", IntegerArgument.integer(0))
							.then(Commands.argument("variant", StringArgument.word())
								.executes(context -> {
									gg.kai.aibrain.agent.AgentController.usageTag(
										StringArgument.getString(context, "bench"),
										IntegerArgument.getInteger(context, "rep"),
										StringArgument.getString(context, "variant"));
									context.getSource().sendSuccess(() -> Component.literal(
										"usage tag set for the next task: "
											+ StringArgument.getString(context, "bench") + " rep "
											+ IntegerArgument.getInteger(context, "rep") + " variant "
											+ StringArgument.getString(context, "variant")), false);
									return 1;
								}))))))
			.then(Commands.literal("shoot")
				.then(Commands.argument("type", StringArgument.string())
					.executes(context -> {
						String type = StringArgument.getString(context, "type");
						if (!type.contains(":")) {
							type = "minecraft:" + type;
						}
						gg.kai.aibrain.bot.TaskManager.submit(
							new gg.kai.aibrain.bot.tasks.ShootTask(type, 6, 24));
						String target = type;
						context.getSource().sendSuccess(
							() -> Component.literal("shoot task started: " + target), false);
						return 1;
					})))
			.then(Commands.literal("guard")
				.executes(context -> guard(context.getSource(), "status"))
				.then(Commands.literal("status")
					.executes(context -> guard(context.getSource(), "status")))
				.then(Commands.literal("mode")
					.then(Commands.argument("mode", StringArgument.word())
						.executes(context -> guard(context.getSource(),
							"mode " + StringArgument.getString(context, "mode")))))
				.then(Commands.literal("on")
					.executes(context -> guard(context.getSource(), "mode block")))
				.then(Commands.literal("off")
					.executes(context -> guard(context.getSource(), "mode off")))
				.then(Commands.literal("panic")
					.executes(context -> guard(context.getSource(), "panic")))
				.then(Commands.literal("clear")
					.executes(context -> guard(context.getSource(), "clear")))
				.then(Commands.literal("reload")
					.executes(context -> guard(context.getSource(), "reload")))
				.then(Commands.literal("log")
					.executes(context -> guard(context.getSource(), "log"))))
			.then(Commands.literal("tool")
				.then(Commands.argument("name", StringArgument.word())
					.then(Commands.argument("args", StringArgument.greedyString())
						.executes(context -> {
							if (!BotManager.isSpawned()) {
								context.getSource().sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
								return 0;
							}
							String name = StringArgument.getString(context, "name");
							var tool = gg.kai.aibrain.agent.AgentController.registry().get(name);
							if (tool == null) {
								// BIZ-2 AC1: name the role, not just "unknown" — a tool the
								// build has but the role does not is a different failure.
								var preset = gg.kai.aibrain.agent.AgentController.role();
								String error = preset == null
									? "Unbekanntes Tool: " + name
									: "tool not available for role '" + preset.id() + "': " + name
										+ " (allowed: " + String.join(",",
											gg.kai.aibrain.agent.AgentController.registry().names()) + ")";
								context.getSource().sendFailure(Component.literal(error));
								return 0;
							}
							com.google.gson.JsonObject args;
							try {
								args = gg.kai.aibrain.skill.SkillRunner.parse(
									StringArgument.getString(context, "args"));
							} catch (RuntimeException error) {
								context.getSource().sendFailure(Component.literal("JSON ungültig: " + error.getMessage()));
								return 0;
							}
							String answer = gg.kai.aibrain.skill.SkillRunner.start(tool, BotManager.getBot(), args);
							context.getSource().sendSuccess(() -> Component.literal(answer), false);
							return 1;
						}))))
			.then(Commands.literal("plan")
				.then(Commands.argument("request", StringArgument.greedyString())
					.executes(context -> {
						if (!BotManager.isSpawned()) {
							context.getSource().sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
							return 0;
						}
						// Greedy string on purpose: identifiers with ':' do not parse as a
						// plain string argument in 26.3 (measured 2026-12-08, /aibrain plan).
						String request = StringArgument.getString(context, "request").trim();
						String[] parts = request.split("\\s+");
						String item = parts.length == 0 ? "" : parts[0];
						int count = 1;
						if (parts.length > 1) {
							try {
								count = Math.max(1, Math.min(256, Integer.parseInt(parts[parts.length - 1])));
							} catch (NumberFormatException error) {
								context.getSource().sendFailure(Component.literal("Anzahl muss eine Zahl sein: " + parts[parts.length - 1]));
								return 0;
							}
						}
						var bot = BotManager.getBot();
						var plan = gg.kai.aibrain.skill.RecipePlanner.plan(item, count,
							gg.kai.aibrain.skill.SkillRunner.worldView(bot),
							gg.kai.aibrain.skill.RecipeIndex.get(bot.level().getServer()));
						context.getSource().sendSuccess(() -> Component.literal(
							"PLAN " + plan.explain() + " | steps=" + plan.steps().size()
								+ (plan.blocked() ? " | blocked=" + plan.error() : "")), false);
						return 1;
					})))
			.then(Commands.literal("status")
				.executes(context -> status(context.getSource())))
			.then(Commands.literal("guide")
				.then(Commands.argument("query", StringArgument.greedyString())
					.executes(context -> {
						String query = StringArgument.getString(context, "query");
						var hits = gg.kai.aibrain.memory.GuideStore.search(query, null, 5);
						if (hits.isEmpty()) {
							context.getSource().sendFailure(Component.literal("Keine Guides zu: " + query));
							return 0;
						}
						String text = hits.stream()
							.map(guide -> guide.id() + " | " + guide.title())
							.reduce((a, b) -> a + "\n" + b)
							.orElse("");
						context.getSource().sendSuccess(() -> Component.literal(text), false);
						return 1;
					})))
			.then(Commands.literal("selftest")
				.executes(context -> {
					if (!BotManager.isSpawned()) {
						context.getSource().sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
						return 0;
					}
					gg.kai.aibrain.bot.TaskManager.submit(new gg.kai.aibrain.bot.tasks.SelfTestTask());
					context.getSource().sendSuccess(() -> Component.literal("AIBrain-Selbsttest gestartet (deterministisch, ohne LLM)."), true);
					return 1;
				}))
			.then(Commands.literal("stop")
				.executes(context -> {
					boolean agent = gg.kai.aibrain.agent.AgentController.isBusy();
					boolean task = gg.kai.aibrain.bot.TaskManager.isBusy();
					gg.kai.aibrain.agent.AgentController.cancel();
					context.getSource().sendSuccess(() -> Component.literal(
						agent || task ? "AIBrain: Aufgabe abgebrochen." : "AIBrain: nichts zu stoppen."), true);
					return 1;
				}))
			.then(Commands.literal("fish")
				.executes(context -> startFish(context.getSource())))
			.then(Commands.literal("attack")
				.then(Commands.argument("spec", StringArgument.greedyString())
					.executes(context -> startAttack(context.getSource(),
						StringArgument.getString(context, "spec")))))
			.then(Commands.literal("task")
				.then(Commands.argument("text", StringArgument.greedyString())
					.executes(context -> {
						if (!BotManager.isSpawned()) {
							context.getSource().sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
							return 0;
						}
						String task = StringArgument.getString(context, "text");
						boolean started = gg.kai.aibrain.agent.AgentController.submit(task);
						if (!started) {
							context.getSource().sendFailure(Component.literal(
								"AIBrain konnte die Aufgabe nicht starten: " + gg.kai.aibrain.agent.AgentController.status()));
							return 0;
						}
						context.getSource().sendSuccess(() -> Component.literal("AIBrain-Agent gestartet: " + task
							+ " || id " + gg.kai.aibrain.agent.AgentController.lastTaskId()), true);
						return 1;
					})))
		);
	}

	private static int startFish(CommandSourceStack source) {
		if (!BotManager.isSpawned()) {
			source.sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
			return 0;
		}
		gg.kai.aibrain.bot.TaskManager.submit(new gg.kai.aibrain.bot.tasks.FishingTask());
		source.sendSuccess(() -> Component.literal("fish task started"), false);
		return 1;
	}

	private static int startAttack(CommandSourceStack source, String spec) {
		if (!BotManager.isSpawned()) {
			source.sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
			return 0;
		}
		String[] parts = spec.trim().split("\\s+");
		String type = parts.length > 0 ? parts[0] : "hostile";
		int count = 1;
		if (parts.length > 1) {
			try {
				count = Math.max(1, Math.min(32, Integer.parseInt(parts[1])));
			} catch (NumberFormatException ignored) {
				// keep default count
			}
		}
		String id = type.contains(":") ? type : "minecraft:" + type;
		final int wanted = count;
		boolean hostiles = id.equals("minecraft:hostile") || id.equals("minecraft:any");
		gg.kai.aibrain.bot.TaskManager.submit(
			new gg.kai.aibrain.bot.tasks.AttackTask(hostiles ? "" : id, hostiles, wanted));
		source.sendSuccess(() -> Component.literal("attack task started: " + id + " x" + wanted), false);
		return 1;
	}

	/** QA-2: one command surface for mode, lists, panic and the audit. */
	private static int guard(CommandSourceStack source, String action) {
		try {
			String answer = switch (action) {
				case "status" -> Guard.status();
				case "reload" -> Guard.reload();
				case "panic" -> Guard.panic();
				case "clear" -> Guard.clearPanic();
				case "log" -> Guard.recent(5).toString();
				default -> action.startsWith("mode ") ? Guard.setMode(action.substring(5)) : "FAIL guard: unknown action " + action;
			};
			source.sendSuccess(() -> Component.literal(answer), false);
			return 1;
		} catch (RuntimeException error) {
			source.sendFailure(Component.literal("FAIL guard: " + error.getMessage()));
			return 0;
		}
	}

	private static int spawn(CommandSourceStack source, String name) {
		ServerLevel level = source.getLevel();
		Vec3 position = source.getPosition();
		AIBrainPlayer player = BotManager.spawn(source.getServer(), level, position, source.getRotation().y, source.getRotation().x, name);
		source.sendSuccess(() -> Component.literal("AIBrain '" + player.getGameProfile().name() + "' gespawnt bei "
			+ String.format("%.1f %.1f %.1f", position.x, position.y, position.z)
			+ " in " + level.dimension().identifier()), true);
		return 1;
	}

	private static int status(CommandSourceStack source) {
		if (!BotManager.isSpawned()) {
			source.sendSuccess(() -> Component.literal("Kein AIBrain aktiv."), false);
			return 0;
		}
		AIBrainPlayer bot = BotManager.getBot();
		String text = String.format(
			"AIBrain '%s' | Pos %.1f %.1f %.1f | HP %.1f | Food %d | Dim %s | Mode %s | Task %s | Last %s",
			bot.getGameProfile().name(),
			bot.getX(), bot.getY(), bot.getZ(),
			bot.getHealth(),
			bot.getFoodData().getFoodLevel(),
			bot.level().dimension().identifier(),
			bot.gameMode.getGameModeForPlayer().getName(),
			gg.kai.aibrain.bot.TaskManager.currentStatus(),
			gg.kai.aibrain.bot.TaskManager.lastResult()
		);
		source.sendSuccess(() -> Component.literal(text), false);
		return 1;
	}

	private static int events(CommandSourceStack source, long since, int limit) {
		String json = gg.kai.aibrain.agent.AgentController.eventsSince(since, limit);
		source.sendSuccess(() -> Component.literal(json), false);
		return 1;
	}

	private static int history(CommandSourceStack source, int limit) {
		String json = gg.kai.aibrain.agent.AgentController.history(limit);
		source.sendSuccess(() -> Component.literal(json), false);
		return 1;
	}
}
