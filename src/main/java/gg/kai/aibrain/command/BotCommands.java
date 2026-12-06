package gg.kai.aibrain.command;

import com.mojang.brigadier.CommandDispatcher;
import com.mojang.brigadier.arguments.IntegerArgumentType;
import com.mojang.brigadier.arguments.StringArgumentType;
import net.fabricmc.fabric.api.command.v2.CommandRegistrationCallback;
import net.minecraft.commands.CommandSourceStack;
import net.minecraft.commands.Commands;
import net.minecraft.core.BlockPos;
import net.minecraft.network.chat.Component;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.permissions.Permissions;
import net.minecraft.world.phys.Vec3;

import gg.kai.aibrain.bot.AIBrainPlayer;
import gg.kai.aibrain.bot.BotManager;

public final class BotCommands {
	private BotCommands() {
	}

	public static void register() {
		CommandRegistrationCallback.EVENT.register((dispatcher, registryAccess, environment) -> register(dispatcher));
	}

	private static void register(CommandDispatcher<CommandSourceStack> dispatcher) {
		dispatcher.register(Commands.literal("aibrain")
			.requires(source -> source.permissions().hasPermission(Permissions.COMMANDS_ADMIN))
			.then(Commands.literal("spawn")
				.executes(context -> spawn(context.getSource(), "AIBrain"))
				.then(Commands.argument("name", StringArgumentType.word())
					.executes(context -> spawn(context.getSource(), StringArgumentType.getString(context, "name")))))
			.then(Commands.literal("remove")
				.executes(context -> {
					boolean removed = BotManager.remove();
					context.getSource().sendSuccess(() -> Component.literal(removed ? "AIBrain entfernt." : "Kein AIBrain aktiv."), true);
					return removed ? 1 : 0;
				}))
			.then(Commands.literal("goto")
				.then(Commands.argument("x", IntegerArgumentType.integer())
					.then(Commands.argument("y", IntegerArgumentType.integer())
						.then(Commands.argument("z", IntegerArgumentType.integer())
							.executes(context -> {
								if (!BotManager.isSpawned()) {
									context.getSource().sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
									return 0;
								}
								BlockPos goal = new BlockPos(
									IntegerArgumentType.getInteger(context, "x"),
									IntegerArgumentType.getInteger(context, "y"),
									IntegerArgumentType.getInteger(context, "z"));
								gg.kai.aibrain.bot.TaskManager.submit(new gg.kai.aibrain.bot.tasks.MoveToTask(goal));
								context.getSource().sendSuccess(() -> Component.literal("AIBrain läuft zu " + goal.toShortString()), true);
								return 1;
							})))))
			.then(Commands.literal("mine")
				.then(Commands.argument("x", IntegerArgumentType.integer())
					.then(Commands.argument("y", IntegerArgumentType.integer())
						.then(Commands.argument("z", IntegerArgumentType.integer())
							.executes(context -> {
								if (!BotManager.isSpawned()) {
									context.getSource().sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
									return 0;
								}
								BlockPos target = new BlockPos(
									IntegerArgumentType.getInteger(context, "x"),
									IntegerArgumentType.getInteger(context, "y"),
									IntegerArgumentType.getInteger(context, "z"));
								gg.kai.aibrain.bot.TaskManager.submit(new gg.kai.aibrain.bot.tasks.MineBlockTask(target));
								context.getSource().sendSuccess(() -> Component.literal("AIBrain baut Block bei " + target.toShortString()), true);
								return 1;
							})))))
			.then(Commands.literal("agent")
				.executes(context -> {
					String line = "AGENT " + (gg.kai.aibrain.agent.AgentController.isBusy() ? "busy" : "idle")
						+ " || " + gg.kai.aibrain.agent.AgentController.status()
						+ " || " + gg.kai.aibrain.agent.AgentController.lastResult();
					context.getSource().sendSuccess(() -> Component.literal(line), false);
					return 1;
				}))
			.then(Commands.literal("shoot")
				.then(Commands.argument("type", StringArgumentType.string())
					.executes(context -> {
						String type = StringArgumentType.getString(context, "type");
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
			.then(Commands.literal("status")
				.executes(context -> status(context.getSource())))
			.then(Commands.literal("guide")
				.then(Commands.argument("query", StringArgumentType.greedyString())
					.executes(context -> {
						String query = StringArgumentType.getString(context, "query");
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
					boolean cancelled = gg.kai.aibrain.agent.AgentController.isBusy();
					gg.kai.aibrain.agent.AgentController.cancel();
					gg.kai.aibrain.bot.TaskManager.clear();
					context.getSource().sendSuccess(() -> Component.literal(
						cancelled ? "AIBrain: Aufgabe abgebrochen." : "AIBrain: nichts zu stoppen."), true);
					return 1;
				}))
			.then(Commands.literal("attack")
				.then(Commands.argument("spec", StringArgumentType.greedyString())
					.executes(context -> startAttack(context.getSource(),
						StringArgumentType.getString(context, "spec")))))
			.then(Commands.literal("task")
				.then(Commands.argument("text", StringArgumentType.greedyString())
					.executes(context -> {
						if (!BotManager.isSpawned()) {
							context.getSource().sendFailure(Component.literal("Kein AIBrain aktiv. Erst /aibrain spawn."));
							return 0;
						}
						String task = StringArgumentType.getString(context, "text");
						boolean started = gg.kai.aibrain.agent.AgentController.submit(task);
						if (!started) {
							context.getSource().sendFailure(Component.literal(
								"AIBrain konnte die Aufgabe nicht starten: " + gg.kai.aibrain.agent.AgentController.status()));
							return 0;
						}
						context.getSource().sendSuccess(() -> Component.literal("AIBrain-Agent gestartet: " + task), true);
						return 1;
					})))
		);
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
}
