package gg.kai.aibrain;

import net.fabricmc.api.ModInitializer;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerLifecycleEvents;
import net.fabricmc.fabric.api.event.lifecycle.v1.ServerTickEvents;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import gg.kai.aibrain.agent.AgentController;
import gg.kai.aibrain.bot.BotManager;
import gg.kai.aibrain.bot.TaskManager;
import gg.kai.aibrain.chat.IngameChat;
import gg.kai.aibrain.command.BotCommands;
import gg.kai.aibrain.config.AIBrainConfig;

/**
 * Server-side entry point. AIBrain deliberately contains no client code and no
 * renderer: the companion is a real ServerPlayer, so it also works on a
 * headless dedicated server.
 */
public final class AIBrainMod implements ModInitializer {
	public static final String MOD_ID = "aibrain";
	public static final Logger LOGGER = LoggerFactory.getLogger(MOD_ID);

	@Override
	public void onInitialize() {
		AIBrainConfig.load();
		BotManager.initialize();
		BotCommands.register();
		// Ingame-Chat: „AIBrain <Auftrag>“ startet eine Aufgabe (ohne Slash).
		IngameChat.register();
		ServerLifecycleEvents.SERVER_STARTED.register(BotManager::onServerStarted);
		ServerLifecycleEvents.SERVER_STOPPING.register(BotManager::onServerStopping);
		// TOK-3: reflexes decide before the task manager ticks, so an attack is
		// answered in the same tick and the paused task does not walk into it.
		ServerTickEvents.END_SERVER_TICK.register(gg.kai.aibrain.reflex.ReflexLayer::tick);
		ServerTickEvents.END_SERVER_TICK.register(TaskManager::tick);
		ServerTickEvents.END_SERVER_TICK.register(BotManager::tick);
		ServerTickEvents.END_SERVER_TICK.register(AgentController::tick);
		ServerTickEvents.END_SERVER_TICK.register(gg.kai.aibrain.skill.SkillRunner::tick);
		ServerTickEvents.END_SERVER_TICK.register(gg.kai.aibrain.guard.Guard::tick);
		gg.kai.aibrain.memory.GuideStore.load();
		LOGGER.info("AIBrain Companion initialized (Minecraft 26.4, server-side, ingame chat active)");
	}
}
